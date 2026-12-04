"""Draw random ICT setups outside the holdout for the owner's visual check (SPEC Module 3 completion criterion).
Run: python -m research.setup_charts -> research/setup_charts/*.png + index.md.
Each chart ends at the signal bar, so the trade outcome is not shown and cannot bias the review.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from lab.data.store import load
from lab.signals import ict

OUT = Path(__file__).parent / "setup_charts"
CONFIG = {"seed": 20261204, "per_layer": {0: 5, 4: 5}, "tp_mode": "first", "bars_before_touch": 96, "zone_bars_before": 12,
          "blank_bars_after": 24}
UP, DOWN = "#2a9d8f", "#e63946"


def candles(ax, w):
    x = np.arange(len(w))
    color = np.where(w.close >= w.open, UP, DOWN)
    ax.vlines(x, w.low, w.high, color=color, lw=0.8)
    ax.bar(x, (w.close - w.open).abs().clip(lower=1e-9), bottom=np.minimum(w.open, w.close), color=color, width=0.7)
    step = max(len(w) // 8, 1)
    ax.set_xticks(x[::step], [f"{w.index[i]:%m-%d %H:%M}" for i in x[::step]], fontsize=7, rotation=30)
    ax.grid(alpha=0.15)


def zone_panel(ax, bars, s):
    """Zone timeframe: the rectangle starts at candle 1 of the 3-candle gap (an IFVG starts at the inverting candle)."""
    h = bars[s.zone_tf]
    step = pd.Timedelta(ict.FREQ[s.zone_tf])
    first = pd.Timestamp(s.zone_created) - (2 * step if s.zone_kind == "fvg" else pd.Timedelta(0))
    w = h.loc[first - CONFIG["zone_bars_before"] * step:pd.Timestamp(s.signal_time)]
    candles(ax, w)
    x0 = w.index.get_loc(first)
    ax.add_patch(plt.Rectangle((x0 - 0.4, s.zone_bottom), len(w) - x0, s.zone_top - s.zone_bottom,
                               color="#f4a261", alpha=0.35, lw=0))
    if s.zone_kind == "fvg":
        ax.axvspan(x0 - 0.5, x0 + 2.5, color="#bbbbbb", alpha=0.25, lw=0)
    ax.set_title(f"{s.zone_tf} chart: {s.zone_kind.upper()} {s.zone_bottom:,.1f}–{s.zone_top:,.1f} "
                 f"(grey band = the 3 candles)", fontsize=9)


def entry_panel(ax, m, s):
    lo = m.index.searchsorted(s.touch_time) - CONFIG["bars_before_touch"]
    w = m.iloc[max(lo, 0):m.index.searchsorted(s.signal_time) + 1]
    candles(ax, w)
    ax.axhspan(s.zone_bottom, s.zone_top, color="#f4a261", alpha=0.25, lw=0)
    t = w.index.get_loc(s.touch_time)
    ax.axvline(t, color="#888888", ls=":", lw=1)
    if s.stop_swing in w.index:
        k = w.index.get_loc(s.stop_swing)
        ax.plot(k, s.stop_level, "o", mfc="none", mec=DOWN, ms=9)
    right = len(w) - 1 + CONFIG["blank_bars_after"]
    for price, name, c in ((s.entry_ref, "entry ref", "#264653"), (s.stop, "stop", DOWN), (s.tp, "take profit", UP)):
        ax.hlines(price, len(w) - 1, right, color=c, lw=1.5)
        ax.text(right, price, f" {name} {price:,.1f}", va="center", fontsize=8)
    ax.set_xlim(-1, right + 16)
    ax.set_ylim(min(w.low.min(), s.stop, s.tp) * 0.998, max(w.high.max(), s.stop, s.tp) * 1.002)
    ax.set_title("M15 entry: dotted line = touch, red circle = swing low/high used for the stop "
                 "(stop = swing ± 0.2 ATR)", fontsize=9)


def draw(bars, s, path):
    fig, (a, b) = plt.subplots(1, 2, figsize=(16, 6), gridspec_kw={"width_ratios": [2, 3]})
    zone_panel(a, bars, s)
    entry_panel(b, bars["15m"], s)
    side = "LONG" if s.side == 1 else "SHORT"
    vn = pd.Timestamp(s.signal_time).tz_convert("Asia/Ho_Chi_Minh")
    fig.suptitle(f"#{s.chart} layer {s.layer} {side} — signal bar {s.signal_time:%Y-%m-%d %H:%M} UTC "
                 f"({vn:%H:%M} Vietnam), D1 and H4 trend {'up' if s.side == 1 else 'down'}, "
                 f"net R:R {s.rr_net:.2f}. Times on axes are UTC.", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    bars = {k: load(f"BTCUSDT_last_{k}") for k in ict.FREQ}
    rng = np.random.default_rng(CONFIG["seed"])
    picked = []
    for layer, k in CONFIG["per_layer"].items():
        s = ict.ict_setups(bars, dict(ict.BASE_CFG, **ict.LAYERS[layer], tp_mode=CONFIG["tp_mode"]))
        picked.append(s.iloc[np.sort(rng.choice(len(s), k, replace=False))].assign(layer=layer))
    picked = pd.concat(picked, ignore_index=True).sort_values("signal_time", ignore_index=True)
    picked["chart"] = np.arange(1, len(picked) + 1)
    rows = ["# ICT setups for visual check\n",
            f"Data: BTCUSDT last price {bars['15m'].index[0]:%Y-%m-%d} → {bars['15m'].index[-1]:%Y-%m-%d} "
            f"(holdout excluded). Config: `{CONFIG}`. Charts stop at the signal bar: outcome hidden.\n",
            "| # | layer | side | signal (UTC) | zone | entry ref | stop | tp | net R:R | correct setup? (yes / no, why) |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for s in picked.itertuples():
        draw(bars, s, OUT / f"{s.chart:02d}.png")
        rows.append(f"| [{s.chart}]({s.chart:02d}.png) | {s.layer} | {'long' if s.side == 1 else 'short'} | "
                    f"{s.signal_time:%Y-%m-%d %H:%M} | {s.zone_tf} {s.zone_kind} {s.zone_bottom:,.1f}–{s.zone_top:,.1f} | "
                    f"{s.entry_ref:,.1f} | {s.stop:,.1f} | {s.tp:,.1f} | {s.rr_net:.2f} | |")
    (OUT / "index.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("Wrote", len(picked), "charts to", OUT)


if __name__ == "__main__":
    main()
