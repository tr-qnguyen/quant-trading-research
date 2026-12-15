"""Market State Board for BTCUSDT, QQQUSDT and XAUUSDT (layers L0-L5, research/article17 and article18): one HTML page
per asset for day/swing horizons.

Descriptive only: volatility by horizon, Monte Carlo paths, past-move frequencies and a trade-plan calculator for a
direction the trader chooses. It never proposes a direction, entry, stop or target.

Run: python -m lab.live.board   (Trading menu key 6) -> research/live/board/latest_{BTC,QQQ,GOLD}.html, raw API responses and every
displayed number under data/raw/live/board/<run>/.
"""
import base64
import html
import json
import math
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from lab.data import binance, collector_health, deribit, gate
from lab.data.store import load
from lab.live import state, window
from lab.signals.structure import atr

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "live" / "board"
RAW = ROOT / "data" / "raw" / "live" / "board"
DERIVS_DB = ROOT / "data" / "raw" / "binance_derivs" / "derivs.sqlite"
STALE_MIN = 20          # a page older than this greys out its numbers in the browser
LIQ_SILENT_MIN = 15     # all-market liquidations arrive every few seconds: longer silence = stream not running
SYNC_MAX_H = 26         # daily sync plus slack
A17 = ROOT / "research" / "article17" / "output"
A18 = ROOT / "research" / "article18" / "output"
A19 = ROOT / "research" / "article19" / "output" / "result.json"
EVENTS = ROOT / "research" / "calendar" / "us_macro_events.csv"
CALC_JS = Path(__file__).with_name("board_calc.js")
# Model history requirements: BTC as article 17; QQQ and gold listed recently, shorter minimums declared in article 18.
ASSETS = {
    "BTC": {"symbol": "BTCUSDT", "name": "Bitcoin", "min_history": None, "cal_min_days": 180, "pool_min_days": 250, "har_dvol": True,
            "evidence": "2022–2025", "eval": A17 / "eval.json", "monitor": A17 / "monitor.json", "mom": A17 / "momentum_tables_eval.json"},
    "QQQ": {"symbol": "QQQUSDT", "name": "Nasdaq-100 (QQQ)", "min_history": "90D", "cal_min_days": 60, "pool_min_days": 60,
            "evidence": "Oct–Dec 2026, exploratory", "eval": A18 / "QQQUSDT.json", "monitor": None, "mom": None},
    "GOLD": {"symbol": "XAUUSDT", "name": "Gold", "min_history": "90D", "cal_min_days": 60, "pool_min_days": 60,
             "evidence": "Jul–Dec 2026, exploratory", "eval": A18 / "XAUUSDT.json", "monitor": None, "mom": None},
}
RELEASE_NY = {"CPI": (8, 30), "NFP": (8, 30), "FOMC": (14, 0)}
DVOL_MAX_AGE = pd.Timedelta("3h")
EXAMPLE_Q = (0.10, 0.25, 0.50, 0.75, 0.90)
PATH_COLORS = ("#e76624", "#00a888", "#d28e05", "#e24d8b", "#9887ef")  # same order as board_ui.js
FAN_HOURS = 120
GRID_HOURS = (1, 4, 24, 72, 120)
HOUR_NAME = {1: "1h", 4: "4h", 24: "24h", 72: "72h", 120: "120h"}
TOUCH_K = (0.5, 1.0, 2.0)
Q = (0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99)
COSTS = {"taker": 0.0005, "maker": 0.0002, "slip_entry": 0.0001, "slip_stop_frac": 0.0002, "slip_stop_atr": 0.1,
         "liq_buffer_atr": 1.0}                    # SPEC section 4 defaults approved by the owner 2026-12-04
MMR = 0.004                                        # SPEC: tier-1 public table; not checked on the account (UNVERIFIED)
VN = "Asia/Ho_Chi_Minh"
MODEL_VERSION = "M0 · seasonal EWMA + filtered historical simulation (article 17; kept after articles 21–23)"
# Tail-risk problems confirmed by a test; an asset without an entry has had no tail test (articles 21-23: BTC only).
TAIL_WARNING = {"BTC": "Confirmed (articles 21–23): a 3σ drop within 3–5 days happened 3–10 times more often "
                       "than the simulated paths say, and the 1% loss line was crossed 2–3% of the time in 2025–26."}


