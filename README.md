# System Design Textbook

One shared research base, four independent pipelines: a comprehensive Main Textbook PDF, a
standalone Important Notes quick-reference PDF, a per-chapter Flashcards study web app, and an
on-demand Prerequisites refresher PDF. Each pipeline runs autonomously, one unit of work at a
time, and stops — see `ARCHITECTURE.md` for the full technical picture.

## The four pipelines at a glance

| Pipeline | Produces | Trigger | Stages | Output |
|---|---|---|---|---|
| **Main Textbook** | `System_Design_Textbook_Volume_1.pdf` | one chapter per explicit invocation, `ROADMAP.md`-driven, top-to-bottom | researcher → (reasoner + educator, parallel) → writer → proofreader → diagramer → checkpoint | `textbook/pipeline/out/` |
| **Important Notes** | `Important_Notes.pdf` (all volumes, one file) | one chapter's notes per explicit invocation — only after that chapter is `done`; independent schedule, never automatic | (shared researcher/reasoner/educator) → notes-writer → proofreader → notes-illustrator → checkpoint | `notes/pipeline/out/` |
| **Flashcards** | static Study/Dashboard/Add-Card web app | one chapter's deck per explicit invocation — only after that chapter is `done`; independent schedule, never automatic | flashcard-writer (reads the finished chapter, +notes if done) → checkpoint | `flashcards/pipeline/app/` |
| **Prerequisites** | `Prerequisites_to_System_Design.pdf` | on-demand, one module per explicit request naming it — never on a fixed schedule | researcher → educator → writer → checkpoint | `prerequisites/pipeline/out/` |

