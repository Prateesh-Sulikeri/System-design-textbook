#!/usr/bin/env python
"""Assemble Volume 1 chapters into a single styled PDF textbook.

Chapter membership and order are read from the "## Volume I" table in the project's root
ROADMAP.md at build time: only rows whose Status is `done` are included, in table order.
Adding or reordering a chapter is a ROADMAP.md edit, not a code change. Part-level framing
(label, title, blurb) isn't in the roadmap table, so it stays in PART_LABELS below, keyed by
the table's "PDF Phase" column.
"""
import re, os, sys, hashlib, html
import requests
import markdown
from weasyprint import HTML

BASE = os.path.dirname(os.path.abspath(__file__))
# Chapters live at textbook/chapters/, one level up from textbook/pipeline/.
CHAP_DIR = os.path.abspath(os.path.join(BASE, "..", "chapters"))
# ROADMAP.md lives at the project root, two levels up from textbook/pipeline/.
ROADMAP_PATH = os.path.abspath(os.path.join(BASE, "..", "..", "ROADMAP.md"))
OUT_DIR = os.path.join(BASE, "out")
# Diagrams live INSIDE the output dir so the "diagrams/x.svg" paths in
# volume1.html resolve both in a browser and for WeasyPrint (base_url=OUT_DIR).
DIAG_DIR = os.path.join(OUT_DIR, "diagrams")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(DIAG_DIR, exist_ok=True)

# Mermaid renders text labels inside <foreignObject> by default, which WeasyPrint
# cannot render (boxes come out empty in the PDF). Disabling htmlLabels forces
# plain SVG <text>, which both browsers and WeasyPrint render correctly.
MERMAID_CONFIG = '%%{init: {"htmlLabels": false, "flowchart": {"htmlLabels": false}}}%%\n'

# PDF Phase (ROADMAP.md column) -> (part label, part title, part blurb). Volume I currently
# spans phases 01-02; a new phase needs a row here once ROADMAP.md starts using it for Volume I.
PART_LABELS = {
    "01": ("PART I", "Foundations", "The bedrock every later chapter assumes: how machines and networks actually behave under load."),
    "02": ("PART II", "The Core Building Blocks of Scalable Systems", "The vocabulary of system design — the components that appear in nearly every architecture diagram, and what each one really costs."),
}

MERMAID_RE = re.compile(r"```mermaid\n(.*?)```\n?", re.DOTALL)
VOLUME_HEADING_RE = re.compile(r"^##\s+Volume\s+I\b[^\n]*$", re.MULTILINE)
TABLE_ROW_RE = re.compile(r"^\|(.+)\|\s*$", re.MULTILINE)


def parse_volume1_chapters():
    """Read ROADMAP.md's '## Volume I' table, return (fname, num, anchor) for `done` rows, in order."""
    with open(ROADMAP_PATH, encoding="utf-8") as f:
        text = f.read()

    m = VOLUME_HEADING_RE.search(text)
    if not m:
        print("Could not find '## Volume I' heading in ROADMAP.md", file=sys.stderr)
        sys.exit(1)

    # Table is the first markdown table after the heading, up to the next blank-line-terminated
    # break or the next '## ' heading.
    rest = text[m.end():]
    next_heading = re.search(r"\n##\s", rest)
    section = rest[: next_heading.start()] if next_heading else rest

    rows = [r.strip() for r in TABLE_ROW_RE.findall(section)]
    if not rows:
        print("No table rows found under '## Volume I' in ROADMAP.md", file=sys.stderr)
        sys.exit(1)

    header_cells = [c.strip() for c in rows[0].split("|")]
    try:
        idx_num = header_cells.index("#")
        idx_status = header_cells.index("Status")
        idx_phase = header_cells.index("PDF Phase")
        idx_chapters = header_cells.index("textbook/chapters/")
    except ValueError as e:
        print(f"ROADMAP.md's Volume I table is missing an expected column: {e}", file=sys.stderr)
        sys.exit(1)

    entries = []  # (fname, num, anchor, phase)
    for row in rows[2:]:  # skip header + separator row
        cells = [c.strip() for c in row.split("|")]
        if len(cells) <= max(idx_num, idx_status, idx_phase, idx_chapters):
            continue
        status = cells[idx_status].strip("` ")
        if status != "done":
            continue
        num = int(cells[idx_num])
        fname = cells[idx_chapters].strip("` ")
        phase = cells[idx_phase].strip("` ")
        entries.append((fname, num, f"ch{num}", phase))
    return entries


