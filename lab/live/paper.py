"""Paper-trade journal. A plan is copied from the Market State Board (button "Copy plan") and logged here BEFORE the
outcome is known; the outcome is then computed from Binance 1-minute bars, never typed in by hand.

    python -m lab.live.paper add          paste the plan on the clipboard into research/journal/paper_journal.csv
    python -m lab.live.paper close P0003  close (or cancel, if not filled) a paper trade now
    python -m lab.live.paper settle       compute outcomes of open trades, then write research/journal/paper_score.md

Fill rules (conservative, research/journal/HUONG_DAN.md):
- taker entry: open of the first full minute after the plan + entry slippage; maker entry (limit): only when the last
  price trades THROUGH the limit, at the limit (or the better open), within the holding window.
- stop: triggered by mark price (SPEC section 4; last price where the mark bar is missing), filled at the stop (or the
  gapped open) minus max(0.02 % x stop, 0.1 x ATR15m). Target: last price trades through it, maker fee.
- the fill minute can stop the trade but not reach the target; stop and target in the same minute = stop.
- holding time over or "close": exit at the open of the next minute as a taker with entry slippage.
- funding at each real fundingTime while the position is open: rate x mark price x qty, paid by longs if rate > 0.
- GROSS = side x (exit reference - fill reference) x qty, before slippage, fees and funding; the references are the
  prices before slippage (first open / limit, stop or gapped open / target / next open). NET = GROSS - slippage -
  fees - funding, so the cost of each part can be read and re-weighted (cost sensitivity in the score).

Research fields, fixed when the plan is logged (never after): strategy_version, regime, session (killzone of the
plan time), setup_evidence, orderflow_ref (raw L2 file and local ms of the evidence), rule_check (pre-trade
checklist: "ok" or the rules not met), instrument, spread_bp (best bid / ask from Binance bookTicker when the plan is
logged) and evidence_check. setup_evidence is free text; written as "key=value; ..." its keys are checked, and an SRL2
plan must carry level, sweep, reclaim, of1 and of2 (strategy_SRL2_v0.md section 8). A CLOSED trade cannot be changed by write(); amend() changes one field and
appends the old and new value, the reason and the time to research/journal/paper_audit.csv.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data import binance
from lab.live import state
from lab.signals import ict

ROOT = Path(__file__).resolve().parents[2]
JOURNAL = ROOT / "research" / "journal" / "paper_journal.csv"
SCORE = ROOT / "research" / "journal" / "paper_score.md"
AUDIT = ROOT / "research" / "journal" / "paper_audit.csv"
RAW = ROOT / "data" / "raw" / "live" / "paper"
SYMBOL = "BTCUSDT"
MINUTE = pd.Timedelta("1min")
PLAN = ["id", "plan_utc", "board_utc", "side", "setup", "entry_type", "entry", "stop", "target", "hold_hours", "qty",
        "risk_usd", "rr_net", "breakeven_wr", "p_stop_first", "stop_sigma", "atr15", "funding_rate", "taker", "maker",
        "slip_entry", "slip_stop_frac", "slip_stop_atr", "state_4h", "state_24h", "state_72h", "state_14d", "state_65d", "note"]
EXTRA = ["strategy_version", "regime", "session", "setup_evidence", "orderflow_ref", "rule_check", "instrument",
         "spread_bp", "evidence_check"]   # optional in a plan
SRL2_EVIDENCE = ("level", "sweep", "reclaim", "of1", "of2")    # liquidity level, sweep, reclaim, OF1 delta, OF2 L2 imbalance
OUTCOME = ["close_request_utc", "status", "fill_utc", "fill_price", "exit_utc", "exit_price", "exit_reason", "fees_usd",
           "funding_usd", "net_pnl_usd", "net_r", "mae_r", "mfe_r", "settled_utc", "limit_breach", "gross_pnl_usd",
           "slippage_usd"]
COLUMNS = PLAN + EXTRA + OUTCOME
NY = "America/New_York"
MAX_PLAN_AGE = pd.Timedelta("10min")       # a plan must be logged while it is being made
MAX_BOARD_AGE = pd.Timedelta("60min")      # sigma and P(stop first) refer to the board's price and time
# Account limits (owner, 2026-12-14): stop for the UTC day at -3R or 3 trades, for the ISO week at -6R.
LIMITS = {"day_r": -3.0, "week_r": -6.0, "day_trades": 3}


def server_now():
    return pd.Timestamp(json.loads(binance._get(f"{binance.FAPI}/fapi/v1/time"))["serverTime"], unit="ms", tz="UTC")


def read(path=JOURNAL):
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    text = {c: str for c in ["id", "note", "setup", "limit_breach", "status", "exit_reason", "close_request_utc",
                             "fill_utc", "exit_utc", "settled_utc", *EXTRA]}   # pandas 3 refuses text into an empty float column
    j = pd.read_csv(path, dtype=text, keep_default_na=True)
    return j.reindex(columns=list(dict.fromkeys([*j.columns, *COLUMNS])))


def _same(a, b):
    return (pd.isna(a) and pd.isna(b)) or str(a) == str(b)


def changed_closed(old, new):
    """[(id, column)] where a trade that was CLOSED in `old` differs in `new` (or is missing from it)."""
    out = []
    new_by_id = new.set_index("id")
    for _, r in old[old.status == "CLOSED"].iterrows():
        if r.id not in new_by_id.index:
            out.append((r.id, "<row removed>"))
            continue
        n = new_by_id.loc[r.id]
        out += [(r.id, c) for c in COLUMNS if c != "id" and c in old and not _same(r[c], n.get(c))]
    return out


def write(j, path=JOURNAL, audited=()):
    """Write the journal. Refuses to change a CLOSED trade unless the change was made by amend() (audited)."""
    if path.exists():
        bad = [x for x in changed_closed(read(path), j) if x not in set(audited)]
        if bad:
            raise ValueError(f"closed trades cannot be edited without an audit record: {bad[:5]}")
    path.parent.mkdir(parents=True, exist_ok=True)
    j[COLUMNS].to_csv(path, index=False)


def amend(j, trade_id, column, value, reason, now, audit=AUDIT):
    """Change one field of a trade and log it; returns (journal, audited pair for write())."""
    if not reason:
        raise ValueError("an amendment needs a reason")
    k = j.index[j.id == trade_id]
    if len(k) != 1 or column not in COLUMNS or column == "id":
        raise ValueError(f"cannot amend {trade_id}.{column}")
    old = j.loc[k[0], column]
    j = j.copy()
    j.loc[k[0], column] = value
    audit.parent.mkdir(parents=True, exist_ok=True)
    new = not audit.exists()
    pd.DataFrame([{"amended_utc": str(now), "id": trade_id, "column": column, "old": old, "new": value,
                   "reason": reason}]).to_csv(audit, mode="a", header=new, index=False)
    return j, (trade_id, column)


def session_of(t):
    """Killzone of a UTC time in New York hours, the project's one definition (SPEC section 9, ict.BASE_CFG), else other."""
    ny = pd.Timestamp(t).tz_convert(NY)
    h = ny.hour + ny.minute / 60
    for name, (start, end) in ict.BASE_CFG["sessions"].items():
        if (start <= h < end) if start < end else (h >= start or h < end):   # end <= start wraps past midnight
            return name
    return "other"


