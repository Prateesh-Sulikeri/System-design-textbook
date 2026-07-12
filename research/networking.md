---
title: The Network Is Not Reliable
topic: networking
generated_by: researcher
model: claude-haiku
stage: research
status: complete
created: 2026-07-12
---

# Summary

The fundamental premise of system design is that computer networks cannot guarantee reliability at the transport layer. This research covers the core theoretical arguments (the end-to-end argument, the eight fallacies of distributed computing) that justify why systems must implement their own reliability mechanisms rather than trusting the network. Understanding TCP's actual guarantees, the ambiguity of timeouts and "no response," the distinction between network partitions and node failures, and real-world failure modes (DNS, packet loss, jitter, cascading outages) is essential for building robust distributed systems.

# Key Concepts

- **End-to-End Argument**: Why reliability implemented at low layers of a network is redundant and insufficient; the application layer must verify correctness regardless
- **Transport Layer Guarantees**: What TCP actually provides (ordered, reliable, in-order delivery) vs. what it does not (bounded latency, delivery under partition, security)
- **Eight Fallacies of Distributed Computing**: The core incorrect assumptions programmers make about networks, latency, bandwidth, security, topology, administration, cost, and homogeneity
- **Network Partitions**: Nodes unable to communicate with each other; distinct from crash failures; requires quorum-based consensus and split-brain prevention
- **Byzantine Failures**: Arbitrary node misbehavior (sending corrupted data to different peers); requires different fault-tolerance strategies (BFT) than crash failures
- **Timeout Ambiguity**: The fundamental impossibility of distinguishing "slow node" from "crashed node" without bounded latency guarantees (FLP impossibility)
- **Retransmission and RTO**: TCP's exponential backoff mechanism (RFC 6298); Jacobson/Karels algorithm for computing dynamic retry timeouts
- **DNS Failure Modes**: SERVFAIL, timeouts, stale data, partial outages; TTL tradeoffs between cache efficiency and change propagation
- **Packet Loss and Jitter**: Measurable in real networks (even cloud: typically <0.1%, but 1-2% under load); causes cascade effects in distributed systems
- **Latency Distribution**: Modern hardware latencies from nanoseconds (L1 cache) to milliseconds (network RTT); asymmetric improvements over time
- **Split-Brain and Fencing**: How systems prevent conflicting decisions when networks partition; quorum requirements and monotonic identifiers
- **Ambiguity of "No Response"**: A missing response can mean: node crashed, network lost packet, node slow, response lost in transit — application cannot distinguish without external oracle

# Important Facts

## End-to-End Argument (1984)

