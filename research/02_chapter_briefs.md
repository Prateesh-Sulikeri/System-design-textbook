---
title: Verbatim chapter briefs given to the 9 Volume-I writing agents
status: reference — these are the exact prompts used; reuse them verbatim to resume/retry a chapter
last_updated: 2026-07-12
---

# Chapter Briefs

Each of the 9 agents below was told to first read
`/home/prateesh/projects/cc-docs/research/pipeline/STYLE_GUIDE.md` (the shared 20-section chapter
skeleton, admonition syntax, Mermaid diagram rules, and strict citation-verification rules — every
external URL must be WebFetch-verified before citing, never fabricated), then write its assigned
chapter to a specific output path, targeting 8,000–13,000 words.

All prompts told the agent it is "a contributing author on an elite system design textbook aimed at
backend engineers targeting companies like Google, Meta, Stripe, Netflix, Cloudflare," and to
reference earlier chapters by name (each chapter's brief listed which prior chapters' concepts it
could assume/reference without re-explaining).

Output paths below were under the now-ephemeral scratch dir; when resuming, redirect output to
`/home/prateesh/projects/cc-docs/research/chapters/chNN_<slug>.md` directly.

## Chapter 1 — The Network Is Not Reliable — STATUS: DONE (11,755 words, 10 diagrams, 19 verified citations)

Coverage required: OSI vs TCP/IP model; TCP three-way handshake, sequence/ack numbers, congestion
control evolution (slow start, AIMD, Reno vs CUBIC vs BBR), flow control, Nagle's algorithm /
TCP_NODELAY, TIME_WAIT, connection pooling implications; UDP and why QUIC is built on it; DNS
resolution walkthrough (recursive resolver, root/TLD/authoritative, caching/TTLs, DNS-based LB,
anycast — Cloudflare/Google examples); HTTP evolution 1.0→1.1 (keep-alive, pipelining HOL
blocking)→2 (multiplexing, HPACK, TCP-level HOL blocking)→3/QUIC (UDP-based, 0-RTT); TLS 1.2 vs 1.3
handshake, cert chains, ALPN; sockets API + connection reuse. Code: Python raw socket client/server,
Go TCP server (goroutine-per-connection), Java NIO non-blocking server.

## Chapter 2 — Inside the Machine — Processes, Threads, and Concurrency — STATUS: IN FLIGHT (not yet landed at time of interruption)

