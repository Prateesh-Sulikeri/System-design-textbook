#!/usr/bin/env python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_book as bb

BASE = bb.BASE
chapter_map = {"1": "ch1", "4": "ch4"}

text, title = bb.load_chapter("_test_ch01.md", 1, "ch1", chapter_map)
print("TITLE:", title)

md = bb.markdown.Markdown(
    extensions=["extra", "admonition", "toc", "codehilite", "sane_lists"],
    extension_configs={"codehilite": {"guess_lang": False, "pygments_style": "friendly"}},
)
chapter_html = md.convert(text)

full_html = f'''<!doctype html><html><head><meta charset="utf-8"><title>Test</title>
<style>{open(os.path.join(BASE, "style.css")).read()}</style></head>
<body><div class="chapter">{chapter_html}</div></body></html>'''

out_html = os.path.join(BASE, "out", "test.html")
os.makedirs(os.path.join(BASE, "out"), exist_ok=True)
with open(out_html, "w") as f:
    f.write(full_html)

bb.HTML(out_html, base_url=BASE).write_pdf(os.path.join(BASE, "out", "test.pdf"))
print("OK -> out/test.pdf")
