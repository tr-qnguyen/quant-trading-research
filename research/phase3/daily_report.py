"""Render output/dashboard_status.json as a one-page daily markdown report (no trade signal)."""
import json
from pathlib import Path

OUT = Path(__file__).parent / "output"


def asset_section(a):
    if "volatility" not in a:
        return [f"## {a['asset']}", "", f"Status: {a.get('status', 'BLOCKED')}", ""]
    v, pb = a["volatility"], a["probability_band"]
    L = [f"## {a['asset']} — evidence {a['evidence_label']}", "",
         f"- Last closed bar (UTC): {a['data_freshness']['last_closed_bar_utc_day']}"
         f"{'  **STALE**' if a['data_freshness']['stale'] else ''}",
         f"- Volatility ({v['model']}): sigma 1d {v['sigma_1d_pct']:.2f} %, 2d {v['sigma_2d_pct']:.2f} %, "
         f"regime **{v['regime']}** (percentile {'n/a' if v['percentile_vs_730d'] is None else round(v['percentile_vs_730d'])})",
         f"- Momentum state: {a['momentum_state']} (descriptive only; {a['directional_bias']})",
         f"- Trade signal: **{a['trade_signal']}**", "",
         "| momentum | 130 | 65 | 14 | 2 |", "|---|---|---|---|---|",
         "| ROC % | " + " | ".join(f"{a['momentum'][n]['roc_pct']:+.1f}" for n in ("130", "65", "14", "2")) + " |",
         "| z (vol-adjusted) | " + " | ".join(f"{a['momentum'][n]['z']:+.2f}" for n in ("130", "65", "14", "2")) + " |",
         "", f"### Monte Carlo price bands ({pb['method']})", "",
         "| horizon | 80 % | 90 % | 98 % |", "|---|---|---|---|"]
    for h, b in pb["bands"].items():
        L.append(f"| {h} | " + " | ".join(f"{b[c]['price'][0]:,.2f} – {b[c]['price'][1]:,.2f}" for c in ("80%", "90%", "98%")) + " |")
    touch = {h: b["touch_close_basis"] for h, b in pb["bands"].items() if "touch_close_basis" in b}
    if touch:
        L += ["", "### Monte Carlo: probability the daily close reaches a move (lower bound for intraday touch)", "",
              "| move | " + " | ".join(f"{h} down / up" for h in touch) + " |", "|---" * (len(touch) + 1) + "|"]
        for k in next(iter(touch.values())):
            L.append(f"| ±{k} | " + " | ".join(f"{t[k]['down']:.0%} / {t[k]['up']:.0%}" for t in touch.values()) + " |")
    L += ["", f"> {pb['warning']}", ""]
    return L


def main():
    d = json.loads((OUT / "dashboard_status.json").read_text(encoding="utf-8"))
    lines = [f"# Daily risk report — generated {d['generated_utc']}", "",
             "Risk description only. No directional signal has passed validation.", ""]
    for a in d["assets"].values():
        lines += asset_section(a)
    path = OUT / "daily_report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