def limit_breaches(j, now):
    """Account limits already reached at `now` (plans of the same UTC day / ISO week; R of closed trades only)."""
    t = pd.to_datetime(j.plan_utc, utc=True)
    taken = j.status != "NOT_FILLED"
    day = taken & (t.dt.floor("D") == now.floor("D"))
    week = taken & (t.dt.isocalendar().week == now.isocalendar()[1]) & (t.dt.year == now.year)
    r = pd.to_numeric(j.net_r, errors="coerce").fillna(0.0)
    out = []
    if day.sum() >= LIMITS["day_trades"]:
        out.append(f"{int(day.sum())} trades today (limit {LIMITS['day_trades']})")
    if r[day].sum() <= LIMITS["day_r"]:
        out.append(f"{r[day].sum():+.1f} R today (limit {LIMITS['day_r']:+.0f} R)")
    if r[week].sum() <= LIMITS["week_r"]:
        out.append(f"{r[week].sum():+.1f} R this week (limit {LIMITS['week_r']:+.0f} R)")
    return out


def calibration_table(c, edges=(0.0, 0.3, 0.45, 0.55, 0.7, 1.0)):
    """Board P(stop first) vs what happened, by probability bucket, for trades that hit stop or target."""
    d = c[c.exit_reason.isin(["stop", "target"])]
    if not len(d):
        return []
    b = pd.cut(d.p_stop_first.astype(float), edges, include_lowest=True,
               labels=[f"{a:.0%}–{z:.0%}" for a, z in zip(edges[:-1], edges[1:])])
    rows = []
    for k, g in d.groupby(b, observed=True):
        hit = int((g.exit_reason == "stop").sum())
        lo, hi = state.wilson(hit, len(g))
        rows.append(f"| {k} | {len(g)} | {g.p_stop_first.astype(float).mean():.0%} | "
                    f"{hit / len(g):.0%} ({lo:.0%}–{hi:.0%}) |")
    return ["| board P(stop first) | trades | board mean | stop first in fact (95% CI) |", "|---|---|---|---|"] + rows


