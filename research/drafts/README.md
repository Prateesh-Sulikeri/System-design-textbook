# research/drafts/

Stage 3 output of the chapter pipeline. Each file here is the **educational first draft** for
one chapter's topic, produced by the `educator` agent running the `gemma4:latest` model over
the matching `research/<topic-slug>.md` and `research/analysis/<topic-slug>.md` files.

Naming: `<topic-slug>.md`, matching the research file it was derived from.

This draft prioritizes pedagogy (intuition before formal definition, WHY before HOW) over strict
STYLE_GUIDE.md compliance — that's the `writer` agent's job in the next stage, which merges this
draft with the research and analysis into the final chapter at `research/chapters/`. See
`prompts/educational_draft.md`.
