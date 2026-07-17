---
title: The Network Is Not Reliable
topic: networking
generated_by: researcher
model: claude-haiku
stage: research
status: complete
created: 2026-07-17
---

# Summary

Networks fail in multiple distinct ways: packets get lost due to congestion or hardware errors, latency varies unpredictably, entire network segments partition from others, and individual nodes may crash or become unreachable. These failures are not rare edge cases—they are fundamental design constraints that every distributed system must anticipate and handle. Understanding network unreliability and the end-to-end argument is the foundation for designing resilient systems.

# Key Concepts

- **Packet loss**: Data dropped in transit due to buffer overflows, hardware errors, congestion, or signal degradation; requires retransmission at some layer.
- **Latency**: Variable delay in message delivery; directly impacts timeout calculations and can trigger cascading failures under load.
- **Jitter**: Unpredictable variation in latency; breaks assumptions in retry logic and timeout mechanisms that assume relatively stable round-trip times.
- **Partial failure**: When only some components of a distributed system fail while others continue operating; harder to detect and reason about than total failure.
- **Network partition** / **split-brain**: Two or more parts of a cluster become unable to communicate, potentially electing multiple leaders or diverging state.
- **Timeout ambiguity**: When a client receives no response, it cannot know whether the server crashed before processing, crashed after processing, or succeeded but the response was lost.
- **The end-to-end argument**: Functions requiring correct end-to-end behavior must ultimately be implemented by the endpoints themselves; lower-layer reliability measures are supplements, not replacements.
- **Idempotency**: An operation that produces the same result when executed multiple times; enables safe retries in the face of timeout ambiguity.
- **Exponential backoff**: A retry strategy that increases the delay between successive attempts; reduces load on congested networks but requires careful tuning for timeout-sensitive applications.
- **Quorum-based consensus**: A majority of nodes must agree on state changes; mathematically prevents split-brain because two disjoint majorities cannot exist in the same cluster.
- **Fencing / STONITH**: Techniques to prevent a stale leader from corrupting state by preventing it from issuing commands (fencing tokens) or forcefully removing it from the system (hardware power-off).

# Important Facts

## Network Reliability Mechanisms in TCP/IP

- **RFC 793** defines TCP as providing reliable host-to-host communication by using sequence numbers to detect packet loss, checksums to detect corruption, and automatic retransmission when acknowledgments are not received within a timeout interval.
- **TCP retransmission timeout (RTO) calculation** is specified in **RFC 6298**: RTO = SRTT + max(G, 4 × RTTVAR), where SRTT is smoothed round-trip time and RTTVAR is round-trip time variance. The initial RTO is set to 1 second (or 3 seconds during SYN retransmission).
- **TCP uses exponential backoff**: after each retransmission timeout, RTO is doubled (RTO ← RTO × 2) to reduce congestion during network stress. Connection abandonment occurs after 63 × initial RTO (sum of all exponentially-backed-off intervals).

## Network Unreliability—Causes and Manifestations

- **Packet loss** primary causes: network congestion (most common), faulty hardware (routers, switches, NICs), damaged cabling and signal degradation, misconfigured firewalls/QoS, software bugs in network device firmware, and high latency creating additional hop delay.
- **Jitter** (latency variation) results from lack of packet prioritization (lower-priority packets queue behind high-priority traffic) and routing inefficiencies requiring packet rerouting. Jitter breaks timeout assumptions; systems tolerating steady latency often fail under variable latency.
- **Network latency** varies with distance (speed-of-light limits), number of hops, and congestion. Adding just 50–100 ms of additional latency to a timeout-based failure detector can trigger false positives in an asynchronous system.

## The End-to-End Argument

- **Saltzer, Reed, and Clark's 1984 paper "End-to-End Arguments in System Design"** established that functions requiring correctness guarantees (like secure file transfer, duplicate suppression, or crash recovery) must ultimately be implemented at the application layer, even if lower layers also provide partial support. Lower-layer reliability is a performance optimization, not a correctness guarantee.
- Example: A file transfer cannot rely solely on network-layer checksums to guarantee data integrity; the application must compute end-to-end checksums because corruption can occur in host memory, disk, or application code after the network layer has verified correctness.

## Timeout Ambiguity

- When a client sends a request and receives no response before the timeout fires, it cannot distinguish three scenarios: (1) the server crashed before processing, (2) the server processed successfully but the response was lost, (3) the server is processing but slow.
- This ambiguity forces a design choice: retry (risking duplicate processing if the first request succeeded), or fail (risking unnecessary data loss if the server will eventually respond). **Idempotency enables safe retries** by ensuring duplicate requests produce the same effect as the original.
- Real-world example: A user clicks "purchase" → network timeout → no confirmation returned → user sees error but payment already processed. Without idempotency keys, retrying would charge twice.

