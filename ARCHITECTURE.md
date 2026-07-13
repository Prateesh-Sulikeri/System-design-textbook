---
title: System Design Textbook — Pipeline Architecture
status: living document
last_updated: 2026-07-12
---

# Architecture

This is the detail `CLAUDE.md` points to. It documents how the 7 specialized agents, the 4
models, the prompt library, and the folder layout fit together into a single per-chapter
pipeline that runs autonomously, one chapter at a time. It formalizes the original hand-drawn
design sketch for this project, extended with the diagramming/bibliography/checkpointing stages
`CLAUDE.md` separately calls out as agent responsibilities.

## The pipeline, end to end

```
ROADMAP.md (orchestrator picks next chapter)
        |
        v
[1] researcher  (Haiku)          -> research/<slug>.md
        |
        +-------------------------+
        |                         |
        v                         v
  [2a] reasoner              [2b] educator
    (deepseek-r1)               (gemma4:latest)
        |                         |
        v                         v
research/analysis/<slug>.md  research/drafts/<slug>.md
        |                         |
        +-------------------------+
                    |
                    v
        [3] writer (Haiku)  -> research/chapters/chNN_<slug>.md
                    |
                    v
        [4] proofreader (Sonnet) -> edits chapter file in place
             (fact-checking, terminology, flow, cross-references, consistency)
                    |
                    v
        [5] diagramer (Haiku) -> edits chapter file in place
                    |
                    v
        [6] checkpoint (Haiku) -> ROADMAP.md status -> done,
                                   BIBLIOGRAPHY.md updated, git commit
```

`reasoner` and `educator` both read only the researcher's output and run **in parallel** — they
don't depend on each other. `writer` is the fan-in point: it's the first stage that reads all
three of research + analysis + draft together. Every stage after that runs sequentially, editing
the same chapter file in place. This is what "every chapter must have corresponding research and
analysis" and "every generated artifact should be committed before moving to the next stage"
(both in `CLAUDE.md`) mean concretely.

## Agent-to-model mapping

| Agent (`.claude/agents/`) | Model that does the actual work | How it's invoked |
|---|---|---|
| `orchestrator` | Claude Sonnet | Project manager. Reads `ROADMAP.md`, chooses the next chapter, defines its scope, dispatches everything else via the Task tool. |
| `researcher` | Claude Haiku | Native Claude Code subagent — has `WebSearch`/`WebFetch` directly. Sources: official docs, RFCs, engineering blogs, research papers. |
| `reasoner` | **deepseek-r1** (local, via Ollama) | Haiku *coordinates* — it has no reasoning role itself. It shells out with `bash scripts/model.sh deepseek-r1 "..."` and persists the raw output. Runs in parallel with `educator`. |
| `educator` | **gemma4:latest** (local, via Ollama) | Same coordinator pattern as `reasoner`, via `bash scripts/model.sh gemma4:latest "..."`. Runs in parallel with `reasoner`. |
| `writer` | Claude Haiku | Native subagent — the Chapter Composer. Reads research + analysis + draft and merges them into the final chapter. |
| `proofreader` | **Claude Sonnet** | Native subagent — the Technical Proofreader: fact-checking, terminology, flow, cross-references, consistency. Higher-stakes than the other stages, hence the stronger model. |
| `diagramer` | Claude Haiku | Native subagent — ensures Mermaid diagram coverage/validity, edits the chapter file in place. |
| `checkpoint` | Claude Haiku | Native subagent — the only one with `git commit` in its remit; also owns the running bibliography. |

Only Claude models can run as native Claude Code subagents (the `model:` frontmatter field
takes a Claude alias, not an arbitrary string). `deepseek-r1` and `gemma4:latest` are local
Ollama models with no tool access of their own — `scripts/model.sh` is the existing wrapper
(`ollama run "$MODEL" "$PROMPT"`) that the `reasoner` and `educator` agents shell out to. Those
two agents are deliberately thin: they build the prompt (from `prompts/reasoning.md` /
`prompts/educational_draft.md`), invoke the local model, and faithfully persist whatever comes
back — they must not edit or second-guess the local model's actual content.

## Why two separate "drafting" stages

`CLAUDE.md`'s model table lists `gemma4:latest` for "Educational Draft" and Haiku for "Final
Draft composer" as two distinct roles. In practice: `educator`/gemma4 produces a
pedagogy-first scaffold directly from the research (intuition before formal definition, doesn't
need to satisfy the full `STYLE_GUIDE.md` skeleton yet), running in parallel with
`reasoner`/deepseek-r1's technical-depth pass over that same research. `writer`/Haiku is the
fan-in: it takes both outputs plus the original research and composes the actual
STYLE_GUIDE-compliant chapter with verified citations. Splitting these avoids asking one model to
both "explain simply" and "cite precisely against a strict 20-section skeleton" in the same pass,
and running the two independent passes in parallel keeps the per-chapter pipeline latency down.

## Folder layout

```
research/
  <topic-slug>.md              stage 1 — researcher output (raw facts + sources)
  analysis/<topic-slug>.md     stage 2a — reasoner output (technical analysis)
  drafts/<topic-slug>.md       stage 2b — educator output (educational draft)
  chapters/chNN_<slug>.md      stage 3-5 — writer/proofreader/diagramer output (final chapter)
  pipeline/                    build tooling: STYLE_GUIDE.md, build_book.py, style.css
  BIBLIOGRAPHY.md              running, deduplicated source list (checkpoint appends)
  00_project_plan.md           project history / origin notes
  02_chapter_briefs.md         detailed per-chapter coverage briefs for Volume I
prompts/                       verbatim prompt/brief for each pipeline stage
.claude/agents/                one file per agent, in Claude Code subagent frontmatter format
scripts/model.sh               `ollama run $MODEL "$PROMPT"` wrapper used by reasoner/educator
ROADMAP.md                     master chapter table + status; what the orchestrator reads first
ARCHITECTURE.md                this file
```

Note: `research/pipeline/build_book.py` currently expects chapters at
`research/pipeline/chapters/`, but the two chapters that actually exist
(`ch01_networking.md`, `ch03_estimation.md`) live at `research/chapters/` — the path this
pipeline uses, matching where they were actually placed. That's a pre-existing mismatch in the
build script, not in the pipeline; fix `build_book.py`'s `CHAP_DIR` before running a PDF build.

## Running it

Each orchestrator invocation advances **exactly one chapter, then stops and waits** — see
`ROADMAP.md`'s "How the orchestrator uses this file" section and the `orchestrator` agent's own
instructions for the resume logic. Nothing auto-continues to the next chapter: no cron job, no
`/loop`, no background trigger is configured. Starting the next chapter always requires a new,
explicit instruction from the user. This one-chapter-then-stop constraint, plus the mandatory
`checkpoint` commit at the end of every chapter, is the direct fix for the incident recorded in
`research/00_project_plan.md`: seven chapters previously dispatched in parallel with no
persistence checkpoint, all lost when the session was interrupted.

If the user later wants continuous unattended progress, that requires them to deliberately set
up repeated re-invocation (e.g. the `/loop` skill or a scheduled cron agent) — do not set that up
unprompted.
