"""Monte Carlo charts (inline SVG) for the pre-session page, read from research/phase3/output/dashboard_status.json."""
import json
import math
from pathlib import Path

STATUS = Path(__file__).resolve().parents[2] / "research" / "phase3" / "output" / "dashboard_status.json"
LEVELS = ("98%", "90%", "80%")                       # widest first, so narrower bands paint on top
OPACITY = {"98%": 0.25, "90%": 0.45, "80%": 0.8}
W, ROW, LEFT, RIGHT = 560, 34, 44, 16


def _x(v, lo, hi):
    return LEFT + (v - lo) / (hi - lo) * (W - LEFT - RIGHT)


def band_chart(bands, close, live=None):
    """Nested horizontal bars: where the close may land after 1/2/5 days, at 80/90/98 % probability."""
    hs = list(bands)
    lo = min(bands[h]["98%"]["price"][0] for h in hs)
    hi = max(bands[h]["98%"]["price"][1] for h in hs)
    pad = (hi - lo) * 0.04
    lo, hi = lo - pad, hi + pad
    H = ROW * len(hs) + 34
    out = [f"<svg viewBox='0 0 {W} {H}' width='100%' role='img' aria-label='Monte Carlo price bands'>"]
    for i, h in enumerate(hs):
        y = 6 + i * ROW
        out.append(f"<text x='0' y='{y + 15}' fill='var(--muted)' font-size='12'>{h}</text>")
        for c in LEVELS:
            a, b = bands[h][c]["price"]
            out.append(f"<rect x='{_x(a, lo, hi):.1f}' y='{y + 4}' width='{_x(b, lo, hi) - _x(a, lo, hi):.1f}' height='16' "
                       f"rx='2' fill='var(--accent)' fill-opacity='{OPACITY[c]}'><title>{h} {c}: {a:,.2f} – {b:,.2f}</title></rect>")
    ybot = 6 + len(hs) * ROW
    for v, col, lab in ((close, "#fff", "close"), (live, "var(--warn)", "now")):
        if v is None or not (lo < v < hi):
            continue
        x = _x(v, lo, hi)
        out.append(f"<line x1='{x:.1f}' x2='{x:.1f}' y1='4' y2='{ybot}' stroke='{col}' stroke-width='1.5'"
                   f"{'' if lab == 'close' else ' stroke-dasharray=\"4 3\"'}/>"
                   f"<text x='{x:.1f}' y='{ybot + 12}' fill='{col}' font-size='11' text-anchor='middle'>{lab} {v:,.2f}</text>")
    out.append(f"<text x='{LEFT}' y='{H - 2}' fill='var(--muted)' font-size='11'>dark 80 % · mid 90 % · light 98 %"
               f"  ({lo:,.0f} – {hi:,.0f})</text></svg>")
    return "".join(out)


def touch_chart(touch):
    """Diverging bars: chance the daily close reaches -k % (left, red) or +k % (right, green)."""
    hs = list(touch)
    ks = list(touch[hs[0]])
    cw = 180
    H = 22 * len(ks) + 30
    out = [f"<svg viewBox='0 0 {cw * len(hs) + 40} {H}' width='100%' role='img' aria-label='Monte Carlo move probabilities'>"]
    for j, h in enumerate(hs):
        cx = 40 + j * cw + cw / 2
        out.append(f"<text x='{cx}' y='12' fill='var(--muted)' font-size='12' text-anchor='middle'>{h}</text>"
                   f"<line x1='{cx}' x2='{cx}' y1='18' y2='{H - 4}' stroke='var(--line)'/>")
        for i, k in enumerate(ks):
            y = 20 + i * 22
            d, u = touch[h][k]["down"], touch[h][k]["up"]
            half = cw / 2 - 30
            out.append(f"<rect x='{cx - d * half:.1f}' y='{y}' width='{d * half:.1f}' height='14' fill='var(--down)'>"
                       f"<title>{h}: down {k} {d:.0%}</title></rect>"
                       f"<rect x='{cx}' y='{y}' width='{u * half:.1f}' height='14' fill='var(--up)'>"
                       f"<title>{h}: up {k} {u:.0%}</title></rect>"
                       f"<text x='{cx - d * half - 3:.1f}' y='{y + 11}' fill='var(--text)' font-size='10' text-anchor='end'>{d:.0%}</text>"
                       f"<text x='{cx + u * half + 3:.1f}' y='{y + 11}' fill='var(--text)' font-size='10'>{u:.0%}</text>")
    for i, k in enumerate(ks):
        out.append(f"<text x='0' y='{31 + i * 22}' fill='var(--muted)' font-size='11'>±{k}</text>")
    out.append("</svg>")
    return "".join(out)


def section(live_prices=None, path=STATUS):
    """HTML for every asset with probability bands; empty string when phase 3 output is missing."""
    if not path.exists():
        return ""
    d = json.loads(path.read_text(encoding="utf-8"))
    cards = []
    for name, a in d["assets"].items():
        pb = a.get("probability_band")
        if not pb:
            cards.append(f"<section><h2>{name} — Monte Carlo</h2><div class='body'><p class='note'>"
                         f"{a.get('status', 'BLOCKED')}: no validated price-path model.</p></div></section>")
            continue
        bands = {h: {c: b[c] for c in LEVELS} for h, b in pb["bands"].items()}
        close = (bands[next(iter(bands))]["80%"]["price"][0] / math.exp(pb["bands"][next(iter(bands))]["80%"]["log_return"][0]))
        live = (live_prices or {}).get(name)
        touch = {h: b["touch_close_basis"] for h, b in pb["bands"].items() if "touch_close_basis" in b}
        body = [f"<p class='note'>{pb['method']} · evidence {a.get('evidence_label')} · last close "
                f"{a['data_freshness']['last_closed_bar_utc_day']} UTC · sigma 1d {a['volatility']['sigma_1d_pct']:.2f} %"
                f" ({a['volatility']['regime'] or 'regime n/a'})</p>",
                "<h3 class='note'>Where the daily close may land</h3>", band_chart(bands, close, live)]
        if touch:
            body += ["<h3 class='note'>Chance the daily close reaches the move (intraday wicks reach it more often)</h3>",
                     touch_chart(touch)]
        body.append(f"<p class='note'>{pb['warning']}. Anchored on the last daily close, not on the live price.</p>")
        cards.append(f"<section><h2>{name} — Monte Carlo <span class='tag'>risk only, no signal</span></h2>"
                     f"<div class='body'>{''.join(body)}</div></section>")
    return (f"<div class='grid' style='margin-top:12px'>{''.join(cards)}</div>"
            f"<p class='note'>Monte Carlo generated {d['generated_utc'][:16]} UTC (research/phase3/output).</p>")