## Idempotency and Retry Safety

- **Idempotent operation**: executing it multiple times produces the same result as executing it once. GET and PUT are typically idempotent (GET returns the same data; PUT overwrites with the same value). POST is often not idempotent (creates a new resource each time).
- **Implementation via idempotency keys**: client generates a unique request ID (UUID) and sends it with the request; server stores the result of the first execution and replays it for subsequent requests with the same ID. Deduplication record must be atomic with the effect (same transaction or derived deterministically).
- **Stripe, PayPal, AWS (ClientToken), and other payment processors** use idempotency keys; this is now a standard pattern for any operation where duplicates cause harm (payments, order placement, fulfillment).

## Partial Failures and Detection

- In asynchronous networks, there is no deterministic way to distinguish a crashed node from a slow node before a timeout fires. This is the **FLP Impossibility** (Fischer-Lynch-Paterson), which implies failure detection always relies on time-based assumptions (timeouts) that can produce false positives.
- **Byzantine Fault Tolerance** requires at least 3f + 1 nodes to tolerate f arbitrary (malicious or corrupted) node faults. A malicious node can behave erratically, making consensus difficult.
- **Split-brain prevention** requires **quorum-based consensus**: a leader can only be elected and commit writes if it has acknowledgment from a majority (N/2 + 1) of nodes. Two disjoint majorities cannot exist in a cluster, making split-brain mathematically impossible. **Fencing tokens** (monotonically-increasing numbers issued with each leadership change) prevent a stale leader from corrupting data if communication to other nodes later recovers.

# Interesting Implementation Details

## Real Production Incidents Caused by Network and Timeout Assumptions

### AWS Kinesis Outage (July 30, 2024)

- **Root cause**: A routine deployment exposed a flaw in Kinesis cell management when handling an unusual workload—a very large number (>10,000) of very low-throughput shards. The cell management system incorrectly marked healthy hosts as unhealthy, triggering excessive shard redistribution that overloaded connection provisioning systems.
- **Duration**: ~7 hours (2:45 PM–9:37 PM PDT on July 30, 2024).
- **Affected services**: CloudWatch Logs, Data Firehose, S3 event delivery, ECS, Lambda, Redshift, Glue, API Gateway, MWAA.
- **Lesson**: Cascading failures occur when internal timeouts and health-check logic fail under edge-case workloads. The incident shows how a single component's broken assumptions about workload distribution can amplify across the entire platform.

### Cloudflare Global Outage (November 18, 2025)

- **Root cause**: A database permissions change caused a ClickHouse query to output duplicate entries in a Bot Management feature configuration file, doubling its size from ~60 features to ~200. When this oversized file was distributed to edge workers, it exceeded the memory preallocation limit, causing a panic and cascading HTTP 5xx errors.
- **Duration**: ~5 hours 46 minutes (11:20 UTC–17:06 UTC on November 18, 2025).
- **Impact**: Core proxy system unable to process traffic for any customer relying on Bot Management; also affected Workers KV and Access services.
- **Lesson**: A single misconfigured data replication can crash an entire global platform in seconds because configuration changes are propagated asynchronously and globally. No upstream validation prevented corrupt metadata from reaching production.

### Google Cloud VMware Engine Outage (July 14–15, 2026)

- **Root cause**: An incorrect network configuration update caused BGP session flapping and broke inter-zone communication for stretched GCVE clusters. The faulty configuration prevented cluster zones from communicating with the witness appliance, making it impossible for zones to safely synchronize state.
- **Duration**: ~11 hours 46 minutes (10:00 PDT July 14–21:46 PDT same day, 2026).
- **Affected regions**: Sydney (australia-southeast1), Melbourne (australia-southeast2), Frankfurt (europe-west3), and northamerica-northeast2; VMs remained running but were unreachable.
- **Lesson**: A network partition (inter-zone communication loss) is indistinguishable from a slow zone at the detection layer. The incident shows how single configuration changes can partition an entire infrastructure and that recovery requires not just fixing the partition, but rolling back corrupted state.

## TCP Reliability in Practice

- TCP's retransmission mechanism adapts to network conditions by measuring round-trip time (RTT) and computing a dynamic RTO. However, this adaptation has limits: in a congested network where RTO exceeds 60 seconds, applications often give up rather than wait for TCP's recovery.
- Application-layer timeout (e.g., HTTP request timeout set to 30 seconds) often fires before TCP has exhausted retransmission attempts, creating a mismatch: the application believes the server is dead, but TCP is still trying to recover.
- **Backoff strategies** beyond TCP's built-in exponential backoff (e.g., adding random jitter to avoid thundering herd) are application-specific; TCP alone does not prevent multiple clients from simultaneously retrying after a timeout on the same overloaded server.

