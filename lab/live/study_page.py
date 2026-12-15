"""Study guide page: research/journal/KIEN_THUC.md rendered as one HTML page in an Edge app window.
    python -m lab.live.study_page   (Trading menu key K) -> research/live/study/KIEN_THUC.html
Covers only the Markdown the guide uses: headings, paragraphs, lists, tables, fenced code, quotes, rules, and inline
code / bold / italic / links. No library: the guide is the only input.
"""
import html
import re
from pathlib import Path

from lab.live.window import open_page

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "research" / "journal" / "KIEN_THUC.md"
OUT = ROOT / "research" / "live" / "study" / "KIEN_THUC.html"

INLINE = [
    (re.compile(r"\*\*(.+?)\*\*"), r"<b>\1</b>"),
    (re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])"), r"<i>\1</i>"),
    (re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)"), r'<a href="\2">\1</a>'),
]
LIST_ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")


def inline(text):
    """Escape, then format; code spans are cut out first so nothing inside them is formatted."""
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for part in parts:
        if len(part) > 1 and part.startswith("`") and part.endswith("`"):
            out.append(f"<code>{html.escape(part[1:-1])}</code>")
            continue
        part = html.escape(part, quote=False)
        for pattern, repl in INLINE:
            part = pattern.sub(repl, part)
        out.append(part)
    return "".join(out)


def slug(text, used):
    base = re.sub(r"[^\w]+", "-", text.lower()).strip("-") or "section"
    name, n = base, 2
    while name in used:
        name, n = f"{base}-{n}", n + 1
    used.add(name)
    return name


def _table(rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    head, body = cells[0], cells[2:] if len(cells) > 1 and set("".join(cells[1])) <= set("-: ") else cells[1:]
    th = "".join(f"<th>{inline(c)}</th>" for c in head)
    trs = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body)
    return f"<div class='tw'><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>"


def _list(items):
    """items: (indent, ordered, text). Nested by indent; continuation lines are already joined to their item."""
    out, stack = [], []
    for indent, ordered, text in items:
        while stack and indent < stack[-1][0]:
            out.append(f"</li></{stack.pop()[1]}>")
        if stack and indent == stack[-1][0]:
            out.append("</li>")
        else:
            tag = "ol" if ordered else "ul"
            stack.append((indent, tag))
            out.append(f"<{tag}>")
        out.append(f"<li>{inline(text)}")
    while stack:
        out.append(f"</li></{stack.pop()[1]}>")
    return "".join(out)


def to_html(md):
    """Markdown text -> (body html, table of contents [(level, id, title)])."""
    lines = md.replace("\r\n", "\n").split("\n")
    out, toc, used, i = [], [], set(), 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append(f"<pre>{html.escape(chr(10).join(lines[i + 1:j]))}</pre>")
            i = j + 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            level, title = len(m.group(1)), m.group(2).strip()
            anchor = slug(title, used)
            if level in (2, 3):
                toc.append((level, anchor, title))
            out.append(f"<h{level} id='{anchor}'>{inline(title)}</h{level}>")
            i += 1
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            out.append("<hr>")
            i += 1
            continue
        if line.lstrip().startswith("|"):
            j = i
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                j += 1
            out.append(_table(lines[i:j]))
            i = j
            continue
        if line.startswith(">"):
            j = i
            while j < len(lines) and lines[j].startswith(">"):
                j += 1
            text = " ".join(l.lstrip(">").strip() for l in lines[i:j])
            out.append(f"<blockquote>{inline(text)}</blockquote>")
            i = j
            continue
        if LIST_ITEM.match(line):
            items = []
            while i < len(lines) and lines[i].strip():
                m = LIST_ITEM.match(lines[i])
                if m:
                    items.append([len(m.group(1)), m.group(2)[0].isdigit(), m.group(3)])
                elif lines[i].startswith((" ", "\t")) and items:
                    items[-1][2] += " " + lines[i].strip()
                else:
                    break
                i += 1
            out.append(_list(items))
            continue
        if not line.strip():
            i += 1
            continue
        j = i
        while (j < len(lines) and lines[j].strip() and not lines[j].startswith(("#", "```", ">"))
               and not lines[j].lstrip().startswith("|") and not LIST_ITEM.match(lines[j])):
            j += 1
        out.append(f"<p>{inline(' '.join(l.strip() for l in lines[i:j]))}</p>")
        i = j
    return "\n".join(out), toc


CSS = """
:root{color-scheme:dark}
body{margin:0;background:#0d1117;color:#d6dbe1;font:16px/1.65 "Segoe UI",system-ui,sans-serif}
nav{position:fixed;top:0;left:0;bottom:0;width:270px;overflow:auto;padding:22px 16px;background:#11161d;border-right:1px solid #222a33;font-size:14px}
nav a{display:block;color:#9fb0c2;text-decoration:none;padding:3px 6px;border-radius:5px}
nav a:hover{background:#1b2430;color:#fff}
nav a.l3{padding-left:20px;font-size:13px;color:#7d8b99}
nav .t{color:#fff;font-weight:600;margin:0 6px 12px}
main{margin-left:302px;max-width:900px;padding:28px 36px 120px}
h1{font-size:30px;color:#fff;margin:4px 0 8px}
h2{font-size:23px;color:#fff;margin:36px 0 10px}
h3{font-size:18px;color:#e8edf2;margin:28px 0 6px}
h4{font-size:16px;color:#c9d3dd;margin:20px 0 4px}
a{color:#58a6ff}
b{color:#fff}
code{background:#1b2430;color:#ffd580;padding:1px 5px;border-radius:4px;font:14px Consolas,monospace}
pre{background:#161d27;border:1px solid #263140;border-left:3px solid #2f81f7;padding:12px 16px;border-radius:6px;overflow:auto;font:15px/1.5 Consolas,monospace;color:#e6edf3}
.tw{overflow:auto;margin:10px 0}
table{border-collapse:collapse;font-size:14.5px;min-width:60%}
th,td{border:1px solid #263140;padding:6px 10px;text-align:left;vertical-align:top}
th{background:#161d27;color:#fff}
tr:nth-child(even) td{background:#10151c}
blockquote{margin:12px 0;padding:10px 16px;background:#132235;border-left:3px solid #58a6ff;border-radius:6px;color:#cfe3ff}
hr{border:0;border-top:1px solid #222a33;margin:28px 0}
li{margin:3px 0}
@media (max-width:900px){nav{display:none}main{margin-left:0}}
"""


def page(md):
    body, toc = to_html(md)
    links = "".join(f"<a class='l{lvl}' href='#{a}'>{inline(t)}</a>" for lvl, a, t in toc)
    title = next((l[2:].strip() for l in md.splitlines() if l.startswith("# ")), "Study guide")
    return (f"<!DOCTYPE html><html lang='vi'><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
            f"<style>{CSS}</style></head><body><nav><div class='t'>Contents</div>{links}</nav><main>{body}</main></body></html>")


def build(source=SOURCE, out=OUT):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(source.read_text(encoding="utf-8")), encoding="utf-8")
    return out


if __name__ == "__main__":
    print("opened:", open_page(build()))