def l2_ref(plan_utc, out=None):
    """Raw L2 file holding the plan's moment and the plan's ms ("<day>/<file>@<ms>"), so the book can be replayed to
    it: the plan hour's file of the latest connection opened before the plan, still written after the plan.
    Empty when no such file exists (recorder down at plan time: no L2 evidence)."""
    from lab.data import l2_book
    ms = pd.Timestamp(plan_utc).value // 1_000_000
    hour = ms // 3_600_000 * 3_600_000
    best = None
    for f in l2_book.raw_files(SYMBOL, out or l2_book.OUT):
        conn = f.stem.split(".")[0].partition("_")[2]
        if l2_book.file_hour_ms(f) == hour and conn.isdigit() and int(conn) <= ms and f.stat().st_mtime * 1000 >= ms:
            best = max(best, (int(conn), f), key=lambda x: x[0]) if best else (int(conn), f)
    return f"{best[1].parent.name}/{best[1].name}@{ms}" if best else ""


def ask_research_fields(plan, ask=input, out=None):
    """Research fields the board does not carry, typed when the plan is logged (before any outcome)."""
    for c in ("strategy_version", "setup_evidence", "rule_check"):
        if not plan.get(c):
            plan[c] = ask(f"{c} (Enter = none): ").strip()
    if not plan.get("orderflow_ref"):
        plan["orderflow_ref"] = l2_ref(plan["plan_utc"], out)
    return plan


def evidence_fields(text):
    """'level=PDL 99.2; sweep=98.9' -> {'level': 'PDL 99.2', 'sweep': '98.9'}; parts without '=' are ignored."""
    return {k.strip().lower(): v.strip() for k, _, v in (x.partition("=") for x in str(text or "").split(";")) if _ and v.strip()}


def evidence_check(plan):
    """'complete', 'missing: ...' for an SRL2 plan without every required key, '' for other strategies (free text)."""
    if not str(plan.get("strategy_version") or "").upper().startswith("SRL2"):
        return ""
    missing = [k for k in SRL2_EVIDENCE if k not in evidence_fields(plan.get("setup_evidence"))]
    return "missing: " + ", ".join(missing) if missing else "complete"


def spread_now(get=None):
    """Spread in bps from Binance bookTicker at the moment the plan is logged (the half-spread is part of the entry
    slippage charged in settle; recorded so slippage can be checked against it)."""
    d = json.loads((get or binance._get)(f"{binance.FAPI}/fapi/v1/ticker/bookTicker?symbol={SYMBOL}"))
    bid, ask = float(d["bidPrice"]), float(d["askPrice"])
    return round((ask - bid) / ((ask + bid) / 2) * 1e4, 4)


