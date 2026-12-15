from lab.live import study_page as sp

MD = """# Guide

Intro with **bold**, *italic*, `a<b` and [link](https://x.org).

## 1. Costs
| stop | need |
|---|---|
| 0.5% | 51% |

```
p = 1 / (1 + RR)   <keep>
```

- one
  continued
  - nested
- two

1. first
2. second

> note *here*

---
## 1. Costs
"""


def test_markdown_subset_renders_to_html():
    body, toc = sp.to_html(MD)
    assert "<h1 id='guide'>Guide</h1>" in body
    assert "<b>bold</b>" in body and "<i>italic</i>" in body
    assert "<code>a&lt;b</code>" in body
    assert '<a href="https://x.org">link</a>' in body
    assert "<th>stop</th>" in body and "<td>51%</td>" in body and "---" not in body.split("<pre>")[0]
    assert "<pre>p = 1 / (1 + RR)   &lt;keep&gt;</pre>" in body
    assert "<li>one continued<ul><li>nested</li></ul></li><li>two</li>" in body
    assert "<ol><li>first</li><li>second</li></ol>" in body
    assert "<blockquote>note <i>here</i></blockquote>" in body
    assert "<hr>" in body
    assert [a for _, a, _ in toc] == ["1-costs", "1-costs-2"]


def test_formatting_is_not_applied_inside_code():
    assert sp.inline("`**x**` and *y*") == "<code>**x**</code> and <i>y</i>"
    assert sp.inline("2 * 3 * 4") == "2 * 3 * 4"


def test_build_writes_the_page_with_a_contents_sidebar(tmp_path):
    src = tmp_path / "g.md"
    src.write_text(MD, encoding="utf-8")
    out = sp.build(src, tmp_path / "out" / "g.html")
    text = out.read_text(encoding="utf-8")
    assert "<title>Guide</title>" in text and "href='#1-costs'" in text


def test_the_real_study_guide_renders(tmp_path):
    text = sp.build(out=tmp_path / "k.html").read_text(encoding="utf-8")
    assert text.count("<h2 ") >= 10 and "$" not in text
