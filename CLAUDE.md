# System Design Textbook

This repository generates a comprehensive System Design textbook.

## Architecture

Claude Sonnet is the project orchestrator, driving four independent-but-sharing pipelines — Main
Textbook, Important Notes, Flashcards, and Prerequisites — see `ARCHITECTURE.md` for the full
picture.

Specialized agents are responsible for:

- Research (shared between the Main Textbook and Important Notes pipelines)
- Technical reasoning
- Draft writing
- Chapter composition (Main Textbook) and Important Notes composition (independent artifact, not
  a chapter summary)
- Flashcard composition (Flashcards — deliberately derivative of the finished chapter, unlike
  every other companion artifact)
- Proofreading
- Diagram generation (Main Textbook) and openly-licensed image sourcing (Important Notes)
- Bibliography
- Checkpointing

## Rules

- Never invent citations.
- Prefer official documentation.
- Prefer RFCs.
- Prefer engineering blogs.
- Every completed task must be written to disk.
- Never overwrite work.
- Folder layout: `research/` (shared — researcher/reasoner/educator output, feeds both Main
  Textbook and Important Notes) with `research/analysis/` and `research/drafts/` nested inside
  it; `textbook/`, `notes/`, `flashcards/`, and `prerequisites/` are siblings, each owning its own
  `chapters/`(or `cards/`)/`pipeline/`/`BIBLIOGRAPHY.md` (flashcards has no bibliography — it
  introduces no new citations). See `ARCHITECTURE.md`'s "Folder layout" section for the full tree.
- Every chapter must have corresponding research and analysis (research/analysis is optional only
  under an explicitly-requested quick-pass run — see `ARCHITECTURE.md`'s "Quick-pass mode").
- Every generated artifact should be committed before moving to the next stage.

## Companion Book: Prerequisites

A separate, lightweight **"Prerequisites to System Design"** companion book exists at
`prerequisites/` — its own `ROADMAP.md`, its own trimmed pipeline (`researcher` → `educator` →
`writer` → `checkpoint`, no `reasoner`/`diagramer`), its own build script
(`prerequisites/pipeline/build_prereq.py`). It exists to backfill background knowledge a
main-textbook chapter assumes the reader already has (e.g. Chapter 1's Prerequisites section
assumes TCP/IP fundamentals). It is generated **one module at a time, on demand** — not on a
fixed schedule like the main `ROADMAP.md`.

Every orchestration session must acknowledge it exists and:

- Read `prerequisites/ROADMAP.md` alongside the main `ROADMAP.md` before starting work, so it
  doesn't duplicate a module that already exists.
- After a chapter reaches `done`, read that chapter's `### Prerequisites` section and check
  each concept it names against `prerequisites/ROADMAP.md`'s Modules table. For any concept not
  already tracked there (as `pending` or `done`), add a new `pending` row — module name, slug,
  and "Feeds into" pointing at the chapter that named it. This only records the goal; it does
  **not** generate the module. Actual generation of a prerequisite module still happens only on
  explicit user request — never run the prereq pipeline unprompted just because a goal row
  exists.
- The main book's Preface (`textbook/pipeline/00_front.md`) references this companion book —
  keep that reference accurate if the companion book's scope changes.

## Companion Artifact: Flashcards

A fourth companion, **Flashcards**, is a per-chapter spaced-repetition deck plus a static
Study/Dashboard/Add-Card web app, generated on its own schedule from root `ROADMAP.md`'s own
"Flashcards Status" table — same independent-schedule pattern as Important Notes, not bundled
into chapter completion. It is the one companion that is explicitly **derivative**: `flashcard-writer`
reads the finished `textbook/chapters/` file directly (and `notes/chapters/`, if that chapter's
notes are also done), because its job is helping a reader memorize what the book already teaches,
not to re-derive the material independently — this is the opposite rule from Important Notes, and
deliberately so. A chapter's own `Status` must be `done` before its `Flashcards-Status` can start.
By default the orchestrator only advances the Main Textbook; Flashcards generation requires the
user to ask for it by name ("make flashcards for chapter 1"), the same way Important Notes and
Prerequisites do. The web app itself (`flashcards/pipeline/app/`) has no server or database —
review progress and any custom user-authored cards live in the browser's `localStorage`, with a
JSON export/import pair for backup.

## Companion Artifact: Important Notes

A second companion, **Important Notes**, is generated per chapter but is *not* on-demand like
Prerequisites — it's tracked in root `ROADMAP.md`'s own "Important Notes Status" table, on an
independent schedule from each chapter's own `Status`. It is explicitly **not** a summary of the
finished chapter: `notes-writer` reads only the shared `research/`/`research/analysis/`/
`research/drafts/` artifacts, never `textbook/chapters/`, so it stays a genuinely standalone
artifact. It uses openly-licensed images (Wikimedia Commons, official docs, CC-licensed blogs —
never an ungated image search) instead of Mermaid diagrams as its primary visual. By default the
orchestrator only advances the Main Textbook; Important Notes generation requires the user to ask
for it by name, the same way Prerequisites modules do.

## Quick-Pass Mode

An explicit, per-invocation request ("run chapter N in quick-pass mode") skips the `reasoner`/
`educator` local-model stages for that one chapter, trading depth for speed. Never enabled by
default or inferred from context — see `ARCHITECTURE.md`'s "Quick-pass mode" section for the
exact mechanics (SKIPPED-cell convention, inline provenance marker, conditional checkpoint gate).

## Available models & their roles:
- Claude Sonnet: Primary Orchestrator, Project Manager, Proofreader
- Haiku: Research, Final Draft composer, Important Notes composer, Flashcard composer, Diagramming, Illustration, Checkpointing
- deepseek-r1: Technical Analysis (skipped under quick-pass)
- gemma4:latest: Educational Draft (skipped under quick-pass)

**REFER ARCHITECTURE.md for the details on the roles of each of the agent**