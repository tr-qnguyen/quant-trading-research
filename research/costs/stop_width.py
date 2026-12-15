"""Cost drag by stop width: how much of 1R the board's costs take, and the win rate needed to break even.

    python -m research.costs.stop_width  -> research/costs/stop_width.md
Pure arithmetic with the board's cost model (lab/live/board_calc.js lossUnit / gainUnit, taker entry, maker target).
No backtest, no trial: nothing is chosen from market outcomes. ATR and funding inputs are 2024-2025 medians / p90.
"""
from pathlib import Path

from lab.data.store import load
from lab.signals.structure import atr
from research.article25.run import risk_and_rr

OUT = Path(__file__).resolve().parent / "stop_width.md"
WIDTHS = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0)          # stop distance, % of price
GROSS_RR = (1.5, 2.0)


def drag(width_pct, gross_rr, atr_frac, rate, hold_h, side="LONG", price=100.0):
    """(extra loss on a stop-out in R, net reward/risk, break-even win rate) for a stop `width_pct` % away."""
    s = 1 if side == "LONG" else -1
    stop = price * (1 - s * width_pct / 100)
    target = price * (1 + s * gross_rr * width_pct / 100)
    loss, rr = risk_and_rr(side, price, stop, target, atr_frac * price, rate, 8, hold_h)
    return loss / (price * width_pct / 100) - 1, rr, 1 / (1 + rr)


def inputs():
    b = load("BTCUSDT_last_15m")
    x = (atr(b) / b.close)["2024":]
    r = load("BTCUSDT_funding").rate["2024":]
    return {"atr_median": float(x.median()), "atr_p90": float(x.quantile(0.9)), "funding_median": float(r.median()),
            "funding_p90": float(r.quantile(0.9))}


def table(atr_frac, rate, hold_h):
    rows = ["| stop width | extra loss on a stop-out | net R:R (gross 1.5) | win rate needed | net R:R (gross 2) | win rate needed |",
            "|---|---|---|---|---|---|"]
    for w in WIDTHS:
        cells = [f"{w:g} %"]
        for g in GROSS_RR:
            extra, rr, be = drag(w, g, atr_frac, rate, hold_h)
            if g == GROSS_RR[0]:
                cells.append(f"{extra:.2f} R")
            cells += [f"{rr:.2f}", f"{be:.0%}"]
        rows.append("| " + " | ".join(cells) + " |")
    return "\n".join(rows)


def main():
    k = inputs()
    text = f"""# Cost drag by stop width (BTCUSDT perp, board cost model)

`python -m research.costs.stop_width`. Arithmetic only (no backtest, no trial). Costs: taker entry 0.05 % + entry
slippage 0.01 %, stop exit taker 0.05 % + slippage max(0.02 %, 0.1 × ATR15), target exit maker 0.02 %, funding paid by
a LONG at the 2024–25 median rate {k['funding_median'] * 100:.4f} % per 8 h. Without costs the win rate needed is
40 % for R:R 1.5 and 33 % for R:R 2.

## Normal market (ATR15 = 2024–25 median, {k['atr_median'] * 100:.2f} % of price), LONG held up to 24 h

{table(k['atr_median'], k['funding_median'], 24)}

## Fast market (ATR15 = 2024–25 90th percentile, {k['atr_p90'] * 100:.2f} %), LONG held up to 24 h

{table(k['atr_p90'], k['funding_p90'], 24)}

## How to read it

- "Extra loss on a stop-out": a stop that should cost 1 R costs 1 R plus this, from fees and slippage.
- Below about 0.5 % the costs eat a large part of every trade: the win rate needed rises far above the 40 % / 33 %
  that the chart picture suggests. Article 25 measured the same thing: plans with a half-σ 4-hour stop lost 0.21 R
  each on average.
- Practical rule for the paper journal: use a stop of at least about 0.75–1 % on BTC unless the setup has a
  measured edge large enough to pay the higher cost. The board's trade calculator shows the exact net R:R for a plan.
"""
    OUT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