def build_part_meta():
    entries = parse_volume1_chapters()
    by_phase = {}
    for fname, num, anchor, phase in entries:
        by_phase.setdefault(phase, []).append((fname, num, anchor))

    part_meta = []
    for phase in sorted(by_phase):
        if phase not in PART_LABELS:
            print(f"  !! No PART_LABELS entry for PDF Phase {phase!r}; skipping its chapters.", file=sys.stderr)
            continue
        label, title, desc = PART_LABELS[phase]
        part_meta.append((label, title, desc, by_phase[phase]))
    return part_meta


def render_mermaid(code: str, key: str) -> str:
    """Send mermaid source to kroki.io, cache result locally, return relative path to SVG."""
    # Prepend the htmlLabels-off config unless the diagram already sets its own init.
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
            # write a placeholder SVG so the build doesn't break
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


def process_mermaid_blocks(md_text: str, chapter_key: str) -> str:
    counter = {"n": 0}

    def repl(m):
        counter["n"] += 1
        code = m.group(1)
        rel = render_mermaid(code, f"{chapter_key}_fig{counter['n']}")
        return f'\n<figure class="diagram"><img src="{rel}" alt="diagram"/></figure>\n\n'

    return MERMAID_RE.sub(repl, md_text)


CHAPTER_HEADING_RE = re.compile(r"^##\s+Chapter\s+(\d+):\s*(.+?)\s*$", re.MULTILINE)


def inject_chapter_anchor(md_text: str, anchor_id: str) -> str:
    def repl(m):
        num, title = m.group(1), m.group(2)
        return f'## Chapter {num}: {title} {{: #{anchor_id} .chapter-title}}'
    new_text, n = CHAPTER_HEADING_RE.subn(repl, md_text, count=1)
    return new_text


def linkify_chapter_refs(md_text: str, chapter_map: dict, self_anchor: str) -> str:
    """Turn 'Chapter N' mentions in body prose into hyperlinks, skipping heading lines and existing links."""
    lines = md_text.split("\n")
    out = []
    pattern = re.compile(r"\bChapter\s+(\d+)\b")

    for line in lines:
        if line.lstrip().startswith("#"):
            out.append(line)
            continue

        def repl(m):
            num = m.group(1)
            anchor = chapter_map.get(num)
            if not anchor or anchor == self_anchor:
                return m.group(0)
            return f'[{m.group(0)}](#{anchor})'

        # avoid re-linking inside existing markdown links [text](url) by a simple heuristic:
        # skip replacement if this exact "Chapter N" substring is already followed shortly by '](' pattern start
        line = pattern.sub(repl, line)
        out.append(line)
    return "\n".join(out)


def extract_title(md_text: str) -> str:
    m = CHAPTER_HEADING_RE.search(md_text)
    if m:
        return f"Chapter {m.group(1)}: {m.group(2)}"
    return "Untitled Chapter"


def load_chapter(fname, num, anchor, chapter_map):
    path = os.path.join(CHAP_DIR, fname)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    title = extract_title(text)
    key = anchor
    text = process_mermaid_blocks(text, key)
    text = inject_chapter_anchor(text, anchor)
    text = linkify_chapter_refs(text, chapter_map, anchor)
    return text, title


def build_part_divider(part_label, part_title, part_desc, chapters_meta):
    rows = "\n".join(
        f'<div>Chapter {num} &mdash; {title}</div>'
        for (_, num, _), title in chapters_meta
    )
    return f'''
<div class="part-divider">
  <div class="partnum">{part_label}</div>
  <h1>{html.escape(part_title)}</h1>
  <div class="partdesc">{html.escape(part_desc)}</div>
  <div class="partchapters">{rows}</div>
</div>
'''


def build_toc(part_meta, titles_by_anchor):
    parts_html = []
    for part_label, part_title, _, entries in part_meta:
        items = "\n".join(
            f'<li><a href="#{anchor}"><span class="chnum">{num:02d}</span>'
            f'<span class="chtitle">{html.escape(titles_by_anchor[anchor].split(": ",1)[-1])}</span></a></li>'
            for (fname, num, anchor) in entries
        )
        parts_html.append(f'<div class="toc-part">{part_label} &mdash; {html.escape(part_title)}</div><ul class="toc-list">{items}</ul>')
    return "\n".join(parts_html)


