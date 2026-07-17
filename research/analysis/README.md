# research/analysis/

Stage 2 output of the shared research layer (see `ARCHITECTURE.md`). Each file here is the
**technical analysis** pass for one chapter's topic, produced by the `reasoner` agent running
the `deepseek-r1` model over the matching `research/<topic-slug>.md` file.

Naming: `<topic-slug>.md`, matching the research file it was derived from.

This output is **shared**: both `writer` (Main Textbook) and `notes-writer` (Important Notes)
read it independently. Skipped entirely under quick-pass mode — see `ARCHITECTURE.md`'s
"Quick-pass mode" section.

Do not write prose here — this stage checks the research for gaps, contradictions, and missing
depth, and calls out what the downstream writing stages need to dig into further. See
`prompts/shared/reasoning.md`.