def add_plan(j, plan, now):
    """Validate a plan copied from the board and append it with status OPEN."""
    missing = [c for c in PLAN if c not in plan and c != "id"]
    if missing:
        raise ValueError(f"not a board plan (missing {missing[:4]}...)")
    t, b = pd.Timestamp(plan["plan_utc"]), pd.Timestamp(plan["board_utc"])
    if not (-MAX_PLAN_AGE < now - t < MAX_PLAN_AGE):
        raise ValueError(f"plan copied at {t}, now {now}: log it within {MAX_PLAN_AGE} of making it")
    if t - b > MAX_BOARD_AGE:
        raise ValueError(f"board is {(t - b)} old: refresh the board (menu 6) and copy the plan again")
    if plan["side"] not in ("LONG", "SHORT") or not plan["setup"] or not float(plan["qty"]) > 0:
        raise ValueError("plan needs a side, a setup name and a size > 0 (status OK on the board)")
    breach = limit_breaches(j, now)
    row = {**{c: plan[c] for c in PLAN if c != "id"}, **{c: plan.get(c, "") for c in EXTRA},
           "session": session_of(t), "id": f"P{len(j) + 1:04d}", "status": "OPEN", "limit_breach": "; ".join(breach),
           "instrument": plan.get("instrument") or SYMBOL, "evidence_check": evidence_check(plan)}
    return pd.concat([j, pd.DataFrame([row])], ignore_index=True)


def settle(p, last, mark, funding, now):
    """Outcome of one plan (dict-like) from 1m last and mark bars and funding events (index funding_time, columns rate,
    mark_price). Returns the OUTCOME fields; status stays OPEN while the window is not over and nothing was hit."""
    s = 1 if p["side"] == "LONG" else -1
    qty, risk = float(p["qty"]), float(p["risk_usd"])
    entry, stop, target = float(p["entry"]), float(p["stop"]), float(p["target"])
    start = pd.Timestamp(p["plan_utc"]).floor("min") + MINUTE
    end = pd.Timestamp(p["plan_utc"]) + pd.Timedelta(hours=float(p["hold_hours"]))
    req = pd.Timestamp(p["close_request_utc"]) if isinstance(p.get("close_request_utc"), str) else None
    manual = req is not None and req < end
    end = min(end, req) if manual else end
    bars = last[(last.index >= start) & (last.index < min(end, now))]
    out = {"status": "OPEN"}
    over = end <= now

    if p["entry_type"] == "taker":
        k = 0 if len(bars) else None
        fill_ref = bars.open.iloc[0] if len(bars) else None
        fill = fill_ref * (1 + s * float(p["slip_entry"])) if len(bars) else None
        fee_in = float(p["taker"])
    else:
        through = (bars.low < entry) if s == 1 else (bars.high > entry)
        k = int(np.argmax(through.to_numpy())) if through.any() else None
        fill = None if k is None else (min if s == 1 else max)(bars.open.iloc[k], entry)
        fill_ref = fill
        fee_in = float(p["maker"])
    if k is None:
        return {**out, "status": "NOT_FILLED"} if over else out

    slip_stop = max(float(p["slip_stop_frac"]) * stop, float(p["slip_stop_atr"]) * float(p["atr15"]))
    m = mark.reindex(bars.index)
    exit_price = exit_t = reason = None
    for i in range(k, len(bars)):
        o, h, l = bars.open.iloc[i], bars.high.iloc[i], bars.low.iloc[i]
        mh, ml = (m.high.iloc[i], m.low.iloc[i]) if not np.isnan(m.high.iloc[i]) else (h, l)
        if (ml <= stop) if s == 1 else (mh >= stop):
            ref = o if (i > k and s * (o - stop) < 0) else stop
            exit_ref, exit_price, exit_t, reason, fee_out = ref, ref - s * slip_stop, bars.index[i], "stop", float(p["taker"])
            break
        if i > k and ((h > target) if s == 1 else (l < target)):
            exit_ref, exit_price, exit_t, reason, fee_out = target, target, bars.index[i], "target", float(p["maker"])
            break
    if reason is None:
        if not over:
            return out
        after = last[last.index >= end.ceil("min")]
        if not len(after):
            return out
        exit_t = after.index[0]
        exit_ref = after.open.iloc[0]
        exit_price = exit_ref * (1 - s * float(p["slip_entry"]))
        reason, fee_out = ("manual" if manual else "time"), float(p["taker"])

    held = bars[(bars.index >= bars.index[k]) & (bars.index <= exit_t)]
    f = funding[(funding.index > bars.index[k]) & (funding.index <= exit_t)]
    minute_mark = pd.Series(mark.open.reindex(f.index.floor("min")).to_numpy(), index=f.index)   # funding times carry ms
    px = f.mark_price.fillna(minute_mark)
    if px.isna().any():
        raise ValueError(f"{p['id']}: funding mark price missing at {list(f.index[px.isna()])}")
    funding_usd = float((s * f.rate * px * qty).sum())
    fees = qty * (fee_in * fill + fee_out * exit_price)
    pnl = s * (exit_price - fill) * qty - fees - funding_usd
    worst = held.low.min() if s == 1 else held.high.max()
    best = held.high.max() if s == 1 else held.low.min()
    gross = s * (exit_ref - fill_ref) * qty
    slippage = (s * (fill - fill_ref) + s * (exit_ref - exit_price)) * qty
    return {"status": "CLOSED", "gross_pnl_usd": float(gross), "slippage_usd": float(slippage),
            "fill_utc": str(bars.index[k]), "fill_price": float(fill), "exit_utc": str(exit_t),
            "exit_price": float(exit_price), "exit_reason": reason, "fees_usd": float(fees), "funding_usd": funding_usd,
            "net_pnl_usd": float(pnl), "net_r": float(pnl / risk), "mae_r": float(s * (worst - fill) * qty / risk),
            "mfe_r": float(s * (best - fill) * qty / risk), "settled_utc": str(now)}