- Seminal paper: [Saltzer, Reed, and Clark, "End-to-End Arguments in System Design" (1984)](https://web.mit.edu/saltzer/www/publications/endtoend/endtoend.pdf)
- Core principle: Functions placed at low network layers may be redundant because end applications must verify correctness anyway
- Specific example: File transfer reliability cannot be guaranteed by lower-layer error checking alone; the receiver must verify the complete file
- Implication: Pushing reliability into lower layers is expensive and does not eliminate the need for application-level checks

## Eight Fallacies of Distributed Computing

- Original formulation: [Deutsch, Gosling, and others at Sun Microsystems](https://en.wikipedia.org/wiki/Fallacies_of_distributed_computing)
- L. Peter Deutsch developed the initial seven fallacies in 1994, incorporating earlier work by Bill Joy and Dave Lyon
- James Gosling added the eighth fallacy around 1997
- The eight fallacies:
  1. The network is reliable
  2. Latency is zero
  3. Bandwidth is infinite
  4. The network is secure
  5. Topology doesn't change
  6. There is one administrator
  7. Transport cost is zero
  8. The network is homogeneous

## TCP Guarantees and Limitations

- **Reliable Delivery**: [RFC 793](https://www.ietf.org/rfc/rfc793.txt) specifies that TCP provides "reliable process-to-process communication service"
- **Ordered Delivery**: Data arrives in the same sequence sent; receiver reassembles using sequence numbers even if packets arrive out of order
- **NO Latency Guarantee**: TCP makes no promise on how long delivery takes; retransmission timeouts can extend arbitrarily on congested networks
- **NO Partition Guarantee**: During network partition, TCP cannot distinguish crashed receiver from temporarily unreachable one
- **Acknowledgment Semantics**: [RFC 793](https://www.ietf.org/rfc/rfc793.txt) clarifies: "An acknowledgment by TCP does not guarantee that the data has been delivered to the end user, but only that the receiving TCP has taken the responsibility to do so"
- **Mechanism**: Sequence numbers on each octet, retransmission queue, dynamic timeout calculation

## TCP Retransmission and RTO

- **RFC 6298**: [Computing TCP's Retransmission Timer](https://datatracker.ietf.org/doc/html/rfc6298) specifies the standard algorithm
- **Jacobson/Karels Algorithm**: Timeout = EstRTT + 4×EstDeviation; introduced in 1988 to handle variable network conditions
- **SRTT and RTTVAR**: Smoothed round-trip time and RTT variation maintained in TCP stack; exponential smoothing with α=1/8, β=1/4
- **Exponential Backoff**: After timeout, RTO is doubled; this alleviates network congestion during retransmission storms
- **Initial RTO**: 1 second minimum; no RTT measurement available on new connections
- **Karn's Algorithm**: Do not sample RTT from retransmitted segments (ambiguous whether ACK acknowledges first or second attempt)
- **Spurious Timeouts**: In wireless/variable-latency networks, timeout can fire prematurely while packet is merely delayed, not lost

## Timeout Ambiguity and FLP Impossibility

- **The Fundamental Problem**: When a sender receives no response, it cannot distinguish whether the receiver crashed, the network dropped the packet, the receiver is slow, or the response was lost
- **FLP Impossibility Result**: [Fischer, Lynch, Paterson (1985)](https://www.the-paper-trail.org/post/2008-08-13-a-brief-tour-of-flp-impossibility/) proved that no deterministic consensus protocol can guarantee agreement in an asynchronous system with even one crash failure
- **Core Issue**: Asynchronous systems have no upper bound on message delivery time; timeouts must be guessed, and cannot reliably detect crashes
- **Practical Implication**: Systems assume partial synchrony (bounded latency with occasional unbounded delays) or use probabilistic methods; pure asynchrony requires weaker guarantees
- **Timeout Configuration Dilemma**: Short timeouts (fast failover) risk false positives in GC pauses or network congestion; long timeouts extend recovery after real crashes

## Network Partitions vs. Node Failures

- **Crash Failure**: A node abruptly terminates; peers can eventually detect via repeated failed attempts (if using heartbeat)
- **Network Partition**: Nodes in the system cannot reliably communicate; from each side's perspective, the other side has gone silent and is indistinguishable from a crash
- **Byzantine Failure**: A node behaves arbitrarily—sending conflicting messages to different peers, corrupting data
- **Split-Brain**: When partition occurs, both isolated components may independently elect leaders and accept writes, creating inconsistency
- **Quorum Requirement**: Systems like Raft require majority (quorum) agreement before accepting writes to prevent split-brain
- **Fencing Tokens**: Monotonically increasing identifiers issued to leaders; rejecting requests from stale leaders after partition
- **Byzantine Fault Tolerance**: Requires 3f+1 nodes to tolerate f Byzantine faults (higher message complexity: O(n²) per round vs. O(n) for crash-fault-tolerant)

## Latency Numbers (Modern Hardware)

- **Reference**: [Colin Scott's interactive latency visualization](https://colin-scott.github.io/personal_website/research/interactive_latency.html) (based on Jeff Dean's "Latency Numbers Every Programmer Should Know")
- **Updated versions**: [martinkalema.github.io/latency-numbers/](https://martinkalema.github.io/latency-numbers/) (2025 update); [samwho.dev/numbers/](https://samwho.dev/numbers/)
- **L1 Cache Reference**: ~3 CPU cycles (~1 ns on 3GHz CPU)
- **Branch Mispredict**: ~10 CPU cycles
- **L2 Cache Reference**: ~13 CPU cycles
- **Mutex Lock/Unlock**: ~50 CPU cycles
- **Main Memory Reference**: ~100 ns
- **Read 1 MB Sequentially from Memory**: depends on bus bandwidth; typically microseconds
- **SSD Random Read**: variable, declining over time; microseconds to milliseconds
- **Disk Seek**: milliseconds; improves slowly
- **Packet Round-Trip Within Datacenter**: ~500 microseconds (0.5 ms)
- **Send 2 KB Over Commodity Network**: tens of microseconds
- **Packet Round-Trip CA to Netherlands**: ~150 milliseconds
- **Context Switch**: microseconds to milliseconds depending on architecture
- **Performance Imbalance**: CPU speed plateaued at ~3 GHz (2005); storage and network speeds improved at different rates; modern systems are increasingly I/O and network bound

## DNS Basics and Failure Modes

- **DNS Architecture**: Recursive resolver (caches answers) and authoritative servers (publish records); separation prevents circular dependencies
- **Caching and TTL**: Recursive resolver caches records; TTL countdown starts when record is cached, not when client queries it
- **TTL Tradeoff**: Short TTLs enable faster change propagation but increase resolver query load; long TTLs improve performance but slow DNS updates
- **Four Primary Failure Modes**:
  1. **SERVFAIL**: Generic error when server cannot complete query (DNSSEC validation failure, resolver overload, connectivity issue)
  2. **Timeouts**: No response within configured wait period; caused by packet loss, unreachable servers, resolver overload, MTU/fragmentation
  3. **Stale Data**: Expired records served beyond TTL; occurs with excessive TTL values or resolvers intentionally serving stale data during outages
  4. **Partial Outages**: Resolution succeeds in some regions/for some clients but fails in others; caused by anycast routing inconsistencies, zone data mismatches, IPv4/IPv6 mismatches
- **Negative Caching**: Caching of NXDOMAIN (non-existent domain) results; can extend outages if TTL is misconfigured during recovery
- **Root Cause Complexity**: Visible errors like SERVFAIL or timeout hide problems along distributed chain (clients, recursive resolvers, authoritative servers, networks)

## Packet Loss and Jitter

- **Packet Loss in Cloud**: Typically <0.1% in well-provisioned cloud networks; can reach 1-2% under high load or on-premise networks
- **Impact**: Even modest packet loss degrades performance; enterprise communications with >1-2% sustained packet loss becomes unusable for real-time services
- **Jitter Definition**: Variation in delay/timing of message delivery between nodes; measure of inconsistency in packet arrival times
- **Causes**: Network congestion, varying processing loads, differences in network speeds, link quality variations
- **Real-Time Communications**: For voice/video, jitter of 30 ms or less is acceptable
- **Testing Network Impairments**: Linux `tc netem` (network emulator) allows synthetic injection of latency, packet loss, jitter, corruption for testing
- **Impact on Distributed Systems**: Transient packet loss manifests as increased latency (TCP retransmission); can trigger timeouts and false crash detection

## Real-World Outages Demonstrating Network Unreliability

### Cloudflare Incident, August 21, 2025
- **Cause**: Single customer traffic surge from AWS us-east-1 overwhelmed direct peering links between Cloudflare and AWS
- **Duration**: 16:27 UTC to 20:18 UTC (~4 hours)
- **Symptoms**: High latency, packet loss, connection failures for customers with origins in us-east-1
- **Contributing Factors**: Pre-existing half-capacity failure on direct peering link; AWS attempted mitigation via BGP route withdrawal, rerouting to already-near-capacity backup links
- **Lesson**: Customer isolation, capacity planning, and detecting asymmetric link failures critical
- **Source**: [Cloudflare Incident Blog Post, August 21, 2025](https://blog.cloudflare.com/cloudflare-incident-on-august-21-2025/)

### AWS US-EAST-1 Outage, October 20, 2025
- **Cause**: DNS resolution failure in us-east-1 region; race condition in DynamoDB's DNS management system
- **Duration**: 14-15 hours (starting October 20, 2025)
- **Impact**: Snapchat (~3 million outage reports), WhatsApp, DoorDash, Disney+, McDonald's App affected
- **Cascading Effect**: DNS failure cascaded into failures across dozens of AWS services
- **Trigger**: Latent race condition surfaced by automation updates
- **Lesson**: DNS is critical infrastructure; race conditions in DNS management can cause enterprise-wide outages
- **Source**: Multiple sources including AWS incident analysis and third-party incident tracking

### Google Cloud / Cloudflare Outage, June 12, 2025
- **Cause**: Google Cloud Service Control API overload and dependency issue; faulty automated API quota update
- **Duration**: Multi-hour outage
- **Impact**: Affected apps like Spotify, Discord, Cloudflare services
- **Trigger**: Invalid automated quota update to API management system
- **Lesson**: Automated configuration changes can cause cascading failures; strong testing required for quota and rate-limiting changes
- **Source**: TechTarget and incident tracking sites

# Interesting Implementation Details

## Sequence Numbers and Retransmission Ambiguity

- TCP uses 32-bit sequence numbers; wrapping occurs over time; Karn's algorithm addresses the fundamental problem of ambiguity when retransmitting
- When a retransmitted packet's ACK arrives, the sender cannot tell if it acknowledges the first transmission or the retransmission
- Solution: Do not sample RTT from retransmitted packets; rely on other measurements to update timeout
- This ambiguity is why spurious timeouts (premature retransmission on slow but not-failed links) are hard to detect without separate mechanisms like TCP DSACK (Duplicate Selective Acknowledgement)

## Anycast Routing and DNS Partial Outages

- DNS root servers and major resolvers use anycast: same IP address announced from multiple locations, traffic routed to nearest point
- Partial outages occur when anycast routing inconsistencies route some clients to overloaded servers while others reach healthy ones
- IPv4/IPv6 dual-stack mismatches: if IPv4 responds with SERVFAIL but IPv6 is unreachable, clients may see timeouts instead of clear errors

## Network Congestion and Cascading Failures

- Cloudflare August 2025 incident shows how single-customer traffic surge cascades: saturates peering links, triggers BGP route changes, overloads backup paths, creates packet loss that triggers TCP retransmissions (adding more load)
- In-band signaling: When links are congested, TCP retransmission traffic competes with original traffic, worsening congestion (congestion collapse)
- Out-of-band recovery: Requires either customer isolation, capacity upgrades, or explicit congestion control (ECN, CONGA)

## DynamoDB DNS Race Condition (AWS October 20)

- DNS management in large systems can have race conditions when:
  - Multiple automation processes update DNS records
  - Record updates not properly serialized
  - Latent conditions only trigger under certain load patterns
- Single DNS failure cascades: services using hardcoded DNS names for internal endpoints cannot reach those endpoints
- Recovery requires either: restoring correct DNS records, or applications falling back to alternate resolution methods

## Split-Brain Prevention in Raft and Consensus

- Raft uses term numbers (monotonically increasing epochs) to prevent stale leaders from overwriting new leaders' decisions
- Fencing tokens (lease-based leadership): leader obtains a time-bounded token; older tokens rejected even if network heals and old leader reappears
- Majority quorum: leader can only commit writes if it reaches majority of nodes; isolates partitions with minority cannot accept writes
- Watch mode: clients can detect stale reads by verifying leader is still in majority

# Further Investigation

- **Actual network conditions in production**: Specific numbers on packet loss, jitter, and latency variations in real cloud infrastructure (Netflix, AWS, Google Cloud, Cloudflare internal data)
- **TCP_NODELAY and application-level batching**: How disabling Nagle's algorithm interacts with application buffering and latency
- **BBR congestion control vs. Cubic**: Differences in latency and throughput in modern networks with bufferbloat
- **QUIC and UDP-based transport**: Whether QUIC's connection-less design better handles packet loss and mobility; 0-RTT implications for idempotency
- **Observability of timeouts**: How to instrument timeout configuration to detect spurious retransmissions in production
- **Geographically distributed DNS**: Detailed analysis of consistency issues when serving different DNS records to different regions (eventual consistency trade-offs)
- **Hardware failures masquerading as network issues**: Distinction between actual network partition, NIC failure, switch failure, fiber cut, and detection mechanisms
- **Probabilistic failure detection**: Gossip-based and other probabilistic methods for detecting crashes faster than TCP timeout windows

# Sources

- https://web.mit.edu/saltzer/www/publications/endtoend/endtoend.pdf
- https://en.wikipedia.org/wiki/Fallacies_of_distributed_computing
- https://www.ietf.org/rfc/rfc793.txt
- https://datatracker.ietf.org/doc/html/rfc6298
- https://www.rfc-editor.org/rfc/rfc6298.html
- https://colin-scott.github.io/personal_website/research/interactive_latency.html
- https://martinkalema.github.io/latency-numbers/
- https://samwho.dev/numbers/
- https://www.scoutdns.com/library/common-dns-failure-modes-and-what-they-look-like/
- https://www.dnsstuff.com/jitter-packet-loss-and-latency-in-network-performance
- https://blog.cloudflare.com/cloudflare-incident-on-august-21-2025/
- https://www.the-paper-trail.org/post/2008-08-13-a-brief-tour-of-flp-impossibility/
- https://aphyr.com/posts/281-jepsen-on-the-perils-of-network-partitions
- https://hosseinnejati.medium.com/network-partitions-what-actually-happens-when-the-network-fails-b80e0a293281
- https://distributedsystemauthority.com/distributed-system-failures
- https://itnext.io/byzantine-failures-in-distributed-systems-af389271045c
- https://jumpcloud.com/it-index/what-is-the-three-way-handshake
- https://developer.mozilla.org/en-US/docs/Glossary/TCP_handshake
- https://medium.com/@bhatiadivyansh2001/impossibility-results-in-distributed-systems-24b43a533298
