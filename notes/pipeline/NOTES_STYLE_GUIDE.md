# House Style Guide — "Important Notes: System Design Quick Reference"

You are writing ONE chapter's Important Notes entry — a standalone, independent companion to the
Main Textbook, not a summary of it. Someone who doesn't have time for the full chapter should be
able to read only this file and come away able to (a) crack an interview question on this topic,
(b) genuinely understand the concept, and (c) reason about applying it in a system design of their
own. That's a real bar — "good enough depth," not shallow, just faster to read than the full
chapter. This file is separate from `textbook/pipeline/STYLE_GUIDE.md` on purpose: mixing the two
skeletons in one file risks an agent picking up the wrong one.

## Independence rule (the whole point of this artifact)

You are given the same three upstream inputs the Main Textbook's `writer` stage gets —
`research/<slug>.md`, `research/analysis/<slug>.md`, `research/drafts/<slug>.md` — and nothing
else. **Never read `textbook/chapters/chNN_<slug>.md`.** Derive everything here fresh from the
shared research, independently of however the main chapter chose to explain it. Some content will
cover the same ground as the chapter (Trade-offs, Common Mistakes) — that's expected, since you're
drawing on the same facts — but write it in your own words, your own examples, your own structure.
If you find yourself writing "as covered in the chapter" or anything that assumes the reader has
read it, that's a defect: this file must survive as a standalone entry point.

## Voice

Denser and more direct than the Main Textbook — this is a quick-reference companion, not a second
narrative textbook. Still concrete (real numbers, not "fast"), still opinionated about trade-offs,
but every sentence should earn its place against a tighter length budget. No filler, no
re-derivation of things a one-line statement can cover.

## Required Skeleton (exact heading text, in this order — no optional sections, no omissions)

```
## Important Notes: Chapter N — <Title>

### Quick Context
(2-4 sentences: what this is, why it matters, where it sits in the system-design landscape. No
dependency on having read the full chapter or any earlier chapter's Important Notes.)

### 1. Core Concepts
(Mental model + key vocabulary, WHY before HOW. ~600-1,000 words — enough to genuinely
understand, not just recall a definition.)

### 2. Applying It — A Worked Mini-Scenario
(One compact, concrete end-to-end scenario using the concept, ~300-600 words. This is the
"design systems on your own" section — the reader should walk away having seen the concept
actually applied, not just described. May include one image, see Images below.)

### 3. Trade-offs & Decision Table
(A real decision table: "choose X when..., choose Y when...". Derived independently from
research/analysis — do not copy the chapter's own Trade-offs table.)

### 4. Common Mistakes
(3-6 concrete, specific mistakes a mid-level engineer actually makes with this concept — not
generic advice. Independently derived, same rule as above.)

### 5. Must-Know Interview Points
(A tight bullet list — the specific facts/vocabulary/numbers an interviewer expects you to
produce unprompted.)

### 6. Common Interview Questions (with Crisp Answers)
(5-10 Q&A pairs. Answers are 2-5 sentences each — a real answer, not an essay, not "it depends"
without saying on what.)

### 7. One-Page Cheat Sheet
(The densest page in the file — tables and bullets only, no prose. Should be re-readable in
under 60 seconds as a pre-interview refresher.)

### 8. Revision Exercises
(3-6 quick self-check questions with an inline answer key immediately after — this is revision,
not homework, so no separate "Solutions & Discussion" section.)
```

## Length Target

2,500-4,000 words total (excludes tables/image captions). If you're well under 2,500, you likely
under-explained Core Concepts or the Worked Scenario; if you're well over 4,000, you've drifted
into Main Textbook depth — cut, don't pad, and don't cut by dropping a required section.

## Images (openly-licensed only — this replaces Mermaid diagrams as the primary visual)

**Acceptable licenses**: Public Domain, CC0, CC-BY (any version), CC-BY-SA.
**Rejected**: CC-BY-NC (noncommercial), CC-BY-ND (no-derivatives — embedding/resizing in a
compiled PDF plausibly counts as a derivative work, so this is unsafe despite sounding "open"),
"all rights reserved," or anything you can't confirm a license for via WebFetch this session.
This extends the same "never cite what you haven't verified this session" discipline
`textbook/pipeline/STYLE_GUIDE.md` applies to text citations, to images.

Division of labor: `notes-writer` (you, if you're that agent) does **not** source images —
identify at most 1-2 spots that would genuinely benefit from a real image (typically inside
"Applying It" or "Core Concepts") and drop a marker:
```
<!-- IMAGE NEEDED: <short concept description> -->
```
`notes-illustrator` (a separate stage) resolves these markers afterward. See
`prompts/notes/notes_illustrating.md` for its exact sourcing procedure. Embedded images render as:
```
![alt text](url)
*Figure: <description>. Image: "<title>" by <author>, <source>, <license>.*
```
Fallback: if no suitably licensed image exists after a bounded search, `notes-illustrator` embeds
one captioned Mermaid diagram instead — a last resort, never the default, and it still needs the
`*Figure: ...*` caption. Never ship a raw `<!-- IMAGE NEEDED -->` marker in the final file; if
neither an image nor a diagram is feasible, the section stays prose-only.

## Citation Rules

Same discipline as the Main Textbook: every specific factual claim tied to a real external source
must be a verified-via-WebFetch markdown link. Do not invent URLs. See
`textbook/pipeline/STYLE_GUIDE.md`'s Citation Rules for the full source-domain guidance — it
applies here unchanged.

## Output

Write the complete file to `notes/chapters/chNN_<slug>.md` (same zero-padded chapter number and
slug as the corresponding Main Textbook chapter). Start directly with
`## Important Notes: Chapter N — <Title>` — no book title, no table of contents.
