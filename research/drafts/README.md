# research/drafts/

Stage 2 output of the shared research layer (see `ARCHITECTURE.md`). Each file here is the
**educational first draft** for one chapter's topic, produced by the `educator` agent running
the `gemma4:latest` model over the matching `research/<topic-slug>.md` file.

Naming: `<topic-slug>.md`, matching the research file it was derived from.

This output is **shared**: both `writer` (Main Textbook, output at `textbook/chapters/`) and
`notes-writer` (Important Notes, output at `notes/chapters/`) read it independently. Skipped
entirely under quick-pass mode — see `ARCHITECTURE.md`'s "Quick-pass mode" section.

This draft prioritizes pedagogy (intuition before formal definition, WHY before HOW) over strict
skeleton compliance — that's the downstream writing stages' job. See
`prompts/shared/educational_draft.md`.