# ---------------------------------------------------------------- numbers
def compute(bars, now, live, n_paths=5000, seed=17, check_paths=1000, asset=ASSETS["BTC"], dvol=None):
    """Every number of the page from closed 15m bars up to `now` and live exchange facts. If L0 finds a problem the
    result holds only the problems (the page then shows no number)."""
    bars = bars[bars.index + state.BAR <= now][["open", "high", "low", "close"]]
    g = gate.check_bars(bars, now, asset["symbol"], mark_price=live.get("mark_price"),
                        min_days=int(pd.Timedelta(asset["min_history"] or "365D").days))
    out = {"now": now, "last_bar": bars.index[-1], "clock_offset_ms": live["clock_offset_ms"],
           "problems": state.bar_problems(bars, now), "data_ok": False, "gate": g}
    if not out["problems"]:
        out["problems"] = gate.reasons(g)        # gate checks bar_problems does not cover (schema, support, history)
    if out["problems"]:
        return out
    r, tables, p, v, dvar = state.build_model(bars, min_history=asset["min_history"])
    t = bars.index[-1] + state.BAR
    tab = state.table_at(tables, t)
    if tab is None or t not in v.index or np.isnan(v.loc[t]):
        out["problems"].append("model undefined at the origin (not enough history)")
        return out
    out.update(data_ok=True, origin=t, close=float(bars.close.iloc[-1]))
    origins = bars.index[bars.index.minute == 0].append(pd.DatetimeIndex([t]))
    of = state.origin_frame(v, dvar, origins)
    year = of.index >= t - pd.Timedelta("365D")

    # Article 19: for BTC the sigma shown is HAR + DVOL (calibrated) when DVOL is fresh; model B otherwise.
    X = None
    if asset.get("har_dvol") and dvol is not None and len(dvol) and dvol.index[-1] + pd.Timedelta("1h") >= t - DVOL_MAX_AGE:
        x = pd.Series(r.to_numpy() ** 2 / p, index=r.index)
        X = np.column_stack([state.har_inputs(x, of.index), np.log((deribit.known_at(dvol, of.index) / 100) ** 2)])
    out["sigma_model"] = "HAR + DVOL" if X is not None else "seasonal EWMA"
    if asset.get("har_dvol") and X is None:
        out["notes"] = ["DVOL unavailable or stale: sigma from the seasonal EWMA model (article 17)"]
    vol = {}
    for name, n in state.H_BARS.items():
        a, b = state.horizon_variance(of, tables, n)
        R, RV = state.targets(bars, of.index, n)
        hz = pd.Timedelta(minutes=15 * n)
        f = b
        if X is not None:
            sp = b / of.v.to_numpy()
            with np.errstate(divide="ignore", invalid="ignore"):
                y = np.where(RV > 0, np.log(RV / sp), np.nan)
            f = state.har_forecast(X, y, of.index, hz) * sp
        c = state.calibration(of.index, R ** 2 / f, hz, min_days=asset["cal_min_days"])
        m = year & ~np.isnan(R) & ~np.isnan(c) & ~np.isnan(f)
        z2 = float(np.mean(R[m] ** 2 / (c[m] * f[m]))) if m.any() else float("nan")
        vol[name] = {"hours": n / 4, "sigma_A": math.sqrt(a[-1]), "sigma_B": math.sqrt(b[-1]), "c": float(c[-1]),
                     "sigma": math.sqrt(c[-1] * f[-1]), "z2_365d": z2, "z2_n": int(m.sum()),
                     "grade": state.grade_z2(z2) if m.any() else "NA"}
    if any(not np.isfinite(x["sigma"]) for x in vol.values()):
        out["problems"].append("sigma undefined at the origin")
        out["data_ok"] = False
        return out
    out["vol"] = vol

    e = state.residuals(r, v, p)
    ok = ~np.isnan(e) & np.asarray(r.index >= t - pd.Timedelta("365D"))
    pf = tab[(state.week_slot(pd.DatetimeIndex([t]))[0] + np.arange(FAN_HOURS * 4)) % state.WEEK]
    paths = state.simulate(v.loc[t], pf, e[ok], n_paths, np.random.default_rng(seed))
    c0 = out["close"]
    out["fan"] = {"hours": list(range(0, FAN_HOURS + 1)),
                  "q": [[c0] * len(Q)] + [[float(c0 * math.exp(x)) for x in np.quantile(paths[:, 4 * h - 1], Q)]
                                          for h in range(1, FAN_HOURS + 1)]}
    # Example paths: the simulated path closest (squared distance, hourly) to each quantile track, so each line is a
    # realistic single path that stays near the 10/25/50/75/90% band edges. Illustration only.
    hourly = paths[:, 3:4 * FAN_HOURS:4]
    track = np.quantile(hourly, EXAMPLE_Q, axis=0)
    pick = [int(np.argmin(((hourly - q) ** 2).sum(1))) for q in track]
    out["fan"]["paths"] = [[c0] + [float(c0 * math.exp(x)) for x in hourly[i]] for i in pick]
    out["hist"] = {}
    for h in (24, FAN_HOURS):
        x = paths[:, 4 * h - 1] * 100
        counts, edges = np.histogram(x, bins=40)
        out["hist"][h] = {"counts": counts.tolist(), "edges": edges.tolist(), "p_up": float((x > 0).mean())}
    out["touch"], out["grid"] = {}, []
    for h in GRID_HOURS:
        seg = paths[:, :4 * h]
        s = math.sqrt(v.loc[t] * pf[:4 * h].sum())
        out["touch"][h] = {k: {"up": float((seg.max(1) >= k * s).mean()), "down": float((seg.min(1) <= -k * s).mean()),
                               "pct": k * s * 100} for k in TOUCH_K}
        lv = s * np.linspace(0.1, 5.0, 30)
        pdn, pup, pn = state.first_passage(seg, lv, lv)
        out["grid"].append({"hours": h, "down": lv.tolist(), "up": lv.tolist(), "p_down_first": pdn.round(4).tolist(),
                            "p_up_first": pup.round(4).tolist(), "p_neither": pn.round(4).tolist()})

    now_of = of.iloc[[-1]]
    out["momentum"] = {lb: float(state.momentum_z(bars, now_of, tables, n)[0]) for lb, n in state.LOOKBACK_BARS.items()}

    o07 = bars.index[(bars.index.hour == 7) & (bars.index.minute == 0) & (bars.index >= t - pd.Timedelta("365D"))]
    out["check_live"] = state.mc_check(bars, r, v, p, tables, o07, list(state.H_BARS.values()), n_paths=check_paths, seed=seed,
                                       min_pool_days=asset["pool_min_days"])
    out["atr15"] = float(atr(bars.tail(500)).iloc[-1])
    out["touch_board"] = {}
    for h, n_h in HOUR_NAME.items():
        sb, seg = vol[n_h]["sigma"], paths[:, :4 * h]
        out["touch_board"][n_h] = {"up": float((seg.max(1) >= sb).mean()), "down": float((seg.min(1) <= -sb).mean())}
    hourly = bars.close[bars.index.minute == 45].tail(FAN_HOURS)
    out["recent"] = {"t": [str(x + state.BAR) for x in hourly.index], "close": hourly.round(1).tolist()}
    dv = dvar[dvar.index <= t.floor("D")]
    out["vol_pct"] = float((dv.iloc[-366:-1] < dv.iloc[-1]).mean())          # today's daily sigma vs the last 365 days
    out["calc"] = {"data_ok": True, **COSTS, "atr15": out["atr15"], "funding_rate": live["funding_rate"],
                   "funding_interval_h": live["funding_interval_h"], "step": live["step"], "min_qty": live["min_qty"],
                   "min_notional": live["min_notional"], "mmr": MMR,
                   "sigma_by_hours": [{"hours": x["hours"], "sigma": x["sigma"]} for x in vol.values()],
                   "grid_horizons": out["grid"], "board_utc": str(now),
                   "states": {lb: str(state.state_of(np.array([z]))[0]) for lb, z in out["momentum"].items()}}
    return out