def score(j):
    """Summary lines: closed trades, win rate with Wilson CI vs the planned break-even, mean net R, MAE/MFE, the board's
    P(stop first) against what happened, and splits by setup and by the 65-day state (descriptive)."""
    c = j[j.status == "CLOSED"].copy()
    n = len(c)
    lines = ["# Paper journal score", "", f"- plans logged: {len(j)} · closed: {n} · not filled: {int((j.status == 'NOT_FILLED').sum())}"
             f" · open: {int((j.status == 'OPEN').sum())}"]
    if not n:
        return "\n".join(lines + ["", "No closed trade yet."]) + "\n"
    r = c.net_r.astype(float).to_numpy()
    wins = int((r > 0).sum())
    lo, hi = state.wilson(wins, n)
    se = r.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
    stop_first = c.exit_reason == "stop"
    target_or_stop = c.exit_reason.isin(["stop", "target"])
    lines += [f"- win rate {wins / n:.0%} (95% CI {lo:.0%}–{hi:.0%}) · break-even needed (average of plans) "
              f"{c.breakeven_wr.astype(float).mean():.0%}",
              f"- mean net R {r.mean():+.2f} (±{1.96 * se:.2f}) · total {r.sum():+.1f} R · worst trade {r.min():+.2f} R",
              f"- MAE mean {c.mae_r.astype(float).mean():+.2f} R · MFE mean {c.mfe_r.astype(float).mean():+.2f} R",
              f"- board P(stop first) mean {c.p_stop_first.astype(float).mean():.0%} vs stop first in fact "
              f"{stop_first[target_or_stop].mean():.0%} (trades that hit stop or target: {int(target_or_stop.sum())})",
              f"- trades logged after an account limit was reached: {int(c.get('limit_breach', pd.Series(dtype=str)).fillna('').astype(bool).sum())}",
              "", "## Board P(stop first) by bucket", "", *calibration_table(c),
              "", "## By setup (descriptive)", ""]
    for k, g in c.groupby("setup"):
        lines.append(f"- {k}: {len(g)} trades, win {(g.net_r > 0).mean():.0%}, mean {g.net_r.mean():+.2f} R")
    lines += ["", "## By 65-day state at entry (descriptive)", ""]
    for k, g in c.groupby("state_65d"):
        lines.append(f"- {k}: {len(g)} trades, win {(g.net_r > 0).mean():.0%}, mean {g.net_r.mean():+.2f} R")
    lines += ["", *evaluate(c)]
    lines += ["", f"With {n} trades the win-rate CI is ±{(hi - lo) / 2:.0%}: "
              + ("too wide for any conclusion (aim for 100+ trades of one setup)." if n < 100 else
                 "a conclusion needs the CI's lower bound above break-even and mean R > 0 after costs.")]
    return "\n".join(lines) + "\n"


