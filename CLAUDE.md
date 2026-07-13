# System Design Textbook

This repository generates a comprehensive System Design textbook.

## Architecture

Claude Sonnet is the project orchestrator.

Specialized agents are responsible for:

- Research
- Technical reasoning
- Draft writing
- Proofreading
- Diagram generation
- Bibliography
- Checkpointing

## Rules

- Never invent citations.
- Prefer official documentation.
- Prefer RFCs.
- Prefer engineering blogs.
- Every completed task must be written to disk.
- Never overwrite work.
- Use separate folders:
  - research/
  - analysis/
  - drafts/
  - chapters/
- Every chapter must have corresponding research and analysis.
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
- The main book's Preface (`research/pipeline/00_front.md`) references this companion book —
  keep that reference accurate if the companion book's scope changes.


## Available models &  Their roles:
- Claude Sonnet: Primiary Orchestrator, Project Manager
- Haiku: Research and Final Draft composer
- deepseek-r1: Technical Analysis
- gemma4:latest: Educational Draft 

**REFER ARCHITECTURE.md for the details on the roles of each of the agent**