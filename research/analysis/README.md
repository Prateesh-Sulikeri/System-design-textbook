# research/analysis/

Stage 2 output of the chapter pipeline. Each file here is the **technical analysis** pass for
one chapter's topic, produced by the `reasoner` agent running the `deepseek-r1` model over the
matching `research/<topic-slug>.md` file.

Naming: `<topic-slug>.md`, matching the research file it was derived from.

Do not write prose here — this stage checks the research for gaps, contradictions, and missing
depth, and calls out what the writer needs to dig into further. See `prompts/reasoning.md`.
