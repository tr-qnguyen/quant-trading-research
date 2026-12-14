"""Daily paper-trading signals for NQ, S&P 500 and BTC (research/article12/design.md rules, owner-approved
2026-12-05). Downloads the latest closed daily bars, replays the article 12 rules with the SAME functions as the
backtest, and writes today's actions, a table and charts to research/live/.

This module reads data after the holdout cutoff on purpose: only to compute today's signal (recorded in
research/holdout.md). It prints no performance statistics of the holdout period.
RETIRED 2026-12-14 (see RETIRED below): running it only prints the reason and exits.
"""
import base64
import io
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from lab.backtest import stops
from lab.data import binance, qqq
from lab.signals import momentum, volatility

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "live"
RAW = ROOT / "data" / "raw" / "live"
LOOKBACKS = [20, 60, 120]
MARKETS = {"NQ": "%5ENDX", "S&P 500": "%5EGSPC", "BTC": "BTCUSDT"}
# CME micro futures for order-flow paper trading: USD per index point
CONTRACT = {"NQ": ("MNQ", 2.0), "S&P 500": ("MES", 5.0)}
DEFAULT_CONFIG = {"capital_usd": {"NQ": 100000, "S&P 500": 100000, "BTC": 1000}, "risk": stops.CFG["risk"],
                  "open_report": True}


def fetch(market, now):
    """Latest CLOSED daily bars (UTC), raw responses saved under data/raw/live/<date>/."""
    raw_dir = RAW / now.strftime("%Y-%m-%d")
    if market == "BTC":
        b = binance.fetch_klines_api("BTCUSDT", "1d", pd.Timestamp("2021-01-01", tz="UTC"), now, "last", raw_dir)
        return b[b.index + pd.Timedelta("1D") <= now]
    data = qqq.fetch_raw(qqq.YAHOO.format(ticker=MARKETS[market], end=int(now.timestamp())),
                         raw_dir / f"{market.replace(' ', '').replace('&', '')}.json")
    b = qqq.parse_yahoo(data)[0][["open", "high", "low", "close"]].dropna()
    return b[b.index <= now]                          # close_time index: only sessions that have closed


def next_day(index, market):
    return index[-1] + (pd.Timedelta("1D") if market == "BTC" else pd.offsets.BDay(1))


def decide(b, market, capital, risk):
    """Model state after the last close and the action for the next open."""
    r = volatility.daily_returns(b)
    r = pd.concat([r, pd.Series([np.nan], index=[next_day(b.index, market)])])   # slot for tomorrow's forecast
    var, _ = volatility.garch_forecast(r)
    sigma_next = np.sqrt(var).shift(-1).reindex(b.index)        # forecast for day t+1, known at the close of t
    direction = np.sign(momentum.tsmom_signal(b.close, LOOKBACKS))
    first = sigma_next.first_valid_index()
    _, tr = stops.run_risk_stops(b[b.index >= first], direction, sigma_next, 0.0, 0.0, 0.0)
    want = 0 if np.isnan(direction.iloc[-1]) else int(direction.iloc[-1])
    sigma = float(sigma_next.iloc[-1])
    last = float(b.close.iloc[-1])
    open_tr = tr[tr.reason == "open"]
    side = int(open_tr.side.iloc[0]) if len(open_tr) else 0
    stop_dist = stops.CFG["stop_sigma"] * sigma
    size = min(risk * capital / stop_dist, stops.CFG["max_lev"] * capital)
    names = {1: "LONG", -1: "SHORT", 0: "FLAT"}
    qty = ""
    contracts, real_risk = np.nan, np.nan
    if market in CONTRACT and want:
        code, mult = CONTRACT[market]
        contracts = round(size / (mult * last))          # whole contracts only
        real_risk = contracts * mult * last * stop_dist / capital
        qty = f" = {contracts:.0f} {code} (risk {real_risk:.1%})"
    elif want:
        qty = f" = {size / last:.4f} BTC"
    if side == want and side != 0:
        action = f"HOLD {names[side]} (stop {open_tr.stop.iloc[0]:,.2f})"
    elif side == 0 and want == 0:
        action = "STAY FLAT"
    elif side == 0:
        action = f"OPEN {names[want]} ~{size:,.0f} USD{qty}, stop ~{last * (1 - want * stop_dist):,.2f}"
    else:
        action = f"CLOSE {names[side]}" + (f", OPEN {names[want]} ~{size:,.0f} USD{qty}, stop ~{last * (1 - want * stop_dist):,.2f}"
                                           if want else "")
    rets = {n: last / b.close.iloc[-1 - n] - 1 for n in LOOKBACKS}
    return {"market": market, "date": b.index[-1].strftime("%Y-%m-%d"), "close": last,
            **{f"ret_{n}d": v for n, v in rets.items()}, "signal": names[want], "sigma_day": sigma,
            "stop_distance": stop_dist, "size_usd": size if want else 0.0, "contracts": contracts,
            "risk_with_contracts": real_risk, "position_now": names[side],
            "entry_price": float(open_tr.entry_price.iloc[0]) if side else np.nan,
            "stop_now": float(open_tr.stop.iloc[0]) if side else np.nan, "action": action}, direction, sigma_next, tr