def max_drawdown_r(r):
    """Largest fall of cumulative R from its running peak (trades in exit order; the start counts as a peak of 0)."""
    eq = np.cumsum(np.r_[0.0, r])
    return float((np.maximum.accumulate(eq) - eq).max())


def profit_factor(pnl):
    win, loss = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    return float("inf") if loss == 0 and win > 0 else float(win / loss) if loss else float("nan")


def evaluate(c):
    """Strategy, execution and compliance performance of CLOSED trades (rows with the cost split only for the
    sensitivity). Returns markdown lines; descriptive, no edge claim."""
    c = c.reindex(columns=list(dict.fromkeys([*c.columns, *COLUMNS]))).sort_values("exit_utc")   # old journals lack columns
    r = c.net_r.astype(float).to_numpy()
    pnl = c.net_pnl_usd.astype(float).to_numpy()
    win, loss = r[r > 0], r[r <= 0]
    lines = ["## Strategy performance (NET, after fees, slippage and funding)", "",
             f"- trades {len(r)} · expectancy {r.mean():+.2f} R · profit factor {profit_factor(pnl):.2f} · win rate "
             f"{len(win) / len(r):.0%} · average win {win.mean() if len(win) else float('nan'):+.2f} R · average loss "
             f"{loss.mean() if len(loss) else float('nan'):+.2f} R · max drawdown {max_drawdown_r(r):.1f} R",
             f"- MAE median {c.mae_r.astype(float).median():+.2f} R (10% worst {c.mae_r.astype(float).quantile(0.1):+.2f}) · "
             f"MFE median {c.mfe_r.astype(float).median():+.2f} R (90th pct {c.mfe_r.astype(float).quantile(0.9):+.2f})"]
    split = c.dropna(subset=["gross_pnl_usd", "slippage_usd"])
    if len(split):
        risk = split.risk_usd.astype(float)
        g, sl, fe, fu = (split[k].astype(float) for k in ("gross_pnl_usd", "slippage_usd", "fees_usd", "funding_usd"))
        lines += ["", "## Cost sensitivity (trades with the cost split)", "",
                  "| costs | mean R | total R |", "|---|---|---|"]
        for label, k in (("GROSS (no fees, slippage, funding)", None), ("NET as simulated", 1.0),
                         ("NET, fees and slippage x2", 2.0), ("NET, fees and slippage x3", 3.0)):
            x = g / risk if k is None else (g - k * (sl + fe) - fu) / risk
            lines.append(f"| {label} | {x.mean():+.2f} | {x.sum():+.1f} |")
    lines += ["", "## Execution", "",
              f"- slippage per trade median {(split.slippage_usd.astype(float) / split.risk_usd.astype(float)).median():.3f} R"
              if len(split) else "- slippage: no trade with the cost split yet",
              f"- exits: " + ", ".join(f"{k} {v}" for k, v in c.exit_reason.value_counts().items())]
    rc = c.rule_check.astype(object).fillna("").astype(str) if "rule_check" in c else pd.Series("", index=c.index)
    ok = rc.str.lower() == "ok"
    ec = c.evidence_check.astype(object).fillna("").astype(str)
    lines += ["", "## Rule compliance", "",
              f"- checklist recorded on {int((rc != '').sum())} of {len(c)} trades; all rules met on {int(ok.sum())}",
              f"- SRL2 evidence complete on {int((ec == 'complete').sum())} of {int((ec != '').sum())} SRL2 trades",
              f"- mean R when all rules met {c.net_r[ok].astype(float).mean() if ok.any() else float('nan'):+.2f} vs "
              f"not met / not recorded {c.net_r[~ok].astype(float).mean() if (~ok).any() else float('nan'):+.2f}"]
    for col in ("strategy_version", "session", "regime", "setup"):
        if col not in c or c[col].isna().all():
            continue
        lines += ["", f"## By {col} (descriptive)", "", "| value | trades | win | mean R | PF |", "|---|---|---|---|---|"]
        for k, gr in c.groupby(c[col].fillna("–")):
            rr = gr.net_r.astype(float)
            lines.append(f"| {k} | {len(gr)} | {(rr > 0).mean():.0%} | {rr.mean():+.2f} | "
                         f"{profit_factor(gr.net_pnl_usd.astype(float).to_numpy()):.2f} |")
    return lines