Coverage required: processes vs threads (address space, real context-switch cost numbers); CPU
scheduling basics and tail-latency relevance; blocking vs non-blocking I/O, select→poll→epoll/kqueue
and the C10K problem (explain why select doesn't scale and how epoll fixes it); event-loop
architecture (Node.js/Redis/nginx worker model) and where it falls over (CPU-bound work blocking the
loop); thread pools vs event loop vs async/await trade-off space; language concurrency models
compared (Java OS threads, Python asyncio, Go goroutines/M:N scheduler/GOMAXPROCS/work-stealing,
Java 21 virtual threads/Project Loom if verifiable); race conditions, mutexes, semaphores, condition
variables, deadlock (Coffman conditions), memory visibility/happens-before, false sharing. Real
systems: nginx worker model, Redis single-threaded event loop rationale, Go scheduler. Code: Java
ExecutorService thread pool with a race-condition bug then fixed with a lock; Go goroutines + worker
pool with channels; Python asyncio server.

## Chapter 3 — The Discipline of Estimation — STATUS: DONE (see file for exact stats; ~7-10k word target)

Coverage required: why estimation is a real skill (infra sizing, catching order-of-magnitude design
errors, communicating scale assumptions); latency-numbers-every-programmer-should-know table with a
verified source (Jeff Dean-attributed original, Colin Scott's interactive/updated version) and
discussion of how the numbers shifted over the last decade (NVMe, faster networks); Little's Law
(L = λW) with a worked concurrency example; back-of-envelope method (DAU/MAU→QPS with peak:average
ratios, storage estimation with replication/retention, bandwidth estimation, read:write ratio
impact); two full worked examples (URL shortener at 100M URLs / 100:1 read:write; chat app at 50M
DAU) with real arithmetic shown; common mistakes (KB vs KiB, peak-vs-average, forgetting replication
factor, bits vs bytes, index/metadata overhead).

## Chapter 4 — Load Balancing — STATUS: IN FLIGHT (not yet landed at time of interruption)

Coverage required: L4 vs L7 LB (what each layer can see, latency/CPU cost, when you need L7);
hardware vs software LBs and the shift to software/cloud-native; algorithms in depth — round robin,
weighted RR, least connections, least response time, power-of-two-choices (with the actual
intuition for why it beats pure random), consistent hashing (ring, virtual nodes, add/remove-node
behavior implemented precisely); health checking (active vs passive, outlier detection, cascading
failure risk from health checks); global server load balancing (DNS-based GLB, anycast, geo-routing)
trade-offs vs single regional LB; sticky sessions as an anti-pattern and alternatives. Real systems:
Google Maglev paper, AWS ELB/NLB/ALB differences, Envoy at Lyft. Code: Go consistent-hashing ring
with virtual nodes (Add/Remove/Get), Python simple L7 weighted/least-connections reverse-proxy LB,
Java client-side load-balancing example.

## Chapter 5 — Caching — STATUS: IN FLIGHT (not yet landed at time of interruption)

Coverage required (flagged as one of the most important chapters, longer target 9-13k words): cache
levels in a real request path (browser→CDN→reverse proxy→app→distributed cache→DB buffer
pool) walked end to end; patterns — cache-aside, read-through, write-through, write-behind (+
durability risk), refresh-ahead, each with failure modes not just happy path; eviction — LRU
(hashmap + doubly linked list, O(1)), LFU, ARC briefly, CLOCK (OS page cache approximation);
invalidation — TTL vs explicit vs event-driven, race conditions between invalidation and concurrent
writes; thundering herd/dogpile — causes and mitigations (request coalescing/singleflight, locking,
XFetch probabilistic early expiration, staggered TTLs); Redis internals in real depth (single-thread
event loop rationale, SDS strings, ziplist/listpack, skiplist for sorted sets, incremental rehashing
hash table, RDB vs AOF persistence, async replication + WAIT, Redis Cluster hash-slot sharding);
Memcached internals (slab allocator, internal fragmentation, multi-threaded model); hit-rate math and
working-set sizing. Real systems: Meta TAO, Netflix EVCache, CDN edge caching. Code: Java O(1) LRU
cache built from HashMap+DLL (not LinkedHashMap shortcut), Python Redis cache-aside with TTL +
thundering-herd lock fix, Go singleflight-style request coalescing.

## Chapter 6 — APIs and Protocols — STATUS: DONE (11,629 words, 5 diagrams, 16 verified citations)

Coverage required: REST per Fielding's actual constraints vs how industry uses the term (myth-busting);
gRPC in depth (Protobuf binary encoding, schema-evolution compatibility rules, HTTP/2 transport,
unary/server-stream/client-stream/bidi streaming); GraphQL (over/under-fetching fix, backend N+1
problem, HTTP-cache-unfriendliness vs REST GETs, query cost analysis for abuse prevention); idempotency
(safe vs idempotent methods precisely, idempotency-key pattern, Stripe's implementation verified);
pagination (offset-based flaws under concurrent writes/large offsets, cursor-based, keyset pagination
implemented precisely); versioning strategies (URI, header, content negotiation) trade-offs; rate
limiting algorithms implemented precisely — fixed window (boundary burst flaw), sliding window log
(accurate, memory-heavy), sliding window counter (good approximation), token bucket (burst-friendly),
leaky bucket (smooths output) — plus distributed correctness via Redis + Lua atomicity. Real systems:
Stripe API design, GitHub GraphQL API, gRPC's origin at Google. Code: Go token bucket, Python
Redis+Lua sliding window counter, .proto service def + Java gRPC client stub.

## Chapter 7 — Asynchronous Messaging and Queues — STATUS: IN FLIGHT (not yet landed at time of interruption)

Coverage required: why async messaging exists (decoupling, buffering/load-spike absorption, fan-out,
non-blocking retry); point-to-point vs pub/sub semantics; delivery guarantees rigorously (at-most-once,
at-least-once, exactly-once — and why true end-to-end exactly-once is effectively impossible across a
network boundary, how systems approximate it via idempotent consumers + at-least-once + dedup); Kafka
internals in depth (commit-log abstraction, partitions and per-partition-only ordering, offsets and
consumer-group rebalancing, ISR replication and per-partition leader/controller role, producer
acks=0/1/all durability-latency trade-off, log compaction vs retention deletion, consumer lag as an
operational metric); RabbitMQ internals (exchanges — direct/topic/fanout/headers, bindings, queues,
AMQP basics) contrasted against Kafka's smart-broker-vs-dumb-broker/pull-model difference; managed
queues overview (SQS standard vs FIFO, visibility timeout) vs self-hosted operational differences;
backpressure propagation, dead-letter queues, poison messages, retry+backoff (forward-referencing the
not-yet-written distributed-systems resilience material conceptually). Real systems: Kafka's origin at
LinkedIn, Uber's Kafka usage at scale, a verified real postmortem about consumer lag/backpressure.
Code: Java Kafka producer/consumer with manual offset commit (at-least-once semantics), Python
Kafka/RabbitMQ consumer with idempotent dedup-by-message-ID, Go bounded-concurrency worker pool with
graceful shutdown consuming from a queue.

## Chapter 8 — Proxies, Gateways, and Service Mesh — STATUS: IN FLIGHT (not yet landed at time of interruption)

Coverage required: forward vs reverse proxy (precise distinction, who each hides); API Gateway pattern
(cross-cutting concerns it centralizes — auth, rate limiting, routing, protocol translation,
BFF/aggregation — and the new critical-path bottleneck it introduces); service mesh deep dive (sidecar
pattern rationale, data plane vs control plane split, mTLS for zero-trust service-to-service auth,
traffic shaping pushed into infra — canary, mirroring, retries/timeouts/circuit-breaking); Envoy
architecture specifically (xDS API for dynamic config, listeners/filters/clusters model); Istio (or
comparable) as a control-plane example programming Envoy sidecars; Kubernetes-specific context
(Ingress controllers vs the newer Gateway API, and how both relate to/differ from a full mesh); costs
of a mesh (added per-hop latency, operational complexity, when a team is too small to justify one).
Real systems: Netflix Zuul, Lyft's creation/use of Envoy, a verified real service-mesh adoption
story/postmortem. Code: Go minimal reverse proxy via net/http/httputil.ReverseProxy with custom
Director; example static Envoy config YAML (listener+route+cluster); Python API-gateway middleware
sketch (auth + rate-limit-check + routing).

## Chapter 9 — Observability — Metrics, Logs, and Traces — STATUS: IN FLIGHT (not yet landed at time of interruption)

Coverage required: the "three pillars" framing plus the honest critique of it (Charity
Majors/Honeycomb's argument that high-cardinality structured events matter more than pillar-counting
— verify and cite); metrics in depth (counters/gauges/histograms, Prometheus data model, label
cardinality-explosion trap, pull vs push collection); distributed tracing in depth (spans, W3C Trace
Context propagation/traceparent header, trace assembly across services, head-based vs tail-based
sampling and why tail-based matters for rare slow/error traces, OpenTelemetry as the vendor-neutral
standard); structured logging (JSON/key-value vs free text at scale, log levels, sampling at high
volume, correlation IDs tying logs to traces); SLIs/SLOs/SLAs precisely distinguished, error budgets
and how they change engineering behavior (Google SRE book grounding); alerting philosophy
(symptom-based vs cause-based, alert fatigue, multi-window multi-burn-rate alerting per Google SRE).
Real systems: Google's Dapper paper (tracing origin), Honeycomb's philosophy, Prometheus/Grafana or
Datadog architecture. Code: Python Flask/FastAPI instrumented with OpenTelemetry (custom span), Go
Prometheus histogram for request latency, Java structured logging with correlation-ID propagation via
SLF4J MDC.
