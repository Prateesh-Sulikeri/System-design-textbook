#!/usr/bin/env python
"""Assemble the Prerequisites companion book from whatever modules ROADMAP.md marks done.

Deliberately independent of research/pipeline/build_book.py (separate script, separate
output, separate CSS) -- this book has its own, much lighter shape (flat list of short
refresher modules, no Parts, no chapter numbers, diagrams optional).

The main pipeline's build_book.py hardcodes its chapter list in PART_I/PART_II. This script
avoids that: it parses the "## Modules" table in prerequisites/ROADMAP.md at build time and
includes every row whose Status is `done`, in table order. Adding a new module is just adding
a row to that table (the checkpoint stage already does this) -- no code change, no re-running
this script with new arguments. Re-run it and the new module appears.
"""
import hashlib
import os
import re
import sys

import markdown
import requests
from weasyprint import HTML

BASE = os.path.dirname(os.path.abspath(__file__))        # prerequisites/pipeline/
ROOT = os.path.abspath(os.path.join(BASE, ".."))          # prerequisites/
CHAP_DIR = os.path.join(ROOT, "chapters")
ROADMAP_PATH = os.path.join(ROOT, "ROADMAP.md")
OUT_DIR = os.path.join(BASE, "out")
DIAG_DIR = os.path.join(OUT_DIR, "diagrams")
os.makedirs(DIAG_DIR, exist_ok=True)

# Same htmlLabels-off trick as the main build: Mermaid's default <foreignObject> text labels
# render as empty boxes in WeasyPrint's PDF output. No prereq module uses a diagram yet, but
# this makes the script forward-compatible with one that does, at zero cost when absent.
MERMAID_CONFIG = '%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%\n'
MERMAID_RE = re.compile(r"```mermaid\n(.*?)```\n?", re.DOTALL)
MODULE_HEADING_RE = re.compile(r"^##\s+Prerequisite:\s*(.+?)\s*$", re.MULTILINE)


def parse_modules(roadmap_path):
    """Read the '## Modules' table in ROADMAP.md; return `done` rows in table order.

    This is the whole "don't hardcode the chapter list" mechanism: the table is the single
    source of truth for both status tracking (already true before this script existed) and
    build membership/order (new as of this script).
    """
    with open(roadmap_path, encoding="utf-8") as f:
        text = f.read()

    section_match = re.search(r"^## Modules\s*$(.*?)(?:\n## |\Z)", text, re.MULTILINE | re.DOTALL)
    if not section_match:
        print("No '## Modules' section found in ROADMAP.md", file=sys.stderr)
        return []

    table_lines = [
        line.strip() for line in section_match.group(1).splitlines()
        if line.strip().startswith("|") and line.strip().endswith("|")
    ]
    if len(table_lines) < 3:  # header + separator + at least one data row
        return []

    header = [c.strip().rstrip("/").lower() for c in table_lines[0].strip("|").split("|")]

    modules = []
    for line in table_lines[2:]:  # skip header row and the "---" separator row
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) != len(header):
            print(f"  -- skipping malformed table row: {line}", file=sys.stderr)
            continue
        row = dict(zip(header, cols))
        if row.get("status", "").strip("`") != "done":
            continue
        modules.append(row)
    return modules


def render_mermaid(code: str, key: str) -> str:
    source = code if code.lstrip().startswith("%%{init") else MERMAID_CONFIG + code
    h = hashlib.sha1(source.encode("utf-8")).hexdigest()[:12]
    fname = f"{key}_{h}.svg"
    fpath = os.path.join(DIAG_DIR, fname)
    if not os.path.exists(fpath):
        resp = requests.post(
            "https://kroki.io/mermaid/svg",
            data=source.encode("utf-8"),
            headers={"Content-Type": "text/plain"},
            timeout=30,
        )
        if resp.status_code != 200:
            print(f"  !! kroki failed for {key} ({resp.status_code}): {resp.text[:200]}", file=sys.stderr)
            with open(fpath, "w") as f:
                f.write(
                    '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="80">'
                    '<rect width="400" height="80" fill="#fdf1ef" stroke="#c2410c"/>'
                    '<text x="10" y="45" font-size="12" fill="#c2410c">Diagram render failed</text></svg>'
                )
        else:
            with open(fpath, "wb") as f:
                f.write(resp.content)
    return f"diagrams/{fname}"


