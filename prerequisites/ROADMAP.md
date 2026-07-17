---
title: Prerequisites to System Design — The Elite Engineer's Refresher
status: living document — generated on a need-to-generate basis, not a fixed schedule
last_updated: 2026-07-13
---

# Prerequisites Roadmap

This is a **separate, lightweight companion book** to the main System Design Textbook (see
`../ROADMAP.md` and `../ARCHITECTURE.md`). It exists to backfill background knowledge a reader
might be missing before a given main-textbook chapter — e.g. Chapter 1's "Prerequisites" section
assumes TCP/IP fundamentals, the concept of distributed systems, and basic API/client-server
familiarity.

## How this differs from the main pipeline

- **Generated on demand, one module at a time** — there is no fixed chapter list to work through
  top-to-bottom. A `pending` row is added here whenever a main-textbook chapter's Prerequisites
  section names a concept not already tracked in the table below — the main `orchestrator` seeds
  this automatically as its last step after checkpointing a chapter `done` (see `CLAUDE.md`'s
  "Companion Book: Prerequisites" section and the `orchestrator` agent's step 4). Seeding a row is
  not the same as generating it: a `pending` row is just a recorded goal. The module itself is
  only actually researched/drafted/written when the user explicitly asks for it by name.
- **Trimmed pipeline**: `researcher → educator → writer → checkpoint`. No `reasoner`
  (deepseek-r1 deep technical analysis is overkill for a refresher) and no `diagramer` by default
  (a diagram is added only if the writer stage flags one as genuinely necessary for the concept).
- **Refresher depth, not textbook depth**: short, intuition-first, assumes zero background,
  optimized for "get an absolute beginner to the point where Chapter 1's prerequisites line is
  true" — not exhaustive coverage.
- **Separate folders** so this never collides with or overwrites main-textbook work:
  `prerequisites/research/`, `prerequisites/drafts/`, `prerequisites/chapters/`.

## Status legend

| Status | Meaning |
|---|---|
| `pending` | Requested but not started. |
| `in-progress` | Pipeline started; at least one stage artifact exists. |
| `done` | All three artifacts exist (`research/`, `drafts/`, `chapters/`) and checkpoint committed them. |

## Modules

| Module | Slug | Feeds into | Status | research/ | drafts/ | chapters/ |
|---|---|---|---|---|---|---|
| Networking Fundamentals | networking-fundamentals | Ch.1 — The Network Is Not Reliable | `done` | networking-fundamentals.md | networking-fundamentals.md | networking-fundamentals.md |

Future modules get appended here as they're requested — e.g. concurrency basics ahead of
Chapter 2, or basic estimation math ahead of Chapter 3.

## Fresh-start note (2026-07-17)

Reset to a clean slate alongside the main textbook's 3-pipeline restructure (see
`../ARCHITECTURE.md`) — all previously generated module content was removed. This table's
`pending` rows are goals to backfill, not yet-generated content; generation still only happens on
explicit user request, per this file's existing on-demand model.