def settle_all(j, now):
    for i, p in j[j.status == "OPEN"].iterrows():
        start = pd.Timestamp(p.plan_utc).floor("min")
        stop_t = min(now, pd.Timestamp(p.plan_utc) + pd.Timedelta(hours=float(p.hold_hours)) + 2 * MINUTE)
        raw = RAW / p.id / now.strftime("%Y%m%d_%H%M%S")
        last = binance.fetch_klines_api(SYMBOL, "1m", start, stop_t, "last", raw)
        mark = binance.fetch_klines_api(SYMBOL, "1m", start, stop_t, "mark", raw)
        funding = binance.fetch_funding_api(SYMBOL, start, stop_t, raw)
        last = last[last.index + MINUTE <= now]                               # closed minutes only
        res = settle(p.to_dict(), last, mark, funding, now)
        for k, v in res.items():
            j.loc[i, k] = v
    return j


def _clipboard():
    import tkinter
    root = tkinter.Tk()
    root.withdraw()
    try:
        return root.clipboard_get()
    finally:
        root.destroy()


def main(argv):
    cmd = argv[0] if argv else "settle"
    j = read()
    now = server_now()
    if cmd == "add":
        plan = ask_research_fields(json.loads(_clipboard()))
        try:
            plan["spread_bp"] = spread_now()
        except Exception as e:                          # no spread is recorded as missing, never guessed
            print(f"spread not recorded ({type(e).__name__})")
        j = add_plan(j, plan, now)
        p = j.iloc[-1]
        if p.evidence_check.startswith("missing"):
            print(f"SRL2 evidence incomplete ({p.evidence_check}): logged, counted as a rule-compliance failure.")
        if p.limit_breach:
            print("ACCOUNT LIMIT REACHED: " + p.limit_breach + " -- the plan is logged and flagged; stop trading for the period.")
        print(f"Logged {p.id}: {p.side} {p.setup} entry {p.entry} stop {p.stop} target {p.target} qty {p.qty} "
              f"risk {float(p.risk_usd):.2f} USDT, hold {p.hold_hours} h")
    elif cmd == "close":
        k = j.index[(j.id == argv[1]) & (j.status == "OPEN")]
        if not len(k):
            raise SystemExit(f"{argv[1]} is not an open paper trade")
        j.loc[k, "close_request_utc"] = str(now)
        print(f"{argv[1]} closes at the next minute's open after {now:%H:%M:%S} UTC (run settle to see the result)")
    elif cmd == "settle":
        j = settle_all(j, now)
        text = score(j)
        SCORE.write_text(text, encoding="utf-8")
        print(j[j.status != "OPEN"].tail(10)[["id", "side", "setup", "status", "exit_reason", "net_r"]].to_string(index=False))
        print(text)
    else:
        raise SystemExit(__doc__)
    write(j)


if __name__ == "__main__":
    main(sys.argv[1:])