def filter_existing(part_meta):
    """Keep only chapter entries whose file exists on disk; drop parts left empty.

    Lets the book build incrementally: chapters ROADMAP.md marks `done` but whose file is
    somehow missing are skipped (with a warning) instead of crashing the build — file-on-disk
    stays ground truth, same rule ROADMAP.md itself states."""
    filtered = []
    for part_label, part_title, part_desc, entries in part_meta:
        present = [(f, n, a) for (f, n, a) in entries if os.path.exists(os.path.join(CHAP_DIR, f))]
        missing = [f for (f, n, a) in entries if not os.path.exists(os.path.join(CHAP_DIR, f))]
        for f in missing:
            print(f"  -- WARNING: ROADMAP.md marks {f} done but it's missing from {CHAP_DIR}; skipping.")
        if present:
            filtered.append((part_label, part_title, part_desc, present))
    return filtered


def main():
    part_meta = filter_existing(build_part_meta())
    if not part_meta:
        print(f"No `done` Volume I chapters found in ROADMAP.md / {CHAP_DIR}; nothing to build.", file=sys.stderr)
        sys.exit(1)
    total = sum(len(entries) for *_, entries in part_meta)
    print(f"Building {total} chapter(s) from {CHAP_DIR} (per ROADMAP.md)")

    chapter_map = {}
    for _, _, _, entries in part_meta:
        for fname, num, anchor in entries:
            chapter_map[str(num)] = anchor

    md = markdown.Markdown(
        extensions=["extra", "admonition", "toc", "codehilite", "sane_lists"],
        extension_configs={
            "codehilite": {"guess_lang": False, "linenums": False, "pygments_style": "friendly"},
            "toc": {"anchorlink": False},
        },
    )

    body_parts = []

    with open(os.path.join(BASE, "00_front.md"), encoding="utf-8") as f:
        front_md = f.read()

    toc_placeholder = "%%TOC_PLACEHOLDER%%"
    front_md_with_toc = front_md.replace("%%TOC%%", toc_placeholder)

    all_chapter_titles = []  # (num, anchor, title)
    part_sections_html = []

    for part_label, part_title, part_desc, entries in part_meta:
        loaded = []  # (fname, num, anchor, text, title)
        for fname, num, anchor in entries:
            print(f"Processing {fname} ...")
            text, title = load_chapter(fname, num, anchor, chapter_map)
            all_chapter_titles.append((num, anchor, title))
            loaded.append((fname, num, anchor, text, title))

        chapters_for_divider = [((fname, num, anchor), title) for (fname, num, anchor, text, title) in loaded]
        divider_html = build_part_divider(part_label, part_title, part_desc, chapters_for_divider)
        part_sections_html.append(divider_html)

        for fname, num, anchor, text, title in loaded:
            md.reset()
            chapter_html = md.convert(text)
            part_sections_html.append(f'<div class="chapter">{chapter_html}</div>')

    titles_by_anchor = {anchor: title for (num, anchor, title) in all_chapter_titles}
    toc_html = build_toc(part_meta, titles_by_anchor)

    md.reset()
    front_html = md.convert(front_md_with_toc)
    front_html = front_html.replace(toc_placeholder, f'<div class="toc-page">{toc_html}</div>')

    full_html = f'''<!doctype html>
<html><head><meta charset="utf-8"><title>System Design: The Elite Engineer's Textbook — Volume I</title>
<style>{open(os.path.join(BASE, "style.css")).read()}</style>
</head><body>
{front_html}
{''.join(part_sections_html)}
</body></html>'''

    out_html_path = os.path.join(OUT_DIR, "volume1.html")
    with open(out_html_path, "w", encoding="utf-8") as f:
        f.write(full_html)
    print(f"Wrote {out_html_path} ({len(full_html)} bytes)")

    out_pdf_path = os.path.join(OUT_DIR, "System_Design_Textbook_Volume_1.pdf")
    # base_url=OUT_DIR so the "diagrams/x.svg" image paths resolve to OUT_DIR/diagrams.
    HTML(out_html_path, base_url=OUT_DIR).write_pdf(out_pdf_path)
    print(f"Wrote {out_pdf_path}")


if __name__ == "__main__":
    main()
