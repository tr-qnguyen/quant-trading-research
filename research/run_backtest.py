"""Backtest the ICT setups outside the holdout. Every run (failed ones too) is appended to research/trials.csv.
Run: python -m research.run_backtest --layer 0 --tp first --risk 0.02 --max-open 1
"""
import argparse
import json
from pathlib import Path

from lab.backtest import engine, metrics, trials
from lab.data.store import PROCESSED, load
from lab.signals import ict

STRATEGY, VERSION = "ict_fvg", "0.1.0"
TRADES = Path(__file__).parent / "trades"   # one trade log per trial, read by Module 5
# Tier-1 limits per symbol; ETH and SOL are UNVERIFIED conservative values (research/article3_design.md)
EXCHANGE_LIMITS = {"BTCUSDT": {}, "ETHUSDT": {"mmr": 0.005, "max_leverage": 100.0},
                   "SOLUSDT": {"mmr": 0.01, "max_leverage": 50.0}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", choices=sorted(EXCHANGE_LIMITS), default="BTCUSDT")
    ap.add_argument("--layer", type=int, choices=sorted(ict.LAYERS), required=True)
    ap.add_argument("--tp", choices=["first", "farthest", "fixed"], required=True)
    ap.add_argument("--risk", type=float, choices=[0.02, 0.03], required=True)
    ap.add_argument("--max-open", type=int, choices=[1, 3], required=True)
    ap.add_argument("--no-trend-filter", action="store_true", help="research article 1 variant")
    ap.add_argument("--stop-mode", choices=["swing", "wide"], default="swing", help="research article 2 variant")
    ap.add_argument("--reaction", action="store_true", help="research article 4 variant")
    args = ap.parse_args()

    signal_cfg = dict(ict.BASE_CFG, **ict.LAYERS[args.layer], tp_mode=args.tp, trend_filter=not args.no_trend_filter,
                      stop_mode=args.stop_mode, confirm_reaction=args.reaction)
    sym = args.symbol
    bt_cfg = dict(engine.BASE_CFG, risk_frac=args.risk, max_open=args.max_open, **EXCHANGE_LIMITS[sym])
    names = [f"{sym}_last_{k}" for k in ict.FREQ] + [f"{sym}_mark_15m", f"{sym}_funding"]
    record = {"strategy": STRATEGY, "strategy_version": VERSION, "timeframe": "15m entry, 1h/4h zones, 1d/4h trend",
              "data_hash": trials.data_hash([PROCESSED / f"{n}.parquet" for n in names]),
              "params": {"symbol": sym, "layer": args.layer, "signal": signal_cfg, "backtest": bt_cfg,
                         "engine_version": engine.ENGINE_VERSION},
              "costs": {k: bt_cfg[k] for k in ("fee_taker", "fee_maker", "slip_entry", "slip_stop_frac",
                                                 "slip_stop_atr")} | {"funding": "real fundingTime and rate"}}
    try:
        bars = {k: load(f"{sym}_last_{k}") for k in ict.FREQ}
        record.update(data_start=str(bars["15m"].index[0]), data_end=str(bars["15m"].index[-1]))
        setups = ict.ict_setups(bars, signal_cfg)
        trades, skipped = engine.run_backtest(setups, bars["15m"], load(f"{sym}_mark_15m"), load(f"{sym}_funding"),
                                              bt_cfg)
        s = metrics.summarize(trades, bt_cfg["initial_equity"])
        record.update(status="ok",
                      gross={k: v for k, v in s.items() if k.endswith("_gross")},
                      net={k: v for k, v in s.items() if k.endswith("_net")},
                      other={k: v for k, v in s.items() if not k.endswith(("_gross", "_net"))}
                      | {"setups": len(setups), "skipped": skipped.reason.value_counts().to_dict()})
    except Exception as e:
        record.update(status="failed", error=repr(e))
        trials.log_trial(record)
        raise
    tid = trials.log_trial(record)
    TRADES.mkdir(exist_ok=True)
    trades.to_parquet(TRADES / f"{tid}.parquet")
    print(f"{tid}: {json.dumps(s, default=str, indent=1)}")
    if s.get("ambiguous_pct", 0) > 5:
        print("WARNING: > 5% of trades hit stop and take-profit in the same bar -> SPEC requires a 1m re-check")


if __name__ == "__main__":
    main()