# ---------------------------------------------------------------- context: US events, cross-asset
def upcoming_events(now, days=7, path=EVENTS):
    """Scheduled CPI / NFP / FOMC releases in the next `days` (UTC times, New York daylight-saving rules)."""
    ev = pd.read_csv(path)
    hm = ev.event.map(RELEASE_NY)
    local = pd.to_datetime(ev.date) + pd.to_timedelta([h * 60 + m for h, m in hm], unit="m")
    ev["utc"] = local.dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    nxt = ev[(ev.utc > now) & (ev.utc <= now + pd.Timedelta(days=days))].sort_values("utc")
    return [{"event": e, "utc": t} for e, t in zip(nxt.event, nxt.utc)]


def cross_asset(closes, now):
    """Correlation of daily UTC log returns and the beta of each asset on QQQ, over the last 30 and 90 complete days.
    closes: {key: 15m close Series}."""
    day = now.floor("D")
    daily = pd.DataFrame({k: c[c.index < day].groupby(c.index[c.index < day].floor("D")).last() for k, c in closes.items()})
    ret = np.log(daily).diff().dropna()
    out = {}
    for w in (30, 90):
        x = ret.tail(w)
        if len(x) < w:
            continue
        cm = x.corr()
        out[w] = {"n": len(x), "corr": {f"{a}-{b}": float(cm.loc[a, b]) for a, b in (("BTC", "QQQ"), ("BTC", "GOLD"), ("QQQ", "GOLD"))},
                  "beta_btc_on_qqq": float(x.BTC.cov(x.QQQ) / x.QQQ.var())}
    return out


# ---------------------------------------------------------------- page
UI_JS = Path(__file__).with_name("board_ui.js")
ICON = Path(__file__).with_name("board_icon.png")          # made by lab/live/icon.py
UI_CSS = Path(__file__).with_name("board.css")
REGIMES = ((0.25, "Quiet"), (0.75, "Normal"), (0.95, "Elevated"), (1.01, "Extreme"))
LOOKBACK_TEXT = {"4h": "4 hours", "24h": "1 day", "72h": "3 days", "14d": "2 weeks", "65d": "3 months"}


def _f(x, d=2):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return f"{x:,.{d}f}"


def _pc(x, d=0):
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x * 100:.{d}f}%"


def _v(text, grade):
    """A value outside tolerance is coloured (amber / red); no label, GREEN is plain."""
    return text if grade in (state.GREEN, "NA") else f"<span class='g-{grade.lower()}'>{text}</span>"


def _grade_mc(raw):
    """mc_check output (keyed by bars) -> the research JSON shape (keyed by horizon name, graded)."""
    out = {}
    for name, n in state.H_BARS.items():
        x = raw.get(n) or raw.get(str(n))
        if not x:
            continue
        cov = {f"{int(float(k) * 100)}%": v for k, v in x["coverage"].items()}
        out[name] = {**x, "coverage": cov,
                     "grades": {**{k: state.grade_cover(int(k[:-1]) / 100, v) for k, v in cov.items()},
                                "kupiec": state.grade_kupiec(x["kupiec_p"]), "touch": state.grade_touch(x["touch_sim"], x["touch_obs"])}}
    return out


def confidence(h, d, ev):
    """High / Medium / Low from the worst L5 grade of this horizon (live z2, live and research MC checks); a horizon
    with fewer than 30 independent windows in the research sample is 'Too little data'."""
    if (ev or {}).get("volatility", {}).get(h, {}).get("insufficient"):
        return "Too little data"
    g = [d["vol"][h]["grade"]]
    for mc in (_grade_mc(d["check_live"]).get(h), (ev or {}).get("montecarlo", {}).get(h)):
        if mc:
            g += [mc["grades"]["90%"], mc["grades"]["touch"]]
    return "Low" if state.RED in g else "Medium" if state.AMBER in g else "High"


def validation_rows(label, vol, mc):
    rows = []
    for h in state.H_BARS:
        z, m = (vol or {}).get(h), (mc or {}).get(h)
        cells = [f"<td>{label}</td><td>{h}</td>", f"<td class='n'>{_v(_f(z['mean']), z['grade'])}</td>" if z else "<td>–</td>"]
        if m:
            cells += [f"<td class='n'>{_v(_pc(m['coverage'][k]), m['grades'][k])}</td>" for k in ("80%", "90%", "98%")]
            cells += [f"<td class='n'>{_v(_f(m['kupiec_p'], 3), m['grades']['kupiec'])}</td>",
                      f"<td class='n'>{_v(_pc(m['touch_sim']) + ' / ' + _pc(m['touch_obs']), m['grades']['touch'])}</td>",
                      f"<td class='n'>{m['origins']}</td>"]
        else:
            cells += ["<td>–</td>"] * 6
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return rows


def _tile(label, big, sub, cls=""):
    return f"<div class='tile {cls}'><div class='lbl'>{label}</div><div class='big'>{big}</div><div class='sub'>{sub}</div></div>"