def chart(b, market, row, direction, sigma_next, tr):
    """Price of the last 250 bars, model position shaded, current stop, and the GARCH volatility forecast."""
    b = b.iloc[-250:]
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(9, 5.5), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    ax.plot(b.index, b.close, color="black", lw=1.2)
    pos = pd.Series(0.0, index=b.index)
    for t in tr.itertuples():
        end = t.exit if pd.notna(t.exit) else b.index[-1]
        pos[(pos.index >= t.entry) & (pos.index <= end)] = t.side
    for side, color in ((1, "tab:green"), (-1, "tab:red")):
        ax.fill_between(b.index, b.close.min(), b.close.max(), where=pos == side, color=color, alpha=0.12,
                        step="mid", label="model LONG" if side == 1 else "model SHORT")
    for n in LOOKBACKS:
        t = b.index[-1 - n] if n < len(b) else None
        if t is not None:
            ax.scatter([t], [b.close[t]], color="tab:blue", zorder=3, s=18)
            ax.annotate(f"{n}d", (t, b.close[t]), textcoords="offset points", xytext=(0, 6), fontsize=8, ha="center")
    if not np.isnan(row["stop_now"]):
        ax.axhline(row["stop_now"], color="tab:orange", ls="--", lw=1, label=f"stop {row['stop_now']:,.0f}")
    ax.set_title(f"{market} — {row['date']}: {row['action']}", fontsize=10)
    ax.legend(fontsize=8, loc="upper left")
    ax2.plot(b.index, sigma_next.reindex(b.index) * 100, color="tab:purple", lw=1)
    ax2.set_ylabel("σ / day %", fontsize=8)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110)
    plt.close(fig)
    return buf.getvalue()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cfg_path = OUT / "config.json"
    if not cfg_path.exists():
        cfg_path.write_text(json.dumps(DEFAULT_CONFIG, indent=1), encoding="utf-8")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    now = pd.Timestamp.now(tz="UTC")
    rows, imgs = [], {}
    for m in MARKETS:
        b = fetch(m, now)
        row, direction, sigma_next, tr = decide(b, m, cfg["capital_usd"][m], cfg["risk"])
        rows.append(row)
        imgs[m] = chart(b, m, row, direction, sigma_next, tr)
    table = pd.DataFrame(rows)
    log = OUT / "signals.csv"
    table.assign(run_utc=now.isoformat()).to_csv(log, mode="a", header=not log.exists(), index=False)
    journal = OUT / "journal.csv"
    if not journal.exists():
        journal.write_text("date,market,model_action,my_entry_time,my_entry_price,my_stop,size_usd,"
                           "orderflow_reason,exit_time,exit_price,result_usd,notes\n", encoding="utf-8")
    show = table[["market", "date", "close", "ret_20d", "ret_60d", "ret_120d", "signal", "sigma_day", "stop_distance",
                  "size_usd", "contracts", "position_now", "stop_now", "action"]].copy()
    for c in ("ret_20d", "ret_60d", "ret_120d", "sigma_day", "stop_distance"):
        show[c] = show[c].map(lambda v: f"{v:+.1%}" if c.startswith("ret") else f"{v:.2%}")
    html = [f"<html><head><meta charset='utf-8'><title>Signals {now:%Y-%m-%d}</title></head>"
            "<body style='font-family:sans-serif;max-width:1000px;margin:auto'>",
            f"<h2>Daily signals — run {now:%Y-%m-%d %H:%M} UTC</h2>",
            f"<p>Paper capital per market: {cfg['capital_usd']} USD, risk {cfg['risk']:.0%} per trade. "
            "Size = risk ÷ stop distance (stop = 3 × GARCH daily σ), max 3× capital; NQ / S&P sizes in CME micro contracts (MNQ $2/pt, MES $5/pt). Execute at the next open; "
            "order flow may only time the entry, never flip the model's side.</p>",
            show.to_html(index=False, float_format=lambda v: f"{v:,.2f}")]
    for m, png in imgs.items():
        html.append(f"<h3>{m}</h3><img style='width:100%' src='data:image/png;base64,{base64.b64encode(png).decode()}'>")
    html.append("</body></html>")
    rep_dir = OUT / "reports"
    rep_dir.mkdir(exist_ok=True)
    rep = rep_dir / f"{now:%Y-%m-%d}.html"
    rep.write_text("\n".join(html), encoding="utf-8")
    print(table[["market", "date", "action"]].to_string(index=False))
    print("Report:", rep)
    if cfg.get("open_report", True) and hasattr(os, "startfile"):
        os.startfile(rep)


RETIRED = ("RETIRED 2026-12-14: article 12 rules have no edge (NQ p 0.51, S&P p 0.35, BTC p 0.087; T00098-T00100). "
           "This module no longer writes LONG / SHORT signals or position sizes. decide() stays for the reproduction test.")


if __name__ == "__main__":
    raise SystemExit(RETIRED)
