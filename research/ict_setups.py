"""List ICT setups outside the holdout so the owner can check them against the real trade journal (SPEC Module 3).
Run: python -m research.ict_setups -> research/ict_setups.csv. Setups only, no P&L: not a backtest, not a trial.
"""
import pandas as pd

from lab.data.store import load
from lab.signals import ict

LAYERS = [0, 4]  # layer 0 = base rules, layer 4 = all implemented layers incl. M15 confirmation
TP_MODE = "first"


def main():
    bars = {k: load(f"BTCUSDT_last_{k}") for k in ict.FREQ}
    out = pd.concat([ict.ict_setups(bars, dict(ict.BASE_CFG, **ict.LAYERS[layer], tp_mode=TP_MODE)).assign(layer=layer)
                     for layer in LAYERS], ignore_index=True)
    path = "research/ict_setups.csv"
    out.to_csv(path, index=False)
    print(f"Wrote {path}: {out.groupby('layer').size().to_dict()} setups, "
          f"{bars['15m'].index[0]:%Y-%m-%d} -> {bars['15m'].index[-1]:%Y-%m-%d}")


if __name__ == "__main__":
    main()