def render(d, ev=None, mon=None, mom_tables=None, asset=ASSETS["BTC"], key="BTC", ctx=None):
    now_vn = d["now"].tz_convert(VN)
    off = d["clock_offset_ms"]
    clock_ok = abs(off) <= state.CLOCK_MAX_MS
    status = ("" if d["data_ok"] and clock_ok else
              "<br><span class='g-amber'>Clock off</span>" if d["data_ok"] else "<br><span class='g-red'>Data problem</span>")
    nav = "<nav>" + "".join(f"<a href='latest_{k}.html' class='{'on' if k == key else ''}'>{a['name']}</a>" for k, a in ASSETS.items()) + "</nav>"
    head = (nav + f"<header><div class='sym'>{asset['symbol']} <em>Perpetual · Binance</em></div>"
            + (f"<div class='px'>{_f(d['close'], 1)}</div>" if d["data_ok"] else "")
            + "<div class='live'><button id='refresh' title='Asks Binance for the price now. Model numbers stay those of the "
              "last build (every 15 min; Trading menu key 6 rebuilds now).'>&#8635; Update price</button>"
              "<div id='livepx' class='dim'></div></div>" +
            f"<div class='meta'>{d['now']:%d %b %Y %H:%M} UTC · {now_vn:%H:%M} Vietnam<br>last closed 15m bar {d['last_bar']:%H:%M} UTC"
            f"{status}</div></header><div id='age' class='g-amber'></div>")
    if ctx and ctx.get("collector"):
        text, ok = ctx["collector"]
        head += f"<div class='colline{'' if ok else ' g-amber'}'>{html.escape(text)}</div>"
    head += health_strip(d, asset, key, ctx)
    notes = list(d.get("notes", []))
    if d.get("gate") and d["gate"]["status"] == gate.DEGRADED:
        notes.append("Data quality DEGRADED: " + "; ".join(html.escape(x) for x in gate.reasons(d["gate"], {gate.DEGRADED})))
    if not clock_ok:
        notes.append(f"Local clock is {off / 1000:+.1f} s off Binance. Every time on this page uses Binance server time; "
                     "resync Windows Time before trading off your own clock.")
    if not d["data_ok"]:
        notes.append("NO NUMBERS SHOWN: " + "; ".join(html.escape(x) for x in d["problems"]))
        return _page(head + "".join(f"<div class='note bad'>{x}</div>" for x in notes), "", d["now"])
    note_html = "".join(f"<div class='note warn'>{x}</div>" for x in notes)

    c0, vol = d["close"], d["vol"]
    regime = next(name for lim, name in REGIMES if d["vol_pct"] < lim)
    st = d["calc"]["states"]

    def rng(h, k=1):
        s = k * vol[h]["sigma"]
        return f"{_f(c0 * math.exp(-s), 0)} – {_f(c0 * math.exp(s), 0)}"

    tiles = "".join([
        _tile("Typical move · next 4h", f"±{_pc(vol['4h']['sigma'], 1)}", f"{rng('4h')} <span class='dim'>(2 in 3 times)</span>"),
        _tile("Typical move · next 24h", f"±{_pc(vol['24h']['sigma'], 1)}", f"{rng('24h')} <span class='dim'>(2 in 3 times)</span>"),
        _tile("Volatility regime", regime, f"daily volatility above {_pc(d['vol_pct'])} of the last 365 days", regime.lower()),
        _tile("Recent move", f"<span class='{st['24h'].lower()}'>{st['24h']}</span> <span class='dim'>1d</span> · "
                             f"<span class='{st['14d'].lower()}'>{st['14d']}</span> <span class='dim'>2w</span>",
              "what already happened, not a forecast"),
    ])

    rows = []
    for h, x in vol.items():
        hh = x["hours"]
        tch = d["touch_board"].get(h)
        conf = confidence(h, d, ev)
        rows.append(f"<tr><td>{h}</td><td class='n'>±{_pc(x['sigma'], 2)}</td><td class='n'>{rng(h)}</td><td class='n'>{rng(h, 2)}</td>"
                    f"<td class='n'>{(_pc(tch['up']) + ' / ' + _pc(tch['down'])) if tch else '–'}</td>"
                    f"<td><span class='conf {conf.split()[0].lower()}'>{conf}</span></td></tr>")
    move = ("<table><thead><tr><th>Horizon</th><th class='n'>1σ</th><th class='n'>Likely range (68%)</th>"
            "<th class='n'>Wide range (95%)</th><th class='n'>Touches +1σ / −1σ</th><th>Confidence</th></tr></thead>"
            "<tbody>" + "".join(rows) + "</tbody></table>"
            "<p class='cap'>1σ = the size of a normal move over that horizon. Likely range: the price ends inside it about 2 times in 3. "
            "Touch: chance a 15m close reaches the edge of the likely range before the horizon ends (from the simulated paths; "
            "too high by about 15 points at 24h and longer). Large moves are the opposite: a 3σ drop within 3–5 days happened "
            "3–10 times more often than the paths say (BTC, article 22). Confidence comes from the model checks below.</p>")

    cells = {f"{c['lookback']}|{c['horizon']}": c for c in (ev or {}).get("momentum", [])}
    gauges, mrows = [], []
    for lb, z in d["momentum"].items():
        s_ = str(state.state_of(np.array([z]))[0])
        pos = min(max((z + 3) / 6, 0), 1) * 100
        gauges.append(f"<div class='gauge'><div class='lbl'>last {LOOKBACK_TEXT[lb]}</div><div class='state {s_.lower()}'>{s_}</div>"
                      f"<div class='bar'><i style='left:{pos:.1f}%'></i></div><div class='sub'>z {z:+.2f}</div></div>")
        tds = []
        for h in ("4h", "24h", "120h"):
            k = f"{lb}|{h}"
            if mom_tables and k in mom_tables and s_ in mom_tables[k]:
                x, base = mom_tables[k][s_], mom_tables[k]["ALL"]["p_up"]
                tds.append(f"<td class='n'>{_pc(x['p_up'])} <span class='dim'>vs {_pc(base)}</span></td>")
            else:
                tds.append("<td>–</td>")
        mrows.append(f"<tr><td>{LOOKBACK_TEXT[lb]}</td><td><span class='{s_.lower()}'>{s_}</span></td>" + "".join(tds) + "</tr>")
    informative = [k for k, c in cells.items() if c["informative"]]
    if not mom_tables:
        momentum = ("<div class='gauges'>" + "".join(gauges) + "</div><p class='cap'>State: how far price moved over the lookback "
                    "compared with a normal move (z above +1 UP, below −1 DOWN). This market was listed too recently for frequency "
                    "tables of what followed. It is a description of the past, not a direction signal.</p>")
    else:
        momentum = None
    momentum = momentum or ("<div class='gauges'>" + "".join(gauges) + "</div>"
                "<table><thead><tr><th>Lookback</th><th>State now</th><th class='n'>Price higher 4h later</th>"
                "<th class='n'>24h later</th><th class='n'>5 days later</th></tr></thead><tbody>" + "".join(mrows) + "</tbody></table>"
                "<p class='cap'>State: how far price moved over the lookback compared with a normal move (z above +1 UP, below −1 DOWN). "
                "Table: how often price was higher afterwards when the state was the same (2022–2025) vs all hours. "
                + ("Cells that passed the tests: " + ", ".join(informative) if informative else
                   "No cell passed the tests after costs: read these as history, not as a direction signal.") + "</p>")

    calc = ("<div class='form'>"
            "<label>Side<select id='side'><option value=''>choose</option><option>LONG</option><option>SHORT</option></select></label>"
            f"<label>Entry<input id='entry' type='number' value='{c0:.1f}' step='0.1'></label>"
            "<label>Order<select id='entry_type'><option>taker</option><option>maker</option></select></label>"
            "<label>Stop<input id='sl' type='number' step='0.1'></label><label>Target<input id='tp' type='number' step='0.1'></label>"
            "<label>Hold (hours)<input id='holding_hours' type='number' value='24'></label>"
            "<label>Equity USDT<input id='equity' type='number' value='200'></label>"
            "<label>Risk %<input id='risk_pct' type='number' value='1' step='0.1'></label>"
            "<label>Leverage<input id='leverage' type='number' value='5'></label>"
            "<label>Setup<input id='setup' list='setups' placeholder='name'><datalist id='setups'><option>sweep</option>"
            "<option>absorption</option><option>breakout</option><option>retest</option></datalist></label>"
            "<label class='wide'>Note<input id='note'></label></div>"
            "<div id='out'></div>"
            "<div class='copyrow'><button id='copy'>Copy plan to paper journal</button><span id='copied' class='dim'>"
            "then press 7 in the Trading menu</span></div><textarea id='plan' rows='2' readonly></textarea>"
            f"<p class='cap'>Costs: taker {COSTS['taker'] * 100:.2f}% / maker {COSTS['maker'] * 100:.2f}%, entry slippage "
            f"{COSTS['slip_entry'] * 100:.2f}%, stop slippage max(0.02%, 0.1 × ATR15m = {_f(d['atr15'], 1)}), funding "
            f"{d['calc']['funding_rate'] * 100:.4f}% every {d['calc']['funding_interval_h']:.0f}h when your side pays. "
            f"Liquidation: isolated, maintenance margin {MMR * 100:.1f}% (tier 1, not checked on your account). "
            "Stop-first chance comes from the simulated paths and assumes entry near the current price.</p>")

    live_vol = {h: {"mean": x["z2_365d"], "grade": x["grade"]} for h, x in vol.items()}
    har = d.get("sigma_model") == "HAR + DVOL"
    a19 = _json(A19) if har else None
    vrows = ((validation_rows("2023–2025, HAR + DVOL σ", {h: x["z2_model"] for h, x in a19["C2_vs_B"].items()}, None) if a19 else [])
             + validation_rows(asset["evidence"] + (", EWMA σ" if har else ""),
                               {h: x["mean_z2"]["B_cal"] for h, x in ev["volatility"].items()} if ev else None,
                               ev["montecarlo"] if ev else None)
             + (validation_rows("Dec 2025 – Dec 2026, EWMA σ", {h: x["mean_z2"]["B_cal"] for h, x in mon["volatility"].items()},
                                mon["montecarlo"]) if mon else [])
             + validation_rows("last 365 days", live_vol, _grade_mc(d["check_live"])))
    checks = ("<table><thead><tr><th>Sample</th><th>h</th><th class='n'>Size check z²</th><th class='n'>80% band</th>"
              "<th class='n'>90% band</th><th class='n'>98% band</th><th class='n'>Tail test p</th><th class='n'>Touch sim / real</th>"
              "<th class='n'>Origins</th></tr></thead><tbody>" + "".join(vrows) + "</tbody></table>"
              "<p class='cap'>Size check: average of (real move / predicted 1σ)², 1.00 is perfect, 0.90–1.10 passes. Bands: share of "
              "real outcomes inside the simulated band, should equal the band. Amber: slightly outside tolerance; red: clearly outside. "
              "3–5 day tails (BTC): the 1% loss line was crossed 2–3% of the time in 2025–26; neither block bootstrap nor EVT "
              "fixed it (articles 22–23), so read it as a 2–3% line.</p>")
    internals = ("<table><thead><tr><th>h</th><th class='n'>Naive σ (daily × √time)</th><th class='n'>Session-aware σ</th>"
                 "<th class='n'>Calibration factor</th><th class='n'>Board σ</th></tr></thead><tbody>" +
                 "".join(f"<tr><td>{h}</td><td class='n'>{_pc(x['sigma_A'], 2)}</td><td class='n'>{_pc(x['sigma_B'], 2)}</td>"
                         f"<td class='n'>{_f(x['c'])}</td><td class='n'>{_pc(x['sigma'], 2)}</td></tr>" for h, x in vol.items()) +
                 "</tbody></table><p class='cap'>Session-aware σ: EWMA of 15m returns scaled by the usual volatility of each "
                 "15-minute slot of the week (New York hours are the busiest). Board σ = session-aware σ × calibration factor, "
                 "the factor being the average realised/forecast ratio of the last 365 days. Method and tests: research/article17."
                 + (" Board σ now comes from HAR + DVOL instead: the 1-, 7- and 30-day realised volatility (session-adjusted) plus "
                    "Deribit's implied volatility index, refitted monthly, then calibrated the same way. It beat the session-aware "
                    "model at every horizon in 2023–2025 (research/article19). The simulated paths still use the session-aware model."
                    if har else "") + "</p>")

    body = (head + note_html + f"<section class='tiles'>{tiles}</section>"
            + context_cards(ctx, key, c0, vol) +
            "<section class='card'><h2>Price: last 5 days and 5,000 simulated paths for the next 5</h2>"
            "<div id='fan' class='chart'></div><div class='legend'><span><i class='sw b50'></i>50%</span><span><i class='sw b80'></i>80%</span>"
            "<span><i class='sw b90'></i>90%</span><span><i class='sw b98'></i>98% of paths</span><span><i class='sw med'></i>median</span>"
            + "".join(f"<span><i class='sw ex' style='background:{c}'></i>path ~{q}%</span>" for c, q in zip(PATH_COLORS, ("10", "25", "50", "75", "90")))
            + "</div><p class='cap'>Example paths: 5 of the 5,000 simulations, each one "
            "the path that stays closest to the 10, 25, 50, 75 or 90% line. They show how price typically wanders, with "
            "pullbacks on the way; no single path is a forecast." + (" Bands and paths come from the session-aware model; the σ "
            "table uses HAR + DVOL (scaling the paths to it did not pass its test, research/article20)." if d.get("sigma_model") == "HAR + DVOL" else "")
            + "</p></section>"
            "<div class='grid2'><section class='card'><h2>Expected move by horizon</h2>" + move + "</section>"
            "<section class='card'><h2>Where price may end</h2><div class='seg' id='distseg'><button data-h='24' class='on'>24h</button>"
            "<button data-h='120'>5 days</button></div><div id='dist' class='chart'></div><div id='distcap' class='cap'></div></section></div>"
            "<section class='card'><h2>Momentum: how far price has already moved</h2>" + momentum + "</section>"
            "<section class='card'><h2>Trade plan</h2>" + calc + "</section>"
            "<details class='card'><summary>Model checks</summary>" + checks + "</details>"
            "<details class='card'><summary>Model internals</summary>" + internals + "</details>"
            "<footer>Descriptive tool: it never chooses a direction, entry, stop or target. Prices: Binance USD-M last price, "
            "15m bars, times in UTC.</footer>")
    view = {"symbol": asset["symbol"], "close": c0, "now": str(d["origin"]), "recent": d["recent"], "fan": d["fan"],
            "hist": {str(k): v for k, v in d["hist"].items()}}
    script = ("<script>const B = " + json.dumps(view) + ";\nconst CFG = " + json.dumps(d["calc"]) + ";\n"
              + CALC_JS.read_text(encoding="utf-8") + "\n" + UI_JS.read_text(encoding="utf-8") + "</script>")
    return _page(body, script, d["now"])


