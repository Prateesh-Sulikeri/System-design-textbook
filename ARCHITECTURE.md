---
title: System Design Textbook — Pipeline Architecture
status: living document
last_updated: 2026-07-17
---

# Architecture

This is the detail `CLAUDE.md` points to. It documents how four independent-but-sharing
pipelines — Main Textbook, Important Notes, Flashcards, and Prerequisites — turn one shared
research base into four separate artifacts, one chapter (or module) at a time, autonomously.

## The four pipelines at a glance

| Pipeline | Produces | Trigger | Stages | Output |
|---|---|---|---|---|
| **Main Textbook** | `System_Design_Textbook_Volume_N.pdf` | one chapter per explicit orchestrator invocation, `ROADMAP.md`-driven | researcher → (reasoner + educator, parallel) → writer → proofreader → diagramer → checkpoint | `textbook/pipeline/out/` |
| **Important Notes** | `Important_Notes.pdf` (all volumes, one file) | one chapter's notes per explicit invocation, tracked on its **own** independent schedule | (shared researcher/reasoner/educator) → notes-writer → proofreader → notes-illustrator → checkpoint | `notes/pipeline/out/` |
| **Flashcards** | static study web app (Study/Dashboard/Add Card) | one chapter's deck per explicit invocation, tracked on its **own** independent schedule, only after that chapter's `Status` is `done` | flashcard-writer (reads the finished chapter, +notes if done) → checkpoint | `flashcards/pipeline/app/` |
| **Prerequisites** | `Prerequisites_to_System_Design.pdf` | on-demand, one module per explicit request — never on the fixed per-chapter schedule | researcher → educator → writer → checkpoint | `prerequisites/pipeline/out/` |

## What's shared vs. pipeline-specific

The Main Textbook and Important Notes pipelines are fed by the **exact same upstream facts** —
they diverge only at the final writing stage. `research/` (with `research/analysis/` and
`research/drafts/`) is the shared layer: researcher, reasoner, and educator all run once per
chapter topic, and both `writer` (textbook) and `notes-writer` (notes) read all three outputs
independently. `notes-writer` never reads the finished chapter — this is what keeps Important
Notes a genuinely standalone artifact rather than a derivative summary.

Prerequisites is a genuinely separate pipeline: different topics (background concepts a
main chapter assumes, not the chapter's own subject), a different trigger (on-demand backfill,
never scheduled), and its own `research/`/`drafts/`/`chapters/` under `prerequisites/` — it
shares only `scripts/model.sh` and the overall project conventions, not content directories.

