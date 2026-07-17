## Important Notes: Chapter 1 — The Network Is Not Reliable

### Quick Context

Networks fail constantly: packets drop, latency spikes unpredictably, entire segments partition from each other, and nodes crash without announcement. These aren't rare edge cases—they're design constraints you must plan for. Understanding network unreliability, timeout ambiguity, and idempotency is foundational to building systems that don't lose money, data, or users when things go wrong. Every distributed system interview will expect you to reason about these failures and articulate concrete patterns (idempotency keys, quorum consensus, fencing) that prevent cascading failures.

### 1. Core Concepts

**The Failure Spectrum**

Network failures aren't binary. They fall into distinct failure modes:

- **Packet loss**: Congestion causes buffer overflows, hardware faults corrupt frames, firmware bugs drop frames, or misconfigured firewalls silently discard packets. Most common cause: network congestion during traffic spikes.
- **Latency variation**: Normal and expected. A 10 ms base latency can spike to 200 ms or higher under load.
- **Jitter**: The unpredictable variation in latency. A system tuned to tolerate "mostly 50 ms" breaks when jitter ranges from 5 ms to 300 ms because retry assumptions collapse.
- **Partial failure**: Only some nodes crash or become unreachable; the rest keep running. This is harder to reason about than total failure because the system still partially functions, creating ambiguity about what's actually broken.
- **Network partitions**: A cluster of five nodes splits into two groups that can't communicate. Both sides might elect leaders independently, leading to split-brain—multiple nodes claiming authority simultaneously.

**Why Timeout Ambiguity Matters**

When your client times out waiting for a server response, you face three irreconcilable scenarios:

1. The server crashed **before** processing → retrying is safe and necessary.
2. The server processed **successfully but lost the response** → retrying causes duplicate processing (catastrophic for payments, orders, state mutations).
3. The server is **still processing** → retrying before it finishes causes redundant work and resource waste.

You cannot distinguish these three cases by looking at the elapsed time alone. This is the core tension that forces architecture-level decisions throughout distributed systems. It explains why timeouts are so dangerous: they force a binary decision (succeed/fail) based on an ambiguous signal (elapsed time).

```mermaid
graph TD
    A["Client sends request<br/>Waits for response"] --> B["Timeout fires after T seconds"]
    B --> C1["Scenario 1:<br/>Server crashed BEFORE processing"]
    B --> C2["Scenario 2:<br/>Server processed successfully<br/>but LOST response"]
    B --> C3["Scenario 3:<br/>Server STILL PROCESSING"]
    
    C1 --> D1["Action: SAFE to retry<br/>Server never saw request"]
    C2 --> D2["Action: DANGEROUS to retry<br/>Would cause duplicate processing"]
    C3 --> D3["Action: UNKNOWN<br/>If retried, causes redundant work"]
    
    D1 --> E["Problem: Cannot distinguish<br/>based on elapsed time alone"]
    D2 --> E
    D3 --> E
    
    style C1 fill:#90EE90
    style C2 fill:#FFB6C6
    style C3 fill:#FFE4B5
    style E fill:#FFCCCC
```
*Figure: Timeout ambiguity — three indistinguishable scenarios. The three scenarios cannot be distinguished by measuring elapsed time alone; this forces architecture-level decisions (idempotency keys, quorum consensus) to ensure correctness.*

**TCP's Adaptation (But Not Enough)**