def _st(status):
    cls = {gate.DEGRADED: "g-amber", gate.STALE: "g-red", gate.INVALID: "g-red"}.get(status, "")
    return f"<b class='{cls}'>{status}</b>"


def _ago(ms, now):
    return "never" if ms is None else f"{(pd.Timestamp(now).timestamp() * 1000 - ms) / 3_600_000:.1f} h ago"


def health_strip(d, asset, key, ctx):
    """Per-asset facts: data gate status, collector status per dataset, data and forecast times, model, tail warning."""
    g = d.get("gate")
    rows = [("Data quality", _st(g["status"]) + (f" <span class='dim'>({html.escape('; '.join(gate.reasons(g, {gate.STALE, gate.INVALID})))})</span>"
                                                 if g["status"] in gate.BLOCKING else "") if g else "–"),
            ("Actual data time", f"last closed 15m bar ended {g['last_bar_end']:%Y-%m-%d %H:%M} UTC" if g and g["last_bar_end"] is not None else "–"),
            ("Built", f"{d['now']:%Y-%m-%d %H:%M} UTC from Binance klines fetched now")]
    h = ((ctx or {}).get("health") or {}).get(asset["symbol"])
    if h:
        parts = []
        for name, label in (("oi_5m", "open interest"), ("funding", "funding"), ("liquidations", "liquidations"),
                            ("order_book", "order book (L2)")):
            x = h.get(name)
            if not x:
                continue
            when = (f", last data {_ago(x.get('last_data_ms') or x.get('last_event_ms'), d['now'])}"
                    f", last ok sync {_ago(x['last_success_ms'], d['now'])}" if "last_success_ms" in x else
                    f", heartbeat {_ago(x.get('heartbeat_ms'), d['now'])}" if "heartbeat_ms" in x else "")
            parts.append(f"{label} {_st(x['status'])} <span class='dim'>({html.escape(x['why'])}{when})</span>")
        rows.append(("Collector", _st(h["status"]) + (" · " + " · ".join(parts) if parts else
                                                      f" <span class='dim'>({html.escape(h.get('why', ''))})</span>")))
    rows.append(("Model", html.escape(MODEL_VERSION) + (f"; σ table: {d['sigma_model']}" if d.get("sigma_model") else "")))
    if d.get("data_ok"):
        rows.append(("Forecast", f"from {d['origin']:%Y-%m-%d %H:%M} UTC, horizons 1h–{FAN_HOURS}h"))
    tail = TAIL_WARNING.get(key)
    rows.append(("Tail risk", f"<span class='g-amber'>{tail}</span>" if tail else
                 "<span class='dim'>not tested for this asset (articles 21–23 cover BTC only)</span>"))
    return "<dl class='facts'>" + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows) + "</dl>"