Flashcards is the odd one out on purpose: every other companion in this project is built to be
**independent** of the finished Main Textbook chapter (that's the entire point of Important
Notes). Flashcards deliberately breaks that pattern — `flashcard-writer` reads
`textbook/chapters/chNN_<slug>.md` directly (plus `notes/chapters/chNN_<slug>.md` too, if that
chapter's `Notes-Status` is also `done`), because its job is helping someone memorize what the
book already teaches, in the book's own wording, not to re-derive the material independently. This
also means Flashcards has a hard dependency Important Notes doesn't have at all: a chapter's own
`Status` must be `done` before flashcards can start, whereas Important Notes only ever needs the
shared research stage — `ROADMAP.md`'s `Notes-Status` gate does **not** wait on that chapter's own
`Status`, by design. Important Notes specializes in speed, grasping, and interview-depth prep;
the Main Textbook is the holistic, from-first-principles treatment; the two are meant to progress
on genuinely separate clocks.

## Main Textbook pipeline, end to end

```
ROADMAP.md (orchestrator picks next chapter)
        |
        v
[1] researcher  (Haiku)          -> research/<slug>.md
        |
        +-------------------------+
        |                         |
        v                         v
  [2a] reasoner              [2b] educator          (SKIPPED under quick-pass mode)
    (deepseek-r1)               (gemma4:latest)
        |                         |
        v                         v
research/analysis/<slug>.md  research/drafts/<slug>.md
        |                         |
        +-------------+-----------+
                       |
         +-------------+-------------+
         v                           v
   [3] writer (Haiku)          [3'] notes-writer (Haiku)     <- Important Notes pipeline,
         |                           |                          see below; runs in parallel,
         v                           v                          never reads the chapter file
textbook/chapters/chNN_*.md   notes/chapters/chNN_*.md
         |                           |
         v                           v
   [4] proofreader (Sonnet)    [4'] proofreader (Sonnet)      <- same agent, branches on
         |                           |                           target path (see below)
         v                           v
   [5] diagramer (Haiku)       [5'] notes-illustrator (Haiku)
         |                           |
         +-------------+-------------+
                        v
              [6] checkpoint (Haiku) -> ROADMAP.md Status and/or Notes-Status -> done,
                                         BIBLIOGRAPHY.md updated, git commit
```

`reasoner` and `educator` both read only the researcher's output and run **in parallel** — they
don't depend on each other, and quick-pass mode (see below) skips both entirely. `writer` and
`notes-writer` are two independent fan-in points, both reading research + analysis + draft, never
each other's output. Every stage after that runs sequentially within its own branch, editing its
own file in place. This is what "every chapter must have corresponding research and analysis" and
"every generated artifact should be committed before moving to the next stage" (both in
`CLAUDE.md`) mean concretely — now true independently for each of the two branches.

## Flashcards pipeline, end to end

```
textbook/chapters/chNN_<slug>.md reaches Status: done
        |
        v  (explicit request only, e.g. "make flashcards for chapter 1")
[1] flashcard-writer (Haiku)  -> flashcards/cards/chNN_<slug>.json
        |     reads the finished chapter (required) + notes/chapters/chNN_<slug>.md
        |     (optional, only if that chapter's Notes-Status is also done)
        v
[2] checkpoint (Haiku, flashcards branch) -> verifies the JSON, runs build_flashcards.py as a
                                              sanity check, sets Flashcards-Status -> done, commits
```

Two stages, not six — there's no proofreader/diagramer/bibliography step here, because cards
introduce no new facts or citations of their own; they restate what the chapter (and, optionally,
its Important Notes entry) already verified. The static study app itself
(`flashcards/pipeline/app/`) has no pipeline stage — it's a plain HTML/CSS/JS page that loads
whatever chapters' `flashcards/cards/*.json` files exist via `build_flashcards.py`, with no
server and no database; per-card review progress and any user-authored custom cards live in the
browser's `localStorage`, with a JSON export/import pair for backup.

## Agent-to-model mapping

| Agent (`.claude/agents/`) | Model that does the actual work | How it's invoked |
|---|---|---|
| `orchestrator` | Claude Sonnet | Project manager. Reads `ROADMAP.md`, chooses the next unit of work (a chapter, a chapter's notes, or — separately — a prerequisites module), dispatches everything else via the Task tool. |
| `researcher` | Claude Haiku | Native Claude Code subagent — has `WebSearch`/`WebFetch` directly. Sources: official docs, RFCs, engineering blogs, research papers. Shared between the Main Textbook and Important Notes pipelines. |
| `reasoner` | **deepseek-r1** (local, via Ollama) | Haiku *coordinates* — it has no reasoning role itself. It shells out with `bash scripts/model.sh deepseek-r1 "..."` and persists the raw output. Runs in parallel with `educator`. Skipped under quick-pass mode. |
| `educator` | **gemma4:latest** (local, via Ollama) | Same coordinator pattern as `reasoner`, via `bash scripts/model.sh gemma4:latest "..."`. Runs in parallel with `reasoner`. Skipped under quick-pass mode. |
| `writer` | Claude Haiku | Native subagent — the Chapter Composer. Reads research + analysis + draft and merges them into the final Main Textbook chapter. |
| `notes-writer` | Claude Haiku | Native subagent — composes Important Notes from the same research + analysis + draft, but never reads the finished chapter; produces an independently-structured, standalone artifact. |
| `proofreader` | **Claude Sonnet** | Native subagent — the Technical Proofreader: fact-checking, terminology, flow, cross-references, consistency. Shared between both branches; branches on target path (`textbook/chapters/` vs. `notes/chapters/`) to the right checklist. Higher-stakes than the other stages, hence the stronger model. |
| `diagramer` | Claude Haiku | Native subagent — ensures Mermaid diagram coverage/validity for the Main Textbook chapter, edits the file in place. |
| `notes-illustrator` | Claude Haiku | Native subagent — sources and embeds openly-licensed images (Wikimedia Commons, official docs, CC-licensed blogs) for Important Notes; falls back to a single captioned Mermaid diagram only when no suitably licensed image exists. |
| `flashcard-writer` | Claude Haiku | Native subagent — reads the finished chapter (plus its Important Notes entry, if done) and produces an atomic spaced-repetition card deck. Deliberately derivative, unlike every other composer stage — see "What's shared vs. pipeline-specific" above. |
| `checkpoint` | Claude Haiku | Native subagent — the only one with `git commit` in its remit; also owns the running bibliographies and (for notes) the image-attribution ledger. |

Only Claude models can run as native Claude Code subagents (the `model:` frontmatter field
takes a Claude alias, not an arbitrary string). `deepseek-r1` and `gemma4:latest` are local
Ollama models with no tool access of their own — `scripts/model.sh` is the existing wrapper
(`ollama run "$MODEL" "$PROMPT"`) that the `reasoner` and `educator` agents shell out to. Those
two agents are deliberately thin: they build the prompt (from `prompts/shared/reasoning.md` /
`prompts/shared/educational_draft.md`), invoke the local model, and faithfully persist whatever
comes back — they must not edit or second-guess the local model's actual content.

## Why two separate "drafting" stages

`CLAUDE.md`'s model table lists `gemma4:latest` for "Educational Draft" and Haiku for "Final
Draft composer" as two distinct roles. In practice: `educator`/gemma4 produces a
pedagogy-first scaffold directly from the research (intuition before formal definition, doesn't
need to satisfy the full chapter skeleton yet), running in parallel with `reasoner`/deepseek-r1's
technical-depth pass over that same research. `writer`/Haiku (and, independently, `notes-writer`)
is the fan-in: it takes both outputs plus the original research and composes the actual
STYLE_GUIDE-compliant artifact with verified citations. Splitting these avoids asking one model to
both "explain simply" and "cite precisely against a structured skeleton" in the same pass, and
running the two independent passes in parallel keeps per-chapter pipeline latency down.

## Chapter structure: spine + topic-driven optional sections

`textbook/pipeline/STYLE_GUIDE.md` defines a required 7-section spine (Learning Objectives,
Prerequisites, Core Theory, Trade-offs, Common Mistakes, Interview Expectations, Summary) that
every chapter must include, plus topic-driven optional sections gated by mechanical per-section
triggers (e.g. "Historical Background only if a verifiable origin story exists"). This replaced
an earlier fixed 20-section skeleton that forced every chapter through every section regardless
of whether the topic actually earned it — see `textbook/pipeline/STYLE_GUIDE.md` for the full
tier rules. `notes/pipeline/NOTES_STYLE_GUIDE.md` defines Important Notes' own, separate 9-section
skeleton — deliberately not merged into the same file, since the two artifacts have genuinely
different shapes and mixing them risks an agent picking up the wrong one.

## Quick-pass mode

An explicit, per-invocation instruction to the orchestrator (e.g. "run chapter 3 in quick-pass
mode") — never a persistent config flag, consistent with the project's always-explicit-invocation
philosophy (see "Running it" below). Skips `reasoner` and `educator` entirely for that run; the
orchestrator records `SKIPPED (quick-pass)` in the affected `ROADMAP.md` cells at dispatch time so
the intent survives an interrupted run. `writer`/`notes-writer` proceed from `research/<slug>.md`
alone, doing the gap-check and pedagogical framing inline, and embed a visible provenance comment
in the output file recommending a full-mode regeneration pass later. `checkpoint`'s artifact gate
reads those same `SKIPPED` cells to know which artifacts aren't required for that chapter. See
`prompts/textbook/final_draft.md`'s "Quick-Pass Fallback" section for the exact mechanics.

## Folder layout

```
research/                        SHARED — feeds both Main Textbook and Important Notes
  <topic-slug>.md                  stage 1 — researcher output (facts + sources + prerequisite
                                    concepts + modern-relevance notes)
  analysis/<topic-slug>.md         stage 2a — reasoner output (technical analysis)
  drafts/<topic-slug>.md           stage 2b — educator output (educational draft)

textbook/                        Main Textbook pipeline
  BIBLIOGRAPHY.md                  running, deduplicated source list (checkpoint appends)
  chapters/chNN_<slug>.md          stage 3-5 output (writer/proofreader/diagramer)
  pipeline/                        STYLE_GUIDE.md, build_book.py, style.css, out/

notes/                            Important Notes pipeline
  BIBLIOGRAPHY.md                  own running source list
  IMAGE_ATTRIBUTIONS.md            every embedded image + verified license
  chapters/chNN_<slug>.md          stage 3'-5' output (notes-writer/proofreader/notes-illustrator)
  pipeline/                        NOTES_STYLE_GUIDE.md, build_notes.py, style.css, out/

flashcards/                       Flashcards pipeline — derivative of the finished chapter
  cards/chNN_<slug>.json           stage 1 output (flashcard-writer) — array of {id,front,back,tags}
  pipeline/                        FLASHCARDS_STYLE_GUIDE.md, build_flashcards.py,
                                    app/ (index.html, app.js, style.css, cards_data.js — generated,
                                    gitignored)

prerequisites/                    Prerequisites pipeline — separate topics, on-demand trigger
  ROADMAP.md / BIBLIOGRAPHY.md / research/ / drafts/ / chapters/ / pipeline/

prompts/
  shared/                          research.md, reasoning.md, educational_draft.md
  textbook/                        final_draft.md, proofreading.md, diagramming.md, checkpoint.md
  notes/                           notes_draft.md, notes_illustrating.md, notes_proofreading.md,
                                    checkpoint.md
  flashcards/                      cards_draft.md, checkpoint.md
  prerequisites/                   checkpoint.md

.claude/agents/                    one file per agent, in Claude Code subagent frontmatter format
scripts/model.sh                   `ollama run $MODEL "$PROMPT"` wrapper used by reasoner/educator
ROADMAP.md                         master chapter table + Status, plus the independent Important
                                    Notes Status table — what the orchestrator reads first
ARCHITECTURE.md                    this file
```

## Running it

Each orchestrator invocation advances **exactly one unit of work, then stops and waits** — either
one chapter's Main Textbook pipeline, one chapter's Important Notes pipeline (independently, per
its own `Notes-Status`), one chapter's Flashcards pipeline (independently, per its own
`Flashcards-Status`), or one prerequisites module. See `ROADMAP.md`'s "How the orchestrator
uses this file" section and the `orchestrator` agent's own instructions for the resume logic.
Nothing auto-continues to the next unit of work: no cron job, no `/loop`, no background trigger is
configured by default. Starting the next unit always requires a new, explicit instruction from the
user. This one-unit-then-stop constraint, plus the mandatory `checkpoint` commit at the end of
every unit, is the direct fix for an early incident in this project's history: seven chapters were
once dispatched in parallel with no persistence checkpoint, and all were lost when the session was
interrupted.

If the user later wants continuous unattended progress, that requires them to deliberately set
up repeated re-invocation (e.g. the `/loop` skill or a scheduled cron agent) — do not set that up
unprompted.
