#!/usr/bin/env python
"""Assemble Important Notes into one companion PDF spanning all volumes.

Deliberately independent of textbook/pipeline/build_book.py (separate script, separate output,
separate CSS) -- this book has its own shape: dense quick-reference entries, real openly-licensed
photos instead of original Mermaid artwork as the primary visual, grouped by volume.

Membership/order comes from root ROADMAP.md's "## Important Notes Status" table: every row whose
Notes-Status is `done`, in table order. Volume grouping (for section dividers) is cross-referenced
from each "## Volume N" table's own "#" column, since the Important Notes Status table itself is
flat. Adding a chapter's notes to the book is a ROADMAP.md edit (checkpoint already does this) --
no code change, re-run this script and the new entry appears.
"""
import hashlib
import mimetypes
import os
import re
import sys

import markdown
import requests
from weasyprint import HTML

BASE = os.path.dirname(os.path.abspath(__file__))          # notes/pipeline/
ROOT = os.path.abspath(os.path.join(BASE, ".."))            # notes/
CHAP_DIR = os.path.join(ROOT, "chapters")
ROADMAP_PATH = os.path.abspath(os.path.join(BASE, "..", "..", "ROADMAP.md"))
OUT_DIR = os.path.join(BASE, "out")
DIAG_DIR = os.path.join(OUT_DIR, "notes_diagrams")   # Mermaid fallback figures
IMG_DIR = os.path.join(OUT_DIR, "notes_images")      # cached openly-licensed photos
os.makedirs(DIAG_DIR, exist_ok=True)
os.makedirs(IMG_DIR, exist_ok=True)

MERMAID_CONFIG = '%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%\n'
MERMAID_RE = re.compile(r"```mermaid\n(.*?)```\n?", re.DOTALL)

# The exact two-line pattern notes-illustrator authors (see prompts/notes/notes_illustrating.md):
#   ![alt](url)
#   *Figure: <description>. Image: "<title>" by <author>, <source>, <license>.*
IMG_FIGURE_RE = re.compile(
    r'!\[([^\]]*)\]\((https?://[^\s)]+)\)\s*\n'
    r'\*Figure:\s*(.+?)\.\s*Image:\s*"(.+?)"\s*by\s*(.+?),\s*(.+?),\s*(.+?)\.\*',
    re.DOTALL,
)

NOTES_HEADING_RE = re.compile(r"^##\s+Important Notes:\s*Chapter\s+(\d+)\s*[—-]\s*(.+?)\s*$", re.MULTILINE)
VOLUME_HEADING_RE = re.compile(r"^##\s+Volume\s+([IVX]+)\s*[—-]\s*(.+?)\s*$", re.MULTILINE)
TABLE_ROW_RE = re.compile(r"^\|(.+)\|\s*$", re.MULTILINE)

VOLUME_ORDER = {"I": 1, "II": 2, "III": 3, "IV": 4}


def _parse_table_rows(section_text):
    rows = [r.strip() for r in TABLE_ROW_RE.findall(section_text)]
    if len(rows) < 3:
        return []
    header = [c.strip().rstrip("/") for c in rows[0].strip("|").split("|")]
    out = []
    for line in rows[2:]:  # skip header + separator
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) != len(header):
            continue
        out.append(dict(zip(header, cols)))
    return out


def parse_chapter_volumes(text):
    """Return {chapter_num: (volume_roman, volume_title)} by scanning every '## Volume N' table."""
    mapping = {}
    for m in VOLUME_HEADING_RE.finditer(text):
        roman, vol_title = m.group(1), m.group(2)
        # section body runs until the next '## ' heading
        rest = text[m.end():]
        next_heading = re.search(r"\n##\s", rest)
        section = rest[: next_heading.start()] if next_heading else rest
        for row in _parse_table_rows(section):
            num = row.get("#", "").strip()
            if num.isdigit():
                mapping[int(num)] = (roman, vol_title)
    return mapping