def context_cards(ctx, key, c0, vol):
    """US releases of the next 7 days (with the BTC event ratios of article 18) and cross-asset correlations."""
    if not ctx:
        return ""
    ratios = ctx.get("event_ratios") or {}
    rows = []
    for e in ctx["events"]:
        t = e["utc"]
        when = f"{t:%a %d %b} {t:%H:%M} UTC · {t.tz_convert(VN):%H:%M} VN"
        r = ratios.get(e["event"])
        fx = (f"{r['sigma_ratio_15m']:.1f}× / {r['sigma_ratio_4h']:.1f}×" if r and key == "BTC" else "–")
        rows.append(f"<tr><td>{e['event']}</td><td>{when}</td><td class='n'>{fx}</td></tr>")
    soon = [e for e in ctx["events"] if e["utc"] - ctx["now"] <= pd.Timedelta("24h")]
    warn = ""
    if soon:
        e = soon[0]
        hrs = (e["utc"] - ctx["now"]) / pd.Timedelta("1h")
        r = ratios.get(e["event"])
        extra = (f" On BTC the first 15 minutes after {e['event']} moved {r['sigma_ratio_15m']:.1f}× a normal 15 minutes and the "
                 f"next 4 hours {r['sigma_ratio_4h']:.1f}× (2022–2025). In 2023–2025, moves over 1h and 4h windows holding a release "
                 "were about 1.6× and 1.3× the board σ; widen the stop or cut size (research/article19)." if r and key == "BTC"
                 else " The σ on this page does not include scheduled releases.")
        warn = f"<div class='note warn'>{e['event']} in {hrs:.0f}h ({e['utc']:%H:%M} UTC, {e['utc'].tz_convert(VN):%H:%M} Vietnam).{extra}</div>"
    ev_html = ("<table><thead><tr><th>US release</th><th>Time</th><th class='n'>BTC move vs normal, 15m / 4h</th></tr></thead><tbody>"
               + ("".join(rows) or "<tr><td colspan='3' class='dim'>No CPI, NFP or FOMC in the next 7 days</td></tr>") + "</tbody></table>"
               "<p class='cap'>Official Fed / BLS dates. Ratios: size of BTC moves after the release vs the same time on quiet "
               "weekdays, 2022–2025 (article 18).</p>")
    cx = ctx.get("corr") or {}
    crows = "".join(f"<tr><td>{pair.replace('-', ' – ').replace('GOLD', 'Gold')}</td>"
                    + "".join(f"<td class='n'>{cx[w]['corr'][pair]:+.2f}</td>" if w in cx else "<td class='n'>–</td>" for w in (30, 90)) + "</tr>"
                    for pair in ("BTC-QQQ", "BTC-GOLD", "QQQ-GOLD"))
    beta = "".join(f"{w}d {cx[w]['beta_btc_on_qqq']:.2f}  " for w in (30, 90) if w in cx)
    cx_html = ("<table><thead><tr><th>Pair</th><th class='n'>30 days</th><th class='n'>90 days</th></tr></thead><tbody>" + crows +
               "</tbody></table><p class='cap'>Correlation of daily returns (+1 move together, 0 unrelated, −1 opposite). "
               f"BTC beta on QQQ: {beta or '–'} (BTC daily move per 1% QQQ move). Description of the past window, not a forecast.</p>")
    return (warn + "<div class='grid2'><section class='card'><h2>US events, next 7 days</h2>" + ev_html + "</section>"
            "<section class='card'><h2>Cross-asset</h2>" + cx_html + "</section></div>")


