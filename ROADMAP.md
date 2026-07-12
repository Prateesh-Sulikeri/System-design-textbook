---
title: System Design Textbook — Master Roadmap
status: living document — updated by the checkpoint agent after every completed chapter
source: System_Design_Roadmap_0_to_100.pdf (6-phase roadmap)
last_updated: 2026-07-12
---

# Roadmap

This is the single source of truth the **orchestrator** agent reads to decide what to work on
next. It maps the six phases of `System_Design_Roadmap_0_to_100.pdf` onto four textbook
volumes, breaks each phase into individual chapters, and tracks each chapter's pipeline status.

## How the orchestrator uses this file

1. Scan the chapter tables below **top to bottom, Volume I → II → III → IV**.
2. The **first row whose Status is not `done`** is the chapter to work on.
   - `pending` → start the pipeline from stage 1 (research).
   - `in-progress` → a previous run stopped partway; resume from the first missing artifact.
3. Process **exactly one chapter** per orchestrator invocation, then stop. Do not cascade into
   the next chapter in the same run.
4. Only the **checkpoint** agent may change a Status value, and only after verifying all four
   artifacts for that chapter exist (see `.claude/agents/checkpoint.md`).
5. Never mark a chapter `done` without a corresponding file at `research/chapters/`. If this
   table says `done` but the file is missing, trust the file — fix the table, don't skip ahead.

## Status legend

| Status | Meaning |
|---|---|
| `pending` | Not started. No research file exists yet. |
| `in-progress` | Pipeline started; at least one stage artifact exists but the chapter isn't finished. |
| `done` | All four artifacts exist (`research/`, `research/analysis/`, `research/drafts/`,
`research/chapters/`) and checkpoint has committed them. |

## Fresh-start note (2026-07-12)

This project was reset to a clean slate: all previously generated chapters, drafts, analyses,
project-history notes, and coverage briefs were removed. **Every chapter below is `pending`** and
must be produced from scratch through the full pipeline. This roadmap treats **file-on-disk as
ground truth** — if a table row ever says `done` but the corresponding `research/chapters/` file
is missing, trust the filesystem and fix the table.

---

## Volume I — Foundations & the Core Building Blocks of Scalable Systems

Maps to PDF Phase 01 (Foundations) and Phase 02 (Core Building Blocks). Target: 200–350 pages.

| # | Chapter | PDF Phase | Status | research/ | research/analysis/ | research/drafts/ | research/chapters/ |
|---|---|---|---|---|---|---|---|
| 1 | The Network Is Not Reliable | 01 | `done` | networking.md | networking.md | ~~networking.md~~ | ch01_networking.md |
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

| # | Chapter | PDF Phase | Status | research/ | research/analysis/ | research/drafts/ | research/chapters/ |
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

| # | Chapter | PDF Phase | Status | research/ | research/analysis/ | research/drafts/ | research/chapters/ |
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

| # | Chapter | PDF Phase | Status | research/ | research/analysis/ | research/drafts/ | research/chapters/ |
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

## Chapter count summary

- Volume I: 9 chapters (0 done, 9 pending)
- Volume II: 6 chapters (0 done)
- Volume III: 6 chapters (0 done)
- Volume IV: 7 chapters (0 done)
- **Total: 28 chapters, 0 done, 28 pending**

## Next chapter for the orchestrator to pick up

**Chapter 2 — Inside the Machine — Processes, Threads, and Concurrency** (first non-`done` row).
