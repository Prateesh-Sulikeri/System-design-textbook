This file has been split into two separate pipeline stages, since the project runs the
"draft writing" responsibility across two different models (see `CLAUDE.md`):

- **`prompts/educational_draft.md`** — the `gemma4:latest` stage (via the `educator` agent),
  producing `research/drafts/<topic-slug>.md`.
- **`prompts/final_draft.md`** — the Haiku final-composer stage (via the `writer` agent),
  merging research + analysis + educational draft into `research/chapters/chNN_<slug>.md`.

Use those two files instead of this one.