## Quorum-Based Systems in Practice

- **Raft consensus** (used by etcd, Consul, CockroachDB, and many others) ensures a leader can only commit writes if it has acknowledged by a quorum (majority). If a leader loses connection to the quorum, it steps down and cannot make decisions, preventing split-brain.
- **Fencing tokens** in systems like Google Chubby: each leader is issued a monotonically-increasing token (epoch or lease generation number). Before executing a critical operation, the leader checks with other nodes or a fencing service to ensure its token is still the current one. A stale leader's operations are rejected even if network partition ends.
- **STONITH** (Shoot The Other Node In The Head) in high-availability clusters: if a node is suspected of being in an inconsistent state, a hardware power-management interface can force a hard power-off. This guarantees the suspect node cannot issue conflicting writes.

# Prerequisite Concepts Assumed

Readers must already understand **TCP/IP fundamentals**: how TCP establishes connections via three-way handshake, that TCP operates reliably over an unreliable IP layer by using sequence numbers and retransmissions, and the concept of ports and socket programming. Readers should also have basic familiarity with **asynchronous communication**: the idea that messages sent between systems may be delayed, reordered, or lost, and that systems must account for this. Finally, readers should understand **basic consensus concepts**: the notion that distributed systems must coordinate state across multiple machines, and that this coordination becomes difficult when some machines fail or cannot communicate.

# Modern Relevance / Current Usage (2024+)

Network unreliability remains the foundational design constraint in cloud infrastructure (AWS, Google Cloud, Azure), Kubernetes-based systems, and microservices architectures. Every major cloud provider now publishes post-incident reports; the 2024–2026 reports confirm that network partitions, timeout miscalibration, and cascading failures due to retry storms are still the root cause of significant outages. Idempotency keys have become standard practice (Stripe, PayPal, AWS, Google Cloud APIs all require or recommend them). Quorum-based consensus is the standard for managing state in distributed databases (CockroachDB, YugabyteDB, Vitess) and coordinating services (Consul, etcd). Chaos engineering tools (Gremlin, Pumba, Chaos Mesh) now routinely inject network latency, jitter, and packet loss into production systems to test timeout assumptions. The end-to-end argument continues to influence protocol design; application-layer encryption (TLS) has largely superseded reliance on network-layer security because the end-to-end argument proves that network-layer security alone is insufficient for correctness.

# Further Investigation

- **FLP Impossibility**: The research briefly mentions that you cannot distinguish crashed from slow nodes in an asynchronous system, but the full implications (and practical workarounds via failure detector oracles) deserve deeper coverage when discussing consensus algorithms.
- **Timeout tuning in practice**: Most systems use fixed or exponentially-backed-off timeouts, but adaptive timeout calculation (similar to TCP's RTO estimation) for application-level protocols is underdeveloped. Modern systems often use heuristics (percentile latencies, circuit breakers) rather than principled approaches.
- **Idempotency at scale**: The research covers idempotency keys, but practical questions (garbage collection of dedup tables, what to do when dedup storage is full, idempotency across service boundaries) are complex and system-specific.
- **Network monitoring and observability**: Detecting packet loss, latency jitter, and partial failures in production requires sophisticated monitoring (e.g., BPF-based tools, passive packet analysis). Active measurement (sending synthetic probes) introduces its own failure modes.
- **Byzantine vs. Crash failures**: The research assumes crash failures (a node either works or is down), but some real systems experience Byzantine failures (bit flips, memory corruption). Detecting and recovering from Byzantine failures is significantly more difficult.

# Sources

- https://web.mit.edu/saltzer/www/publications/endtoend/endtoend.pdf
- https://www.ietf.org/rfc/rfc793.txt
- https://www.rfc-editor.org/rfc/rfc6298.html
- https://obkio.com/blog/what-causes-packet-loss/
- https://www.agora.io/en/blog/jitter-vs-latency/
- https://aws.amazon.com/message/073024/
- https://blog.cloudflare.com/18-november-2025-outage/
- https://status.cloud.google.com/incidents/T8gmtofFSTGT5tbhyciF
- https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/
- https://blog.algomaster.io/p/idempotency-in-distributed-systems
- https://iam.slys.dev/p/how-systems-handle-failure-retries
- https://www.sysdesai.com/learn/distributed-systems/split-brain
- https://www.the-paper-trail.org/post/2008-08-13-a-brief-tour-of-flp-impossibility/
- https://infoscience.epfl.ch/bitstreams/0d2f441b-694c-4d08-9dfe-eb5b7d3556a6/download