# Runs in the browser: the page is a static file, so its age is judged when it is viewed, not when it was built.
# Reload picks up the next scheduled build, unless the trade-plan form has been edited.
AGE_JS = """(function(){const built=+document.body.dataset.built,box=document.getElementById('age');let edited=false;
document.addEventListener('input',()=>{edited=true;});
function tick(){const m=(Date.now()-built)/60000;if(box&&m>%d){document.body.classList.add('stale');
box.textContent='Numbers from '+new Date(built).toISOString().slice(11,16)+' UTC, '+Math.round(m)+' min old: stale, do not use. Rebuild the board (menu key 6).';}}
tick();setInterval(tick,30000);setInterval(()=>{if(!edited)location.reload();},300000);})();""" % STALE_MIN


def _favicon():
    if not ICON.exists():
        return ""
    return "<link rel='icon' type='image/png' href='data:image/png;base64," + base64.b64encode(ICON.read_bytes()).decode() + "'>"


def _page(body, script, built=None):
    built_ms = "" if built is None else f" data-built='{int(pd.Timestamp(built).timestamp() * 1000)}'"
    if script and built is not None:
        script = script.replace("</script>", "\n" + AGE_JS + "</script>", 1)
    refresh = "<meta http-equiv='refresh' content='300'>" if not script and built is not None else ""  # no-number page
    return ("<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"{refresh}<title>BTCUSDT Market State Board</title>{_favicon()}<style>{UI_CSS.read_text(encoding='utf-8')}</style></head>"
            f"<body{built_ms}><div class='stars' aria-hidden='true'><i></i><i></i><i></i></div><main>{body}</main>{script}</body></html>")