def parse_notes_status(text):
    """Return `done` rows from '## Important Notes Status', in table order."""
    m = re.search(r"^##\s+Important Notes Status\s*$", text, re.MULTILINE)
    if not m:
        print("Could not find '## Important Notes Status' heading in ROADMAP.md", file=sys.stderr)
        return []
    rest = text[m.end():]
    next_heading = re.search(r"\n##\s", rest)
    section = rest[: next_heading.start()] if next_heading else rest

    entries = []
    for row in _parse_table_rows(section):
        status = row.get("Notes-Status", "").strip("` ")
        if status != "done":
            continue
        num = row.get("#", "").strip()
        if not num.isdigit():
            continue
        fname = row.get("notes/chapters", "").strip("` ")
        entries.append({"num": int(num), "chapter": row.get("Chapter", "").strip(), "fname": fname})
    return entries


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
    return f"notes_diagrams/{fname}"


def process_mermaid_blocks(md_text: str, key: str) -> str:
    counter = {"n": 0}

    def repl(m):
        counter["n"] += 1
        rel = render_mermaid(m.group(1), f"{key}_fig{counter['n']}")
        return f'\n<figure class="diagram"><img src="{rel}" alt="diagram"/></figure>\n\n'

    return MERMAID_RE.sub(repl, md_text)


def download_image(url: str) -> str | None:
    """Fetch an openly-licensed image once, cache by content hash, return relative out/ path.

    Caching locally is required for two reasons: WeasyPrint's base_url resolution needs a local
    file to embed into the PDF, and a dead upstream URL months later shouldn't silently break a
    previously-built PDF.
    """
    h = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
    # Look for an already-cached file under this hash regardless of extension.
    for existing in os.listdir(IMG_DIR):
        if existing.startswith(h + "."):
            return f"notes_images/{existing}"
    try:
        resp = requests.get(url, timeout=30, headers={"User-Agent": "system-design-textbook-build/1.0"})
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"  !! failed to fetch image {url}: {e}", file=sys.stderr)
        return None
    ext = mimetypes.guess_extension(resp.headers.get("Content-Type", "").split(";")[0].strip()) or ".jpg"
    fname = f"{h}{ext}"
    with open(os.path.join(IMG_DIR, fname), "wb") as f:
        f.write(resp.content)
    return f"notes_images/{fname}"


def process_image_figures(md_text: str) -> str:
    def repl(m):
        alt, url, description, title, author, source, license_ = m.groups()
        local = download_image(url)
        if local is None:
            # fall back to a plain italic caption paragraph rather than breaking the build
            return f'\n<p><em>[Image unavailable at build time: "{title}" by {author}, {source}, {license_}]</em></p>\n\n'
        return (
            f'\n<figure class="photo"><img src="{local}" alt="{alt}"/>'
            f'<figcaption>{description}. '
            f'<span class="license">Image: &ldquo;{title}&rdquo; by {author}, {source}, {license_}.</span>'
            f'</figcaption></figure>\n\n'
        )

    return IMG_FIGURE_RE.sub(repl, md_text)


def inject_notes_anchor(md_text: str, anchor_id: str) -> str:
    def repl(m):
        num, title = m.group(1), m.group(2)
        return f'## Important Notes: Chapter {num} — {title} {{: #{anchor_id} .notes-title}}'
    new_text, _ = NOTES_HEADING_RE.subn(repl, md_text, count=1)
    return new_text


def extract_title(md_text: str, fallback: str) -> str:
    m = NOTES_HEADING_RE.search(md_text)
    if m:
        return m.group(2)
    return fallback


def load_entry(row, key):
    path = os.path.join(CHAP_DIR, row["fname"])
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        text = f.read()
    title = extract_title(text, row["chapter"])
    text = process_mermaid_blocks(text, key)
    text = process_image_figures(text)
    text = inject_notes_anchor(text, key)
    return {"num": row["num"], "anchor": key, "title": title, "text": text}


def build_volume_divider(roman, vol_title, entries):
    rows = "\n".join(f'<div>Chapter {e["num"]} &mdash; {e["title"]}</div>' for e in entries)
    return f'''
<div class="part-divider">
  <div class="partnum">VOLUME {roman}</div>
  <h1>{vol_title}</h1>
  <div class="partchapters">{rows}</div>
</div>
'''