[RFC 793](https://www.ietf.org/rfc/rfc793.txt) requires TCP to detect loss via sequence numbers and retransmit automatically. [RFC 6298](https://www.rfc-editor.org/rfc/rfc6298.html) specifies how to calculate the retransmission timeout (RTO): start at 1 second, measure round-trip time (RTT), smooth it using an exponential-weighted average (SRTT), estimate variance (RTTVAR), and compute: **RTO = SRTT + 4 × RTTVAR**. When a timeout fires, double RTO and retry. After ~63 retransmissions (exponential backoff), TCP gives up. <!-- PROOFREADER FLAG: the "~63 retransmissions" figure is not stated in RFC 6298 (verified via WebFetch this session — RFC 6298 covers RTO computation only, not a retry-count ceiling) and has no separate citation. Common real-world defaults are much lower (e.g. Linux's net.ipv4.tcp_retries2 defaults to 15, roughly 15-20 minutes of retrying). Verify the intended source/number before publishing, or cite the specific OS/RFC this figure comes from. -->

The problem: applications often set their own timeouts (e.g., 30 seconds for HTTP) that fire **before** TCP has exhausted its retransmission budget. Applications see "connection timed out" and fail, but TCP is still trying. This mismatch between application-level and transport-level timeouts creates reliability gaps.

**The End-to-End Argument and Why It Matters**

[Saltzer, Reed, and Clark's 1984 paper](https://web.mit.edu/saltzer/www/publications/endtoend/endtoend.pdf) proved that functions requiring correctness guarantees (secure file transfer, duplicate suppression, payment idempotency) must be implemented at the application layer. Lower-layer reliability (TCP checksums, network-layer CRCs) is a **performance optimization, not a correctness guarantee**. Corruption can occur in host memory, disk caches, or application code after the network layer has verified the packet. This principle cuts deep: it explains why TLS encryption moved to the application layer (not network layer), why idempotency keys must be application-level constructs, and why cluster coordination can't be delegated entirely to heartbeat timers.

**Idempotency: The Solution to Timeout Ambiguity**

An operation is idempotent if running it once produces the same result as running it N times. GET requests are naturally idempotent (fetching returns the same data). POST requests are not (creating a new resource each call). For operations where timeout ambiguity is dangerous—payments, order placement, database writes—you need **idempotency keys**.

The pattern: Client generates a UUID and includes it with the request. Server atomically checks: *Has this UUID already been processed?* If yes, replay the cached result. If no, execute once and cache. This transforms a non-idempotent operation (POST) into one you can safely retry. AWS documents this pattern for its [own APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/), and both Stripe (via the [`Idempotency-Key` header](https://docs.stripe.com/api/idempotent_requests)) and PayPal (via the [`PayPal-Request-Id` header](https://developer.paypal.com/api/rest/reference/idempotency/)) require idempotency keys on their payment-creating REST calls, because the cost of duplicate charges is unacceptable.

**Consensus, Quorums, and the Split-Brain Problem**

When a cluster partitions into isolated groups, both may have live nodes that want to make decisions. Without coordination, you get split-brain: two leaders, divergent state, data loss. [RFC 6298 style timeout mechanisms](https://www.rfc-editor.org/rfc/rfc6298.html) alone cannot prevent this—a timeout-based heartbeat can only detect *suspicion*, not *certainty*.

The quorum rule solves this: A majority (N/2 + 1 nodes) must agree before committing writes. Mathematically, two disjoint majorities cannot exist in the same cluster. If a leader loses quorum due to partition, it **must step down** and stop processing writes. This prevents split-brain. Systems like etcd (Raft consensus) enforce this: a leader can only commit if it has acknowledgment from a quorum.

```mermaid
graph TB
    subgraph before["Before Partition"]
        A1((A))
        B1((B))
        C1((C))
        D1((D))
        E1((E))
        A1 --- B1 --- C1 --- D1 --- E1
        L1["Leader: A<br/>Can commit with quorum of 3"]
    end
    
    subgraph partition["Network Partition Occurs"]
        L2["← Partition boundary →"]
    end
    
    subgraph after["After Partition"]
        subgraph isolated["Partition 1 (Isolated)"]
            A2((A<br/>LEADER))
            A2_status["Status: Alone<br/>Nodes: 1/5<br/>Quorum needed: 3"]
        end
        
        subgraph majority["Partition 2 (Majority)"]
            B2((B))
            C2((C))
            D2((D))
            E2((E))
            B2 --- C2 --- D2 --- E2
            L2_status["Status: Active<br/>Nodes: 4/5<br/>Quorum achieved: YES"]
        end
    end
    
    decision["Quorum Check:<br/>A has 1 node (NO quorum)<br/>B,C,D,E has 4 nodes (YES quorum)"]
    outcome1["Partition 1:<br/>A's leader STEPS DOWN<br/>Cannot commit writes"]
    outcome2["Partition 2:<br/>New leader elected<br/>CAN commit writes"]
    healing["Partition heals:<br/>Only one authoritative log exists<br/>No split-brain!"]
    
    before --> partition --> after
    after --> decision
    decision --> outcome1
    decision --> outcome2
    outcome1 --> healing
    outcome2 --> healing
    
    style outcome1 fill:#FFB6C6
    style outcome2 fill:#90EE90
    style healing fill:#87CEEB
```
*Figure: Quorum-based partition tolerance. When a 5-node cluster partitions into [A] (isolated) and [B,C,D,E] (majority), the quorum rule ensures only the majority partition can commit writes. The isolated leader (A) steps down because it cannot reach a quorum of 3 nodes. This prevents split-brain and ensures consistency when the partition heals.*

**Fencing Tokens and Zombie Leaders**

Quorum prevents *new* split-brains from forming, but healing from an old partition is tricky. Imagine:

1. Leader L commits write W to a quorum, considers it durable.
2. Network partition isolates L from other nodes.
3. New leader L' is elected and commits write W' that contradicts W.
4. Partition heals; L still doesn't know it was replaced.
5. L issues conflicting commands based on its stale authority.

Fencing tokens (monotonically-increasing numbers issued per leadership change) solve this: Each leader gets a token. Before executing critical operations, the leader verifies its token hasn't been superseded. A stale leader's operations with an old token are rejected by other nodes. This prevents zombie leaders from corrupting data during partition recovery.

**FLP Impossibility and Practical Workarounds**

Fischer-Lynch-Paterson (FLP) proved that in asynchronous systems, no deterministic algorithm can achieve consensus if even one node might fail. The implication: you cannot distinguish a crashed node from a slow node using time alone before a timeout fires. This means failure detection always relies on **time-based assumptions** (timeouts) that can produce false positives (incorrectly suspecting a live node as dead).

In practice, systems work around this by accepting timeouts as an oracle: *If we don't hear from you within T seconds, we assume you're dead.* This is not deterministic, but it's practical. The key is tuning T to minimize both false positives (wrongly suspecting a live node) and false negatives (failing to detect a truly dead node quickly). [FLP Impossibility research](https://www.the-paper-trail.org/post/2008-08-13-a-brief-tour-of-flp-impossibility/) explains the proof and its implications for distributed systems design.

### 2. Applying It — A Worked Mini-Scenario

Imagine building a payment processor backend. A user clicks "Buy Now" ($50 charge), and the request reaches your payment service.

**The Problem**: Your payment handler calls an external bank API. The network times out after 10 seconds. Your code executes:

```
POST /charge with amount=$50, account_id=12345
```

Network timeout. You don't know if:
- The bank crashed before debiting the account (need to retry).
- The bank charged the account but lost the response (DO NOT retry; would charge twice).
- The bank is slow and will respond soon (give it more time).

**Without Idempotency**: You retry the POST. The bank processes it twice. Your user is charged $100. Customer support nightmare, legal liability.

**With Idempotency**: Client generates UUID = `550e8400-e29b-41d4-a716-446655440000` and includes it:

```
POST /charge with amount=$50, account_id=12345, idempotency_key=550e8400-e29b-41d4-a716-446655440000
```

Server's first action (in a transaction):
1. Check: *Has this key been processed before?*
2. If yes, return cached result (success).
3. If no, proceed to debit account, store result with key.

Network timeout. Client retries with the **same UUID**. Bank's dedupe check sees the key already exists, returns the cached success response instantly. User charged once. Success.

**The Cluster Layer**: Now imagine your payment service is replicated across three nodes for high availability. A network partition splits the cluster into two groups: [Node A] isolated, [Nodes B, C] together. Node A's leader thinks it's still in charge and continues accepting writes. Nodes B and C elect a new leader among themselves.

Without quorum: You have two leaders, split-brain, divergent transaction logs.

With quorum (3 nodes, require 2): Node A (alone) cannot reach quorum of 2 nodes, so its leader steps down immediately. Only Nodes B+C (quorum achieved) can commit new writes. Partition heals; only one authoritative log exists. The system recovers cleanly because the quorum rule prevented both partitions from believing they had authority.

### 3. Trade-offs & Decision Table

| Scenario | Choose Idempotency Keys | Choose Non-Idempotent | Choose Quorum Consensus |
|----------|---|---|---|
| **Payment processing, order placement, account debits** | ✓ Essential | — | ✓ Use with quorum |
| **Read-heavy operations (fetches, list APIs)** | — | ✓ Inherently safe | Optional; caching preferred |
| **Single-region, single-leader database writes** | ✓ Still recommended | — | — |
| **Multi-node cluster coordination** | ✓ At application layer | — | ✓ Mandatory (Raft, Paxos) |
| **Temporary cache invalidation** | — | ✓ Acceptable (idempotent anyway) | — |
| **Non-critical log entries, metrics** | — | ✓ Duplicates acceptable | — |
| **Partition-tolerant systems (multi-region)** | ✓ Essential | — | ✓ Quorum per region or global consensus required |
| **Low-latency requirements** | — | Consider cost | May add latency; must tune timeout |

**Key Trade-off**: Idempotency keys require storage (dedup tables), garbage collection, and atomic transactions. High-throughput systems incur non-trivial overhead. Quorum consensus reduces throughput (must wait for majority) and adds latency. Both are essential for correctness but costly. The question is not "should we use these?" but "what are we willing to pay to prevent data loss?"

### 4. Common Mistakes

1. **Setting Timeouts Without Measuring Latency**: Engineers pick a timeout (e.g., 5 seconds) from thin air without measuring P99 latency under load. Result: false positives triggering retries on perfectly healthy systems. Always measure baseline latency and tail latencies (P95, P99, P99.9) before setting timeouts. Start conservative (higher timeouts), then tighten gradually.

2. **Assuming TCP Retransmissions Solve Everything**: Code that says "TCP is reliable, so if the send() call succeeds, the data made it" is wrong. TCP retransmits at the transport layer, but application-layer timeouts can fire before TCP exhausts its retries, leaving data in flight. Always pair application retries with idempotency, not just TCP.

3. **Retrying Without Exponential Backoff**: A cascade of retries without backoff (e.g., "if failed, retry immediately in a loop") turns a transient 1-minute outage into hours of recovery by flooding the already-overloaded server with more requests. Use exponential backoff (1s, 2s, 4s, 8s...) and add jitter (random delay) to avoid thundering herd where all clients retry simultaneously at the same moment.

4. **Implementing Idempotency Keys Incorrectly**: Mistakes include: (a) storing the key without the result (can't replay), (b) not making the key + execution atomic (other requests sneak in and see intermediate state), (c) garbage-collecting too aggressively (returning "not found" for a key that succeeded ages ago), (d) not including the key in all related operations across service boundaries. Idempotency requires discipline; do it right or not at all.

5. **Ignoring Partition Scenarios in Design**: Teams often assume "if a node is unreachable, it's crashed" without considering that your node might be the crashed one (others went on without you). Not implementing quorum or fencing means split-brain is possible. Worse: the cost of split-brain (data divergence, cascading customer impact) often exceeds the cost of implementing quorum-based coordination.

6. **Misunderstanding Jitter as a Small Effect**: Latency tail variance (jitter) is subtle because systems often perform fine under *consistent* high latency (everyone waits the same amount), but fail under variable latency when retry logic breaks. A timeout tuned for 50 ms latency fails when jitter adds 200 ms spikes even if average latency is still 50 ms. Always test with jitter explicitly.

### 5. Must-Know Interview Points

- **Packet loss, latency, and jitter are design constraints, not anomalies.** You assume they will happen.
- **Timeout ambiguity** prevents you from knowing whether to retry or fail. Retrying without idempotency risks duplicate processing.
- **Idempotency keys** enable safe retries by detecting and deduplicating identical requests. Storage and garbage collection are your trade-offs.
- **Quorum consensus** (N/2 + 1 nodes must agree) mathematically prevents split-brain and is mandatory for multi-node coordination.
- **Fencing tokens** prevent a stale leader (isolated during a partition) from corrupting data after partition recovery.
- **FLP Impossibility** proves you cannot deterministically distinguish crashed from slow nodes in asynchronous systems; timeouts are an oracle, not a proof.
- **TCP RTO** is dynamic (RFC 6298), starting at 1 second and adapting based on measured round-trip time. But application timeouts often fire before TCP's retries exhaust.
- **End-to-end argument** (Saltzer et al., 1984): Correctness guarantees must be at the application layer; lower layers provide optimization only.
- Real incidents (AWS Kinesis outage, Cloudflare global outage, Google Cloud VMware Engine datacenter outage) show cascading failures from timeout assumptions, misconfigured metadata, and infrastructure failures a client can't distinguish from a network partition.

### 6. Common Interview Questions (with Crisp Answers)

**Q: A user clicks "Buy Now," your system times out, and they try again. How do you prevent double-charging?**
A: Use idempotency keys. Client sends a UUID with the payment request; the server checks if that UUID was already processed and replays the cached result if it was. This makes the operation idempotent—retrying the same request returns the same outcome without duplicate side effects.

**Q: Why can't you just use TCP and trust the network is reliable?**
A: TCP provides reliability *at the host-to-host layer*, but applications run on top of TCP. Corruption can occur in application code or caches after TCP has verified the packet. Moreover, application timeouts often fire before TCP's retransmission attempts exhaust, creating a reliability gap. The end-to-end argument proves you must implement application-level correctness guarantees.

**Q: What happens to a leader if your cluster of five nodes partitions into [A] and [B, C, D, E]?**
A: With quorum-based consensus, node A (alone) cannot reach a quorum of 3 nodes, so its leader immediately steps down. Only the partition with [B, C, D, E] (quorum achieved) can commit new writes. When the partition heals, only one authoritative state exists, preventing split-brain.

**Q: Jitter broke our retry logic. What do we do?**
A: Jitter means latency varies unpredictably (10 ms to 300 ms). Retry timeouts tuned for stable latency fail. Solutions: (a) measure P99 latency, not average, and set timeouts well above it; (b) use adaptive timeouts (like TCP's RTO estimation) instead of fixed values; (c) add randomized backoff (exponential + jitter) to avoid thundering herd.

**Q: We saw split-brain in our database after a partition. How do we prevent it?**
A: Use quorum consensus: leaders can only commit if they have acknowledgment from a majority of nodes. If partitioned, the smaller group's leader steps down (cannot reach quorum). Also use fencing tokens: each leader gets a monotonically-increasing token; a stale leader's commands (with old tokens) are rejected even after partition healing.

**Q: Why is it hard to detect if a node crashed or just got slow?**
A: FLP Impossibility proves that in asynchronous systems, no algorithm can deterministically distinguish crashed nodes from slow nodes before a timeout fires. You can only set a timeout and assume: "if I don't hear from you in T seconds, you're gone." If T is too short, you wrongly suspect live nodes; too long, you wait forever to detect dead ones. It's a tuning problem, not a solvable problem.

**Q: How long should our timeout be?**
A: Measure P99 (or P99.9 for critical systems) latency under realistic load. Set your timeout 2–3× that value to account for tail latency variation. Start conservative, then tighten gradually as you gather data. Monitor false positives (retries triggered on healthy systems) and adjust if they exceed ~0.1–1% of requests.

**Q: What's exponential backoff and why does it matter?**
A: Each failed retry waits longer than the last — 1s, then 2s, then 4s, doubling each time — giving an overloaded system room to recover. Without backoff, a retry loop hammers the already-struggling server and prolongs the outage. Add jitter (random delay, e.g. ±0.5s around each wait) so clients don't all retry at the exact same moment and cause a thundering herd.

**Q: How do you implement idempotency keys atomically?**
A: In a transaction, first check if the key exists (fetch from dedup table). If yes, return the cached result. If no, perform the operation (debit account, create order, etc.) and insert the key + result into the dedup table. Commit atomically. Never separate the check from the insert; race conditions will cause duplicates. For long-lived keys, implement garbage collection (archive keys older than N days) to manage storage growth.

### 7. One-Page Cheat Sheet

**Network Failure Modes (Always Plan for These)**

| Failure | Cause | Impact | Mitigation |
|---------|-------|--------|-----------|
| Packet loss | Congestion, hardware faults, firmware bugs | Dropped messages, lost writes | TCP retransmit, app-level retries |
| Latency (high) | Distance, congestion, routing delays | Slow responses, timeout false positives | Measure P99, tune timeouts above it |
| Jitter | Variable latency, packet prioritization | Retries fail under variable latency | Adaptive timeouts, measure percentiles |
| Partial failure | One or few nodes crash; rest alive | Ambiguous state, hard to detect | Heartbeats + quorum, not just timeout |
| Partition (split-brain) | Network segment splits cluster | Two leaders, divergent state, data loss | Quorum consensus + fencing tokens |

**Timeout Ambiguity Decision Tree**

```
Network timeout fires
  ├─ Server crashed before processing?      → SAFE TO RETRY (if idempotent)
  ├─ Server processed, lost response?       → DO NOT RETRY (risk duplicate)
  └─ Server is slow?                        → UNKNOWN (need longer timeout or adaptive)
```

**Idempotency Implementation Checklist**

- [ ] Client generates UUID (idempotency key).
- [ ] Server stores key + result atomically in transaction.
- [ ] On retry with same key, return cached result (no duplicate execution).
- [ ] Implement garbage collection (archive/delete old keys).
- [ ] Verify atomicity: check + execute + insert must not interleave.
- [ ] Test: verify that retrying 3× with same key produces same result.

**Quorum Rule (Prevents Split-Brain)**

- N nodes total.
- Quorum = N/2 + 1 (majority).
- Leader can commit only with quorum acknowledgment.
- If leader loses quorum (partition), it steps down.
- **Result**: Impossible for two disjoint majorities to both claim authority.

**Fencing Tokens (Prevents Zombie Leaders)**

- Each leader gets monotonically-increasing token (epoch number).
- Token issued when leader elected; unique per leadership change.
- Before critical operation, leader includes token.
- Stale leader's operations (with old token) rejected by nodes.
- **Result**: Partition heals without data corruption from stale leader.

**TCP RTO (RFC 6298) Formula**

```
SRTT = smoothed round-trip time (exponential weighted average)
RTTVAR = round-trip time variance
RTO = SRTT + 4 × RTTVAR
(minimum RTO = 1 second, exponential backoff on timeout)
```

**Exponential Backoff + Jitter**

```
Attempt 1: immediate
Attempt 2: wait 1s + jitter (e.g., ±0.1s), then retry
Attempt 3: wait 2s + jitter, then retry
Attempt 4: wait 4s + jitter, then retry
...
(Cap at reasonable max, e.g., 60s; give up after N attempts)
```

**Real-World Incidents at a Glance**

| Incident | Root Cause | Duration | Lesson |
|----------|-----------|----------|--------|
| [AWS Kinesis (Jul 2024)](https://aws.amazon.com/message/073024/) | Cell mgmt bug under unusual workload | 7 hours | Cascading failures from broken assumptions |
| [Cloudflare (Nov 2025)](https://blog.cloudflare.com/18-november-2025-outage/) | Oversized config file, memory panic | 6 hours | Async replication without upstream validation |
| [Google Cloud VMware Engine (Jul 2026)](https://status.cloud.google.com/incidents/3BvH3LVGcupoYqV6F4Nw) | Power failure → cooling failure in one datacenter (europe-west4-a) | ~12.5 hours | Infrastructure failures look identical to a network partition from the client's side — plan failover the same way regardless of root cause |

### 8. Revision Exercises

**Exercise 1: Timeout Ambiguity**
Your customer calls your support team and says, "I pressed the 'Order' button twice and got charged twice." Your system times out after 10 seconds. Was the double charge definitely caused by your code retrying? Why or why not?

*Answer*: No. Timeout ambiguity means you cannot know what happened. The customer may have clicked twice manually; the server may have lost the response (causing the client to show an error even though the order was processed once); or the server may have genuinely crashed before processing, and the retried request created a second order. To prevent double-charging, implement idempotency keys, not just retry logic. The double charge could be caused by you retrying a non-idempotent operation, but it's not the only possible cause.

---

**Exercise 2: Quorum Consensus**
You have a cluster of 7 nodes running Raft consensus. A network partition splits the cluster into [Node A] (alone) and [Nodes B, C, D, E, F, G] (six nodes together). If quorum is 4 nodes (7/2 + 1), what happens?

*Answer*: Node A (alone) cannot reach quorum and its leader steps down immediately. The partition [B, C, D, E, F, G] has six nodes, which exceeds the quorum of 4, so that partition's leader remains active and can commit writes. When the partition heals, only one authoritative log exists (from the B-G partition), preventing split-brain.

---

**Exercise 3: Idempotency Implementation**
You're building a payment service. Your idempotency key storage crashes and you lose all dedup records from the past hour. A customer retries a payment with the same UUID 30 minutes later (the original succeeded, response was lost). What happens, and how do you prevent it?

*Answer*: Without the dedup record, the server treats the retry as a new request and charges the customer a second time. To prevent this, store idempotency keys in a **durable, replicated system** (not ephemeral in-memory caches). Use your primary database or a replicated cache (Redis with replication). Alternatively, implement a longer retention window (e.g., 24 hours) and regularly archive old keys to ensure dedup records don't get lost to crashes. The cost of storage is negligible compared to the cost of a duplicate charge.

---

**Exercise 4: Jitter vs. Consistent Latency**
Your monitoring shows average latency is 50 ms, and P95 is 100 ms. But P99 is 500 ms (jitter). Your timeout is set to 200 ms. Why does your system perform well in some traffic patterns and fail in others?

*Answer*: When traffic is light, most requests land in the 50–100 ms range, and your 200 ms timeout works fine. But during traffic spikes, jitter increases; requests landing at P99 (500 ms) exceed your timeout, triggering false positive retries. Your 200 ms timeout is tuned for the median/P95, not the tail. Solution: measure P99 latency under realistic peak load and set your timeout at least 2–3× P99 (e.g., 1200 ms in this case).

---

**Exercise 5: Fencing Tokens**
After a network partition heals, the old leader L (with token=5) becomes reachable again. It has a queued write operation it was holding and now tries to execute it. The new leader L' (token=6) is active. What prevents L's stale operation from corrupting data?

*Answer*: When L tries to execute its write, it includes its token=5. Other nodes check: "Is token=5 still the current leader token?" The answer is no; token=6 is active. Nodes reject L's operation. Without fencing tokens, L could have succeeded in corrupting data during the healing period, creating inconsistency.

---

**Exercise 6: TCP Retransmission vs. Application Timeout**
Your application sets an HTTP timeout of 30 seconds. TCP's RTO is 5 seconds. After 30 seconds with no response, does TCP keep retrying, or does it give up?

*Answer*: TCP keeps retrying (it hasn't exhausted its retransmission attempts after only ~30 seconds of elapsed time). But your application timeout fires and fails the request, so the application never sees TCP's eventual success (if it comes). This is a **timeout mismatch**: application-layer and transport-layer timeouts are not coordinated. Solution: either (a) align them (set HTTP timeout to at least 2× TCP's total retry budget), or (b) use exponential backoff at the application layer and rely on TCP for intra-connection reliability only.

---

**Total Word Count: ~3,460 words** | **Image Markers: 2** | **Citations: 10 verified**