**Why these pipelines share one research base**: Main Textbook and Important Notes are fed by the
exact same `research/` → `research/analysis/` → `research/drafts/` artifacts — they diverge only
at the final writing stage. Important Notes is deliberately **not** a summary of the finished
chapter: `notes-writer` never reads `textbook/chapters/`, so it stays a genuinely independent,
standalone read — someone with no time for the full chapter should be able to read only the notes
entry and still be able to crack an interview question, understand the concept, and reason about
applying it. Flashcards flips that rule on purpose: `flashcard-writer` reads the finished chapter
(and its Important Notes entry, if done) directly, since its entire job is helping someone
memorize what the book already teaches. Prerequisites covers different topics entirely (background
a chapter assumes, not the chapter's own subject) on a different, fully on-demand trigger, so it
shares only `scripts/model.sh` and project conventions, not content directories.

## Models

| Model | Role | Skipped under quick-pass? |
|---|---|---|
| Claude Sonnet | Orchestrator (PM), Proofreader | No |
| Claude Haiku | Researcher, Writer, Notes-Writer, Flashcard-Writer, Diagramer, Notes-Illustrator, Checkpoint | No |
| deepseek-r1 (Ollama, local) | Technical analysis (`reasoner`) | **Yes** |
| gemma4:latest (Ollama, local) | Educational draft (`educator`) | **Yes** |

Requires Ollama running locally with `deepseek-r1` and `gemma4:latest` pulled — unless you're
always running in quick-pass mode, in which case those two never get invoked.

## How to run each pipeline

**Main Textbook** (default): invoke the `orchestrator` agent with an unqualified instruction —
"continue the textbook," "do the next chapter." It reads `ROADMAP.md`, finds the first row whose
`Status` isn't `done`, and runs the full 6-stage pipeline for it. Processes exactly one chapter,
then stops; `checkpoint` commits and marks it `done`. Re-invoke to advance to the next chapter.

**Important Notes** (explicit): invoke the orchestrator naming notes specifically — "generate the
Important Notes for chapter 1," "do the next eligible chapter's notes." Only chapters whose
`Status` is already `done` are eligible (notes need the shared research to exist first); the
orchestrator will say so rather than silently running the Main Textbook pipeline instead if you
name one that isn't ready yet. Processes exactly one chapter's notes, then stops; `checkpoint`
marks its `Notes-Status` `done` independently of the chapter's own `Status`.

**Flashcards** (explicit): invoke the orchestrator naming flashcards specifically — "make
flashcards for chapter 1," "generate the next eligible chapter's flashcards." Only chapters whose
`Status` is already `done` are eligible (flashcards need the finished chapter to exist first).
Processes exactly one chapter's deck, then stops; `checkpoint` marks its `Flashcards-Status`
`done` independently of `Status`/`Notes-Status`. Open `flashcards/pipeline/app/index.html` in a
browser to study — no server required.

**Prerequisites** (on-demand): invoke the orchestrator naming a specific module —
"generate the networking-fundamentals prerequisites module." Modules are seeded as `pending` goal
rows in `prerequisites/ROADMAP.md` automatically whenever a Main Textbook chapter's Prerequisites
section names an untracked concept, but nothing is ever generated until you ask for it by name.

## Quick-Pass Mode

An explicit, per-invocation request — "run chapter 3 in quick-pass mode" — that skips the local
`reasoner`/`educator` Ollama stages for that one chapter, trading analysis depth for speed. Never
inferred from context, never a persistent setting. What happens:

- The affected `ROADMAP.md` cells (`research/analysis/`, `research/drafts/`) read
  `SKIPPED (quick-pass)` instead of a filename, so the intent is visible in the table itself.
- The output chapter/notes file carries an inline HTML comment right after its frontmatter:
  `<!-- Generated via quick-pass mode: no reasoner/educator pass. Recommend a full-mode
  regeneration pass before this is considered final-quality. -->` — visible even if you're just
  reading the raw markdown, not the table.
- `writer`/`notes-writer` fall back to composing from `research/<slug>.md` alone.
- It's still eligible for `done`/`Notes-Status: done` — quick-pass is a deliberate lower-confidence
  mode, not a broken state — but treat it as a first pass worth regenerating in full mode later.
- Upgrading later is just re-running `reasoner`/`educator` and re-dispatching the writing stage on
  that already-`done` unit of work, same as any other explicit revision.

## Where future chapters are planned

- **`ROADMAP.md`** (repo root) — the master table: all 28 Main Textbook chapters across 4
  volumes, each with its `Status`, plus the independent "Important Notes Status" table tracking
  notes completion per chapter.
- **`prerequisites/ROADMAP.md`** — the on-demand Prerequisites module backlog, seeded
  automatically as chapters complete, generated only on request.
- **`System_Design_Roadmap_0_to_100.pdf`** (repo root) — the original 6-phase source roadmap
  everything above maps back to; the authoritative reference for what the finished 4-volume series
  is meant to cover.

There is no separate chapter-briefs document today — if one gets added later, it belongs in this
list.

## Repository layout

```
research/                        SHARED — feeds both Main Textbook and Important Notes
  <topic-slug>.md                  researcher output
  analysis/<topic-slug>.md         reasoner output (skipped under quick-pass)
  drafts/<topic-slug>.md           educator output (skipped under quick-pass)

textbook/                        Main Textbook pipeline: BIBLIOGRAPHY.md, chapters/, pipeline/
notes/                            Important Notes pipeline: BIBLIOGRAPHY.md, IMAGE_ATTRIBUTIONS.md, chapters/, pipeline/
flashcards/                       Flashcards pipeline: cards/, pipeline/ (build_flashcards.py, app/)
prerequisites/                    Prerequisites pipeline (own ROADMAP.md, separate topics, on-demand)

prompts/
  shared/                          research.md, reasoning.md, educational_draft.md
  textbook/                        final_draft.md, proofreading.md, diagramming.md, checkpoint.md
  notes/                           notes_draft.md, notes_illustrating.md, notes_proofreading.md, checkpoint.md
  flashcards/                      cards_draft.md, checkpoint.md
  prerequisites/                   checkpoint.md

.claude/agents/                    one file per agent (Claude Code subagent format)
scripts/model.sh                   `ollama run $MODEL "$PROMPT"` wrapper, used by reasoner/educator
ROADMAP.md                         master chapter table + Notes-Status + Flashcards-Status tables
ARCHITECTURE.md                    full pipeline architecture
```

## Project rules

See `CLAUDE.md` for the project's standing rules (citation discipline, folder conventions, the
Important Notes and Prerequisites companion-artifact rules) and `ARCHITECTURE.md` for the full
technical architecture, agent-to-model mapping, and quick-pass mechanics.