def collector_status(now, path=DERIVS_DB):
    """(one plain-text line, ok) about lab/data/derivs_collector.py, read-only. ok=False when the liquidation stream
    has been silent too long or the last daily sync failed or is overdue. Liquidations are never shown as complete."""
    path = Path(path)
    if not path.exists():
        return "Derivatives collector: no data yet (lab/live/install_derivs_tasks.ps1 not installed?)", False
    db = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        last_liq = db.execute("SELECT MAX(recv_ms) FROM liquidations").fetchone()[0]
        runs = db.execute("SELECT job, symbol, status, MAX(started_ms) FROM sync_log GROUP BY job, symbol").fetchall()
    finally:
        db.close()
    now_ms = pd.Timestamp(now).timestamp() * 1000
    liq_min = None if last_liq is None else max(0.0, (now_ms - last_liq) / 60_000)   # local vs server clock
    last_sync = max((r[3] for r in runs), default=None)
    bad = sorted(f"{j} {s or ''}".strip() + f" {st}" for j, s, st, _ in runs if st != "ok")
    sync_h = None if last_sync is None else (now_ms - last_sync) / 3_600_000
    ok = (liq_min is not None and liq_min <= LIQ_SILENT_MIN and sync_h is not None and sync_h <= SYNC_MAX_H and not bad)
    liq = "no event yet" if liq_min is None else f"last event {liq_min:.0f} min ago"
    sync = "never" if sync_h is None else f"{sync_h:.0f} h ago" + (f", problems: {', '.join(bad)}" if bad else ", all ok")
    stopped = "" if liq_min is not None and liq_min <= LIQ_SILENT_MIN else " (stream not running: start the computer task)"
    return (f"Derivatives collector · liquidation stream {liq}{stopped} (snapshots, not the full feed) · "
            f"open interest / funding sync {sync}"), ok


# ---------------------------------------------------------------- IO
def live_facts(symbol, raw_dir, now):
    prem = binance._api_json("/fapi/v1/premiumIndex", {"symbol": symbol}, raw_dir)
    fund = binance.fetch_funding_api(symbol, now - pd.Timedelta("4D"), now, raw_dir)
    interval_h = fund.index.to_series().diff().median() / pd.Timedelta("1h")        # real fundingTime spacing, not 8h assumed
    # 1.2 MB, only lot sizes are read: one saved copy per UTC day is enough
    info = binance._api_json("/fapi/v1/exchangeInfo", {}, RAW / "exchangeInfo" / f"{now:%Y%m%d}")
    f = {x["filterType"]: x for x in next(s for s in info["symbols"] if s["symbol"] == symbol)["filters"]}
    return {"funding_rate": float(prem["lastFundingRate"]), "funding_interval_h": float(interval_h),
            "mark_price": float(prem["markPrice"]),
            "step": float(f["LOT_SIZE"]["stepSize"]), "min_qty": float(f["LOT_SIZE"]["minQty"]),
            "min_notional": float(f["MIN_NOTIONAL"]["notional"])}


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8")) if path and Path(path).exists() else None


def main(auto=False):
    """auto (scheduled refresh): only latest_*.html is rewritten; no dated page copy, no board.json, no browser."""
    run = pd.Timestamp.now(tz="UTC")
    raw_dir = RAW / run.strftime("%Y%m%d_%H%M%S")
    before = time.time() * 1000
    server = binance._api_json("/fapi/v1/time", {}, raw_dir)["serverTime"]
    _, offset = state.clock_status((before + time.time() * 1000) / 2, server)
    now = pd.Timestamp(server, unit="ms", tz="UTC")
    bars = {}
    for key, a in ASSETS.items():
        hist = load(f"{a['symbol']}_last_15m", include_holdout=True)[["open", "high", "low", "close"]]  # see article 17/18 notes
        new = binance.fetch_klines_api(a["symbol"], "15m", hist.index[-1] + state.BAR, now, "last", raw_dir / key)
        bars[key] = pd.concat([hist, new[["open", "high", "low", "close"]]])
    dvol = load("BTC_DVOL_1h", include_holdout=True)
    try:
        fresh = deribit.fetch_dvol(dvol.index[-1], now, raw_dir / "dvol")
        dvol = pd.concat([dvol, fresh[fresh.index + pd.Timedelta("1h") <= now]])
        dvol = dvol[~dvol.index.duplicated(keep="last")]
    except OSError as e:                                    # network: board falls back to model B (shown on the page)
        print("DVOL fetch failed:", e)
    events_json = _json(A18 / "events.json")
    ctx = {"now": now, "events": upcoming_events(now), "event_ratios": (events_json or {}).get("events"),
           "corr": cross_asset({k: b.close for k, b in bars.items()}, now), "collector": collector_status(now),
           "health": collector_health.health(DERIVS_DB, [a["symbol"] for a in ASSETS.values()], int(now.timestamp() * 1000))}
    OUT.mkdir(parents=True, exist_ok=True)
    for key, a in ASSETS.items():
        d = compute(bars[key], now, {"clock_offset_ms": offset, **live_facts(a["symbol"], raw_dir / key, now)}, asset=a,
                    dvol=dvol if a.get("har_dvol") else None)
        page = render(d, _json(a["eval"]), _json(a["monitor"]), _json(a["mom"]), asset=a, key=key, ctx=ctx)
        if not auto:
            (raw_dir / key / "board.json").write_text(json.dumps({k: v for k, v in d.items() if k != "calc"}, default=str), encoding="utf-8")
            (OUT / f"{key}_{now.tz_convert(VN):%Y-%m-%d_%H%M}.html").write_text(page, encoding="utf-8")
        (OUT / f"latest_{key}.html").write_text(page, encoding="utf-8")
        print(f"{key}: {'data ok' if d['data_ok'] else 'NO NUMBERS: ' + '; '.join(d['problems'])}")
    print("Board:", OUT / "latest_BTC.html")
    if not auto:
        window.open_page(OUT / "latest_BTC.html")


if __name__ == "__main__":
    main(auto="--auto" in sys.argv)