def build_toc(grouped):
    parts_html = []
    for roman, vol_title, entries in grouped:
        items = "\n".join(
            f'<li><a href="#{e["anchor"]}"><span class="chnum">{e["num"]:02d}</span>'
            f'<span class="chtitle">{e["title"]}</span></a></li>'
            for e in entries
        )
        parts_html.append(f'<div class="toc-part">Volume {roman} &mdash; {vol_title}</div><ul class="toc-list">{items}</ul>')
    return "\n".join(parts_html)


def build_cover(count):
    return f'''
<div class="cover">
  <div class="kicker">The Elite Engineer's Series &middot; Companion Volume</div>
  <h1>Important Notes</h1>
  <div class="booktitle-sub">System Design Quick Reference</div>
  <div class="subtitle">A standalone, dense companion to the Main Textbook -- independently
  written entries for rapid revision and interview prep, not summaries of the chapters. Read one
  instead of the full chapter when you're short on time; read both when you have it.</div>
  <div class="meta-row">
    <div><strong>Entries so far</strong>{count}</div>
    <div><strong>Companion to</strong>System Design: The Elite Engineer's Textbook</div>
  </div>
</div>
'''


def main():
    with open(ROADMAP_PATH, encoding="utf-8") as f:
        roadmap_text = f.read()

    volume_map = parse_chapter_volumes(roadmap_text)
    notes_rows = parse_notes_status(roadmap_text)
    if not notes_rows:
        print("No `done` Important Notes entries found in ROADMAP.md; nothing to build.", file=sys.stderr)
        sys.exit(1)

    loaded = []
    for row in notes_rows:
        entry = load_entry(row, f"notesch{row['num']}")
        if entry is None:
            print(f"  -- WARNING: ROADMAP.md marks chapter {row['num']} notes done but "
                  f"{row['fname']} is missing from {CHAP_DIR}; skipping.", file=sys.stderr)
            continue
        loaded.append(entry)

    if not loaded:
        print("Notes are listed `done` in ROADMAP.md but no chapter files exist.", file=sys.stderr)
        sys.exit(1)

    print(f"Building {len(loaded)} Important Notes entr(y/ies) from {CHAP_DIR}")

    # Group by volume, in volume order, chapters in table order within each volume.
    by_volume = {}
    for entry in loaded:
        roman, vol_title = volume_map.get(entry["num"], ("?", "Unassigned"))
        by_volume.setdefault((roman, vol_title), []).append(entry)
    grouped = [
        (roman, vol_title, entries)
        for (roman, vol_title), entries in sorted(
            by_volume.items(), key=lambda kv: VOLUME_ORDER.get(kv[0][0], 99)
        )
    ]

    md = markdown.Markdown(
        extensions=["extra", "admonition", "toc", "codehilite", "sane_lists"],
        extension_configs={
            "codehilite": {"guess_lang": False, "linenums": False, "pygments_style": "friendly"},
            "toc": {"anchorlink": False},
        },
    )

    volume_sections_html = []
    for roman, vol_title, entries in grouped:
        volume_sections_html.append(build_volume_divider(roman, vol_title, entries))
        for entry in entries:
            print(f"Processing chapter {entry['num']} notes ...")
            md.reset()
            volume_sections_html.append(f'<div class="notes-entry">{md.convert(entry["text"])}</div>')

    toc_html = build_toc(grouped)
    cover_html = build_cover(len(loaded))

    with open(os.path.join(BASE, "style.css"), encoding="utf-8") as f:
        css = f.read()

    full_html = f'''<!doctype html>
<html><head><meta charset="utf-8"><title>Important Notes: System Design Quick Reference</title>
<style>{css}</style>
</head><body>
{cover_html}
<div class="toc-page"><h1>Contents</h1><div class="toc-sub">{len(loaded)} entr(y/ies), one per completed chapter</div>{toc_html}</div>
{''.join(volume_sections_html)}
</body></html>'''

    out_html_path = os.path.join(OUT_DIR, "important_notes.html")
    with open(out_html_path, "w", encoding="utf-8") as f:
        f.write(full_html)
    print(f"Wrote {out_html_path} ({len(full_html)} bytes)")

    out_pdf_path = os.path.join(OUT_DIR, "Important_Notes.pdf")
    HTML(out_html_path, base_url=OUT_DIR).write_pdf(out_pdf_path)
    print(f"Wrote {out_pdf_path}")


if __name__ == "__main__":
    main()