def process_mermaid_blocks(md_text: str, module_key: str) -> str:
    counter = {"n": 0}

    def repl(m):
        counter["n"] += 1
        rel = render_mermaid(m.group(1), f"{module_key}_fig{counter['n']}")
        return f'\n<figure class="diagram"><img src="{rel}" alt="diagram"/></figure>\n\n'

    return MERMAID_RE.sub(repl, md_text)


def inject_module_anchor(md_text: str, anchor_id: str) -> str:
    def repl(m):
        return f'## {m.group(1)} {{: #{anchor_id} .module-title}}'
    new_text, n = MODULE_HEADING_RE.subn(repl, md_text, count=1)
    return new_text


def load_module(row):
    slug = row["slug"]
    fname = row.get("chapters") or f"{slug}.md"
    path = os.path.join(CHAP_DIR, fname)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        text = f.read()

    title_match = MODULE_HEADING_RE.search(text)
    title = title_match.group(1) if title_match else row.get("module", slug)

    text = process_mermaid_blocks(text, slug)
    text = inject_module_anchor(text, slug)
    return {"slug": slug, "title": title, "feeds_into": row.get("feeds into", ""), "text": text}


def build_toc(modules):
    items = "\n".join(
        f'<li><a href="#{m["slug"]}"><span class="modtitle">{m["title"]}</span>'
        f'<span class="modfeeds">feeds into: {m["feeds_into"]}</span></a></li>'
        for m in modules
    )
    return f'<ul class="toc-list">{items}</ul>'


def build_cover(count):
    return f'''
<div class="cover">
  <div class="kicker">The Elite Engineer's Series &middot; Companion Volume</div>
  <h1>Prerequisites to System Design</h1>
  <div class="booktitle-sub">A Quick Refresher, Not a Textbook</div>
  <div class="subtitle">Short, on-demand background modules for readers who need a refresher
  before a specific main-textbook chapter. Generated one module at a time, only when a chapter's
  Prerequisites section names something worth backfilling.</div>
  <div class="meta-row">
    <div><strong>Modules so far</strong>{count}</div>
    <div><strong>Companion to</strong>System Design: The Elite Engineer's Textbook</div>
  </div>
</div>
'''


def main():
    modules_meta = parse_modules(ROADMAP_PATH)
    if not modules_meta:
        print("No `done` modules found in prerequisites/ROADMAP.md; nothing to build.", file=sys.stderr)
        sys.exit(1)

    loaded = []
    for row in modules_meta:
        mod = load_module(row)
        if mod is None:
            print(f"  -- skipping {row.get('slug')}: chapter file not on disk yet", file=sys.stderr)
            continue
        loaded.append(mod)

    if not loaded:
        print("Modules are listed `done` in ROADMAP.md but no chapter files exist.", file=sys.stderr)
        sys.exit(1)

    print(f"Building {len(loaded)} module(s) from {CHAP_DIR}")

    md = markdown.Markdown(
        extensions=["extra", "admonition", "toc", "codehilite", "sane_lists"],
        extension_configs={
            "codehilite": {"guess_lang": False, "linenums": False, "pygments_style": "friendly"},
            "toc": {"anchorlink": False},
        },
    )

    module_sections_html = []
    for mod in loaded:
        print(f"Processing {mod['slug']} ...")
        md.reset()
        module_sections_html.append(f'<div class="module">{md.convert(mod["text"])}</div>')

    toc_html = build_toc(loaded)
    cover_html = build_cover(len(loaded))

    with open(os.path.join(BASE, "style.css"), encoding="utf-8") as f:
        css = f.read()

    full_html = f'''<!doctype html>
<html><head><meta charset="utf-8"><title>Prerequisites to System Design</title>
<style>{css}</style>
</head><body>
{cover_html}
<div class="toc-page"><h1>Contents</h1><div class="toc-sub">{len(loaded)} module(s), generated on demand</div>{toc_html}</div>
{''.join(module_sections_html)}
</body></html>'''

    out_html_path = os.path.join(OUT_DIR, "prerequisites.html")
    with open(out_html_path, "w", encoding="utf-8") as f:
        f.write(full_html)
    print(f"Wrote {out_html_path} ({len(full_html)} bytes)")

    out_pdf_path = os.path.join(OUT_DIR, "Prerequisites_to_System_Design.pdf")
    HTML(out_html_path, base_url=OUT_DIR).write_pdf(out_pdf_path)
    print(f"Wrote {out_pdf_path}")


if __name__ == "__main__":
    main()
