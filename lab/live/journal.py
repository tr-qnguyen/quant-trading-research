"""Trade journal scoring for discretionary trades (research/journal/HUONG_DAN.md). Every row is written BEFORE the
outcome is known; skipped setups stay in the file (taken = N) so the record is not cherry-picked.

Net R per trade = net_pnl_usd / risk_usd: net_pnl_usd is the result after fees and funding (copy it from the
exchange trade history), risk_usd the planned loss at the stop fixed before entry. Run: python -m lab.live.journal  -> prints the summary and writes research/journal/score.md
"""
from pathlib import Path

import numpy as np
import pandas as pd

from lab.validation import evaluate

ROOT = Path(__file__).resolve().parents[2]
JOURNAL = ROOT / "research" / "journal" / "trade_journal.csv"
COLUMNS = ["id", "date_vn", "market", "side", "setup", "entry", "stop", "target", "risk_usd", "taken", "reason",
           "net_pnl_usd", "followed_plan", "notes"]
MIN_TRADES = 100           # SPEC: no conclusion below 100 closed trades


def net_r(j):
    """Net R of closed, taken trades (closed = net_pnl_usd filled in)."""
    done = j[(j.taken.astype(str).str.upper() == "Y") & j.net_pnl_usd.notna() & (j.risk_usd > 0)]
    return done.assign(net_r=done.net_pnl_usd / done.risk_usd)


def score(j):
    t = net_r(j)
    r = t.net_r.to_numpy()
    tstat, p = evaluate.t_test_mean(r)
    out = {"setups logged": len(j), "taken": int((j.taken.astype(str).str.upper() == "Y").sum()), "closed": len(r),
           "mean net R": r.mean() if len(r) else np.nan, "win rate": (r > 0).mean() if len(r) else np.nan,
           "total net R": r.sum(), "t": tstat, "p (H0 mean <= 0)": p,
           "followed plan %": (t.followed_plan.astype(str).str.upper() == "Y").mean() * 100 if len(r) else np.nan}
    by = {k: g.net_r.agg(["count", "mean"]) for k, g in t.groupby(["market", "setup"])} if len(r) else {}
    return out, by


def ensure_template(path=JOURNAL):
    """Create the journal, or switch an older header to COLUMNS, only while it holds no rows (never touches data)."""
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    if len(lines) <= 1 and (not lines or lines[0].split(",") != COLUMNS):
        path.write_text(",".join(COLUMNS) + "\n", encoding="utf-8-sig")


def main():
    ensure_template()
    j = pd.read_csv(JOURNAL, encoding="utf-8-sig")
    out, by = score(j)
    verdict = (f"Only {out['closed']} closed trades: below {MIN_TRADES}, no conclusion yet."
               if out["closed"] < MIN_TRADES else
               "Edge supported (p < 0.05, mean > 0) — still check it is not one market or one lucky month."
               if out["p (H0 mean <= 0)"] < 0.05 and out["mean net R"] > 0 else "No evidence of an edge.")
    lines = ["# Journal score\n", *(f"- {k}: {v:.3f}" if isinstance(v, float) else f"- {k}: {v}" for k, v in out.items()),
             "", f"**{verdict}**", "", "## By market and setup (descriptive)", ""]
    lines += [f"- {m} {s}: {int(v['count'])} trades, mean {v['mean']:+.2f}R" for (m, s), v in by.items()]
    (JOURNAL.parent / "score.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
