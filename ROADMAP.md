---
title: System Design Textbook — Master Roadmap
status: living document — updated by the checkpoint agent after every completed unit of work
source: System_Design_Roadmap_0_to_100.pdf (6-phase roadmap)
last_updated: 2026-07-17
---

# Roadmap

This is the single source of truth the **orchestrator** agent reads to decide what to work on
next. It maps the six phases of `System_Design_Roadmap_0_to_100.pdf` onto four textbook
volumes, breaks each phase into individual chapters, and tracks three **independent** pipelines
per chapter: the Main Textbook (`Status`, in the four volume tables below), Important Notes
(`Notes-Status`, in its own table further down), and Flashcards (`Flashcards-Status`, in its own
table further down still). A chapter can be `done` while its notes and/or flashcards are still
`pending` — Important Notes and Flashcards each run on their own schedule, not bundled into
chapter completion. See `ARCHITECTURE.md` for how the pipelines share their upstream research.
Prerequisites is tracked separately in `prerequisites/ROADMAP.md` — different topics, on-demand
trigger, not part of this file.

## How the orchestrator uses this file

**By default** (an unqualified "continue the textbook" / "run the orchestrator" instruction), the
orchestrator only ever advances the **Main Textbook** — it does not touch Important Notes or
Flashcards automatically, even for chapters that are already eligible. Both companions run on
their own explicit schedule, the same way Prerequisites modules only generate on explicit request
(see `prerequisites/ROADMAP.md`) — the user asks for notes or flashcards work by name ("generate
the Important Notes for chapter 1," "make flashcards for chapter 1") when they want it.

**Main Textbook (default path):**
1. Scan the four volume tables below **top to bottom, Volume I → II → III → IV**.
2. The **first row where `Status` is not `done`** is the next unit of work.
   - `pending` → start the pipeline from stage 1 (research).
   - `in-progress` → a previous run stopped partway; resume from the first missing artifact.
3. Process **exactly one chapter's Main Textbook pipeline** per invocation, then stop.

**Important Notes (only when explicitly requested):**
1. If the user named a specific chapter, use that row. Otherwise scan the Important Notes Status
   table top to bottom for the **first row where `Notes-Status` is not `done`**. Important Notes
   depends only on that chapter's shared `research/`, `research/analysis/`, and `research/drafts/`
   artifacts — the same upstream stage `writer` depends on — **not** on the chapter's own `Status`
   being `done`; `notes-writer` never reads `textbook/chapters/`, which is what keeps it a genuinely
   standalone artifact rather than a chapter summary. If the shared research/analysis/drafts don't
   exist yet for the named or first-eligible chapter, generate them first (researcher → reasoner +
   educator, in parallel) as part of this same invocation, then continue into notes-writer.
2. Process **exactly one chapter's Important Notes pipeline** per invocation, then stop.

**Flashcards (only when explicitly requested):**
1. If the user named a specific chapter, use that row. Otherwise scan the Flashcards Status table
   top to bottom for the **first row where `Flashcards-Status` is not `done` AND that chapter's
   own `Status` is `done`** — flashcards need the finished chapter to exist first (and optionally
   its Important Notes entry, if that's also done). If the named or first-eligible chapter's
   `Status` isn't `done` yet, its flashcards aren't eligible; say so rather than starting the Main
   Textbook pipeline instead.
2. Process **exactly one chapter's Flashcards pipeline** per invocation, then stop.

**Either way:**
- Only the **checkpoint** agent may change a `Status`, `Notes-Status`, or `Flashcards-Status`
  value — `Status` only after verifying the chapter's four artifacts exist, `Notes-Status` only
  after verifying the notes artifact exists, `Flashcards-Status` only after verifying the card
  deck exists and parses (see `.claude/agents/checkpoint.md`, `prompts/textbook/checkpoint.md`,
  `prompts/notes/checkpoint.md`, `prompts/flashcards/checkpoint.md`). Each gate only ever flips
  its own column.
- Never mark a chapter `done` without a corresponding file at `textbook/chapters/`, never mark
  `Notes-Status` `done` without a corresponding file at `notes/chapters/`, and never mark
  `Flashcards-Status` `done` without a corresponding file at `flashcards/cards/`. If this file
  says `done` but the file is missing, trust the file — fix the table, don't skip ahead.

## Status legend

| Status | Meaning |
|---|---|
| `pending` | Not started. No research file exists yet. |
| `in-progress` | Pipeline started; at least one stage artifact exists but the chapter isn't finished. |
| `done` | All four artifacts exist (`research/`, `research/analysis/`, `research/drafts/`, `textbook/chapters/`) and checkpoint has committed them. |

A chapter's `research/analysis/` or `research/drafts/` cell reading `SKIPPED (quick-pass)` instead
of a filename means that chapter's Main Textbook pipeline deliberately ran without the
reasoner/educator stages — see `ARCHITECTURE.md`'s "Quick-pass mode" section. It's still eligible
for `done` under the quick-pass fallback rules in `prompts/textbook/final_draft.md`.

## Fresh-start note (2026-07-17)

This project was reset to a clean slate as part of a restructure into three independent-but-
sharing pipelines (Main Textbook, Important Notes, Prerequisites) — see `ARCHITECTURE.md`. All
previously generated chapters, drafts, analyses, and PDFs were removed, including the two
chapters that existed under the old single-pipeline layout; nothing from them carries over.
**Every chapter below is `pending` on both `Status` and `Notes-Status`**, and standard 1-indexed
chapter numbering continues unchanged (no renumbering). This roadmap treats **file-on-disk as
ground truth** — if a table row ever says `done` but the corresponding file is missing, trust the
filesystem and fix the table.

---

## Volume I — Foundations & the Core Building Blocks of Scalable Systems

Maps to PDF Phase 01 (Foundations) and Phase 02 (Core Building Blocks). Target: 200–350 pages.

| # | Chapter | PDF Phase | Status | research/ | research/analysis/ | research/drafts/ | textbook/chapters/ |
|---|---|---|---|---|---|---|---|
| 1 | The Network Is Not Reliable | 01 | `done` | networking.md | networking.md | networking.md | ch01_networking.md |
| 2 | Inside the Machine — Processes, Threads, and Concurrency | 01 | `pending` | concurrency.md | concurrency.md | concurrency.md | ch02_concurrency.md |
| 3 | The Discipline of Estimation | 01 | `pending` | estimation.md | estimation.md | estimation.md | ch03_estimation.md |
| 4 | Load Balancing | 02 | `pending` | load-balancing.md | load-balancing.md | load-balancing.md | ch04_load_balancing.md |
| 5 | Caching | 02 | `pending` | caching.md | caching.md | caching.md | ch05_caching.md |
| 6 | APIs and Protocols | 02 | `pending` | apis-protocols.md | apis-protocols.md | apis-protocols.md | ch06_apis_protocols.md |
| 7 | Asynchronous Messaging and Queues | 02 | `pending` | messaging.md | messaging.md | messaging.md | ch07_messaging.md |
| 8 | Proxies, Gateways, and Service Mesh | 02 | `pending` | proxies-mesh.md | proxies-mesh.md | proxies-mesh.md | ch08_proxies_mesh.md |
| 9 | Observability — Metrics, Logs, and Traces | 02 | `pending` | observability.md | observability.md | observability.md | ch09_observability.md |

All nine Volume I chapters start from zero — no research, analysis, draft, or chapter file
exists for any of them. The orchestrator begins with Chapter 1 and runs the full pipeline.

---

## Volume II — The Data Layer

Maps to PDF Phase 03 (Data Layer Depth). Not started.

| # | Chapter | PDF Phase | Status | research/ | research/analysis/ | research/drafts/ | textbook/chapters/ |
|---|---|---|---|---|---|---|---|
| 10 | Relational Databases at Scale | 03 | `pending` | relational-at-scale.md | relational-at-scale.md | relational-at-scale.md | ch10_relational_at_scale.md |
| 11 | Sharding and Horizontal Scaling | 03 | `pending` | sharding-scaling.md | sharding-scaling.md | sharding-scaling.md | ch11_sharding_scaling.md |
| 12 | NoSQL and Polyglot Persistence | 03 | `pending` | nosql-polyglot.md | nosql-polyglot.md | nosql-polyglot.md | ch12_nosql_polyglot.md |
| 13 | Consistency Models — CAP, PACELC, and the Real Trade-off | 03 | `pending` | consistency-models.md | consistency-models.md | consistency-models.md | ch13_consistency_models.md |
| 14 | Transactions at Scale — ACID, Sagas, and Why 2PC Loses | 03 | `pending` | transactions-at-scale.md | transactions-at-scale.md | transactions-at-scale.md | ch14_transactions_at_scale.md |
| 15 | Search, Analytics, and Change Data Capture | 03 | `pending` | search-analytics-cdc.md | search-analytics-cdc.md | search-analytics-cdc.md | ch15_search_analytics_cdc.md |

Source coverage (PDF p.7–8): indexing/query planning/N+1/replication lag; vertical vs.
horizontal scaling, sharding strategies, resharding pain, hot partitions; document/wide-column/
KV/graph stores; CAP/PACELC/strong/eventual/causal consistency; ACID vs. BASE, isolation
levels, distributed transactions, sagas, 2PC; Elasticsearch, OLTP vs. OLAP, CDC pipelines.

---

## Volume III — Distributed Systems Thinking

Maps to PDF Phase 04 (Distributed Systems Thinking). Not started.

| # | Chapter | PDF Phase | Status | research/ | research/analysis/ | research/drafts/ | textbook/chapters/ |
|---|---|---|---|---|---|---|---|
| 16 | Partial Failure — Partitions and Cascading Failures | 04 | `pending` | partial-failure.md | partial-failure.md | partial-failure.md | ch16_partial_failure.md |
| 17 | Resilience Patterns — Circuit Breakers, Retries, Bulkheads | 04 | `pending` | resilience-patterns.md | resilience-patterns.md | resilience-patterns.md | ch17_resilience_patterns.md |
| 18 | Consensus and Coordination — Paxos, Raft, Quorums | 04 | `pending` | consensus-coordination.md | consensus-coordination.md | consensus-coordination.md | ch18_consensus_coordination.md |
| 19 | Time, Order, and Idempotency | 04 | `pending` | time-order-idempotency.md | time-order-idempotency.md | time-order-idempotency.md | ch19_time_order_idempotency.md |
| 20 | Scaling Patterns — Statelessness, Autoscaling, Multi-Region | 04 | `pending` | scaling-patterns.md | scaling-patterns.md | scaling-patterns.md | ch20_scaling_patterns.md |
| 21 | The Mathematics of Reliability — Nines, Error Budgets, Queueing | 04 | `pending` | reliability-math.md | reliability-math.md | reliability-math.md | ch21_reliability_math.md |

Source coverage (PDF p.9–10): partial failure/network partitions/cascading failures/retry
storms; circuit breakers, backoff+jitter, timeouts, bulkheads, graceful degradation; why
consensus is hard, Paxos/Raft, leader election, distributed locks, quorum reads/writes; clock
skew, logical/vector clocks, idempotency keys; stateless vs. stateful, autoscaling,
multi-region, active-active vs. active-passive; availability math, error budgets, Little's Law.

---

## Volume IV — Applied Design & Interviews

Maps to PDF Phase 05 (Applied Design) and Phase 06 (Interview & Career Readiness). Not started.

| # | Chapter | PDF Phase | Status | research/ | research/analysis/ | research/drafts/ | textbook/chapters/ |
|---|---|---|---|---|---|---|---|
| 22 | The System Design Process — A Repeatable Framework | 05 | `pending` | design-process.md | design-process.md | design-process.md | ch22_design_process.md |
| 23 | Case Studies, Tier 1 — URL Shortener, Rate Limiter, Pastebin | 05 | `pending` | tier1-case-studies.md | tier1-case-studies.md | tier1-case-studies.md | ch23_tier1_case_studies.md |
| 24 | Case Studies, Tier 2 — News Feed, Chat, Notifications, Crawler | 05 | `pending` | tier2-case-studies.md | tier2-case-studies.md | tier2-case-studies.md | ch24_tier2_case_studies.md |
| 25 | Case Studies, Tier 3 — Ride-Sharing Dispatch, Video Streaming, Job Scheduler, Ticket Booking | 05 | `pending` | tier3-case-studies.md | tier3-case-studies.md | tier3-case-studies.md | ch25_tier3_case_studies.md |
| 26 | Case Studies, Tier 4 — Distributed KV Store, Payments, Multi-Region Social, Ad Click Aggregation | 05 | `pending` | tier4-case-studies.md | tier4-case-studies.md | tier4-case-studies.md | ch26_tier4_case_studies.md |
| 27 | Communicating Design — The System Design Interview | 06 | `pending` | interview-communication.md | interview-communication.md | interview-communication.md | ch27_interview_communication.md |
| 28 | Design Docs, Reviews, and Operating at the Next Level | 06 | `pending` | design_docs_career.md | design_docs_career.md | design_docs_career.md | ch28_design_docs_career.md |

Source coverage (PDF p.11–14): the 7-step design process (clarify → estimate → API → HLD →
deep dive → bottlenecks → trade-offs); the four practice tiers exactly as listed in the PDF;
interview-specific skills (structuring 45 minutes, driving the conversation, handling
ambiguity/pushback); career application (design docs, reviews, proposing improvements).

---

## Important Notes Status

Tracks the Important Notes artifact fully independently of each chapter's own `Status` above —
`Notes-Status` can advance to `done` before, after, or without ever needing that chapter's own
`Status` to be `done`. The only real dependency is the shared `research/`/`research/analysis/`/
`research/drafts/` stage (researcher → reasoner + educator), which `notes-writer` reads directly;
it never reads `textbook/chapters/`. If that shared research doesn't exist yet for a chapter,
generate it first as part of the same Important Notes invocation.

| # | Chapter | Notes-Status | notes/chapters/ |
|---|---|---|---|
| 1 | The Network Is Not Reliable | `done` | ch01_networking.md |
| 2 | Inside the Machine — Processes, Threads, and Concurrency | `pending` | ch02_concurrency.md |
| 3 | The Discipline of Estimation | `pending` | ch03_estimation.md |
| 4 | Load Balancing | `pending` | ch04_load_balancing.md |
| 5 | Caching | `pending` | ch05_caching.md |
| 6 | APIs and Protocols | `pending` | ch06_apis_protocols.md |
| 7 | Asynchronous Messaging and Queues | `pending` | ch07_messaging.md |
| 8 | Proxies, Gateways, and Service Mesh | `pending` | ch08_proxies_mesh.md |
| 9 | Observability — Metrics, Logs, and Traces | `pending` | ch09_observability.md |
| 10 | Relational Databases at Scale | `pending` | ch10_relational_at_scale.md |
| 11 | Sharding and Horizontal Scaling | `pending` | ch11_sharding_scaling.md |
| 12 | NoSQL and Polyglot Persistence | `pending` | ch12_nosql_polyglot.md |
| 13 | Consistency Models — CAP, PACELC, and the Real Trade-off | `pending` | ch13_consistency_models.md |
| 14 | Transactions at Scale — ACID, Sagas, and Why 2PC Loses | `pending` | ch14_transactions_at_scale.md |
| 15 | Search, Analytics, and Change Data Capture | `pending` | ch15_search_analytics_cdc.md |
| 16 | Partial Failure — Partitions and Cascading Failures | `pending` | ch16_partial_failure.md |
| 17 | Resilience Patterns — Circuit Breakers, Retries, Bulkheads | `pending` | ch17_resilience_patterns.md |
| 18 | Consensus and Coordination — Paxos, Raft, Quorums | `pending` | ch18_consensus_coordination.md |
| 19 | Time, Order, and Idempotency | `pending` | ch19_time_order_idempotency.md |
| 20 | Scaling Patterns — Statelessness, Autoscaling, Multi-Region | `pending` | ch20_scaling_patterns.md |
| 21 | The Mathematics of Reliability — Nines, Error Budgets, Queueing | `pending` | ch21_reliability_math.md |
| 22 | The System Design Process — A Repeatable Framework | `pending` | ch22_design_process.md |
| 23 | Case Studies, Tier 1 — URL Shortener, Rate Limiter, Pastebin | `pending` | ch23_tier1_case_studies.md |
| 24 | Case Studies, Tier 2 — News Feed, Chat, Notifications, Crawler | `pending` | ch24_tier2_case_studies.md |
| 25 | Case Studies, Tier 3 — Ride-Sharing Dispatch, Video Streaming, Job Scheduler, Ticket Booking | `pending` | ch25_tier3_case_studies.md |
| 26 | Case Studies, Tier 4 — Distributed KV Store, Payments, Multi-Region Social, Ad Click Aggregation | `pending` | ch26_tier4_case_studies.md |
| 27 | Communicating Design — The System Design Interview | `pending` | ch27_interview_communication.md |
| 28 | Design Docs, Reviews, and Operating at the Next Level | `pending` | ch28_design_docs_career.md |

---

## Flashcards Status

Tracks the Flashcards artifact independently of each chapter's own `Status` and `Notes-Status`
above. Unlike Important Notes, Flashcards is deliberately **derivative**: `flashcard-writer` reads
the finished `textbook/chapters/` file (and the `notes/chapters/` entry too, if that chapter's
`Notes-Status` is also `done`) and restates its facts as atomic recall cards — a chapter's own
`Status` must be `done` before its `Flashcards-Status` can start, same dependency Important Notes
has.

| # | Chapter | Flashcards-Status | flashcards/cards/ |
|---|---|---|---|
| 1 | The Network Is Not Reliable | `done` | ch01_networking.json |
| 2 | Inside the Machine — Processes, Threads, and Concurrency | `pending` | ch02_concurrency.json |
| 3 | The Discipline of Estimation | `pending` | ch03_estimation.json |
| 4 | Load Balancing | `pending` | ch04_load_balancing.json |
| 5 | Caching | `pending` | ch05_caching.json |
| 6 | APIs and Protocols | `pending` | ch06_apis_protocols.json |
| 7 | Asynchronous Messaging and Queues | `pending` | ch07_messaging.json |
| 8 | Proxies, Gateways, and Service Mesh | `pending` | ch08_proxies_mesh.json |
| 9 | Observability — Metrics, Logs, and Traces | `pending` | ch09_observability.json |
| 10 | Relational Databases at Scale | `pending` | ch10_relational_at_scale.json |
| 11 | Sharding and Horizontal Scaling | `pending` | ch11_sharding_scaling.json |
| 12 | NoSQL and Polyglot Persistence | `pending` | ch12_nosql_polyglot.json |
| 13 | Consistency Models — CAP, PACELC, and the Real Trade-off | `pending` | ch13_consistency_models.json |
| 14 | Transactions at Scale — ACID, Sagas, and Why 2PC Loses | `pending` | ch14_transactions_at_scale.json |
| 15 | Search, Analytics, and Change Data Capture | `pending` | ch15_search_analytics_cdc.json |
| 16 | Partial Failure — Partitions and Cascading Failures | `pending` | ch16_partial_failure.json |
| 17 | Resilience Patterns — Circuit Breakers, Retries, Bulkheads | `pending` | ch17_resilience_patterns.json |
| 18 | Consensus and Coordination — Paxos, Raft, Quorums | `pending` | ch18_consensus_coordination.json |
| 19 | Time, Order, and Idempotency | `pending` | ch19_time_order_idempotency.json |
| 20 | Scaling Patterns — Statelessness, Autoscaling, Multi-Region | `pending` | ch20_scaling_patterns.json |
| 21 | The Mathematics of Reliability — Nines, Error Budgets, Queueing | `pending` | ch21_reliability_math.json |
| 22 | The System Design Process — A Repeatable Framework | `pending` | ch22_design_process.json |
| 23 | Case Studies, Tier 1 — URL Shortener, Rate Limiter, Pastebin | `pending` | ch23_tier1_case_studies.json |
| 24 | Case Studies, Tier 2 — News Feed, Chat, Notifications, Crawler | `pending` | ch24_tier2_case_studies.json |
| 25 | Case Studies, Tier 3 — Ride-Sharing Dispatch, Video Streaming, Job Scheduler, Ticket Booking | `pending` | ch25_tier3_case_studies.json |
| 26 | Case Studies, Tier 4 — Distributed KV Store, Payments, Multi-Region Social, Ad Click Aggregation | `pending` | ch26_tier4_case_studies.json |
| 27 | Communicating Design — The System Design Interview | `pending` | ch27_interview_communication.json |
| 28 | Design Docs, Reviews, and Operating at the Next Level | `pending` | ch28_design_docs_career.json |

---

## Chapter count summary

- Volume I: 9 chapters (1 done, 8 pending)
- Volume II: 6 chapters (0 done)
- Volume III: 6 chapters (0 done)
- Volume IV: 7 chapters (0 done)
- **Total: 28 chapters, 1 done, 27 pending**
- Important Notes: 0 of 28 done, 1 eligible now (Chapter 1 has reached `Status: done`)
- Flashcards: 0 of 28 done, 1 eligible now (Chapter 1 has reached `Status: done`)

## Next chapter for the orchestrator to pick up

**Main Textbook: Chapter 2 — Inside the Machine — Processes, Threads, and Concurrency** (first non-`done` row).
**Important Notes: Chapter 1 — The Network Is Not Reliable** (first row where `Status: done` and `Notes-Status` is not `done`).
**Flashcards: Chapter 1 — The Network Is Not Reliable** (first row where `Status: done` and `Flashcards-Status` is not `done`).
