## Chapter 1: The Network Is Not Reliable

### Learning Objectives

By the end of this chapter, you will be able to:

- Explain why the "end-to-end argument" means application code must implement reliability, not rely on the network layer to provide it.
- Distinguish between network partitions, crash failures, and Byzantine failures—and understand why each requires different architectural responses.
- Explain the timeout ambiguity problem: why receiving "no response" does not tell you whether the remote node crashed, the network dropped your packet, or the node is merely slow.
- Analyze real production incidents (Cloudflare, AWS, Google Cloud) and identify the root causes—not "the network failed," but specific failure modes (DNS race conditions, anycast routing inconsistency, traffic surge on peering links).
- Design timeout policies, retry logic, and backoff strategies that work in partial-failure scenarios, with concrete numbers and trade-off analysis.
- Evaluate trade-offs between fast failure detection (high false-positive rate) and slow but accurate detection.

### Prerequisites

This is Chapter 1, so no prior chapters are assumed. However, readers should have basic familiarity with:

- TCP/IP fundamentals: packets, ports, connection setup.
- The concept of distributed systems (multiple machines communicating over a network).
- Basic understanding of APIs and client-server architectures.

---

### 1. Historical Background

Computer networks have never been reliable. From the very first packet switched networks in the 1960s, researchers observed that message delivery is fundamentally probabilistic—packets get lost, delayed, duplicated, or reordered. Yet for decades, systems designers hoped that reliability could be "solved" at lower layers, so applications could simply assume a perfect, instantaneous network.

This assumption crystallized into what researchers later called the "fallacies of distributed computing." [L. Peter Deutsch and James Gosling at Sun Microsystems](https://en.wikipedia.org/wiki/Fallacies_of_distributed_computing) codified eight incorrect assumptions in 1994-1997 that junior engineers still make today. The first three are about networks: that the network is reliable, latency is zero, and bandwidth is infinite.

The seminal challenge to this thinking came from [Saltzer, Reed, and Clark's 1984 paper, "End-to-End Arguments in System Design"](https://web.mit.edu/saltzer/www/publications/endtoend/endtoend.pdf). They argued that reliability implemented in lower network layers—error-correcting codes, retransmission at the link layer—is not just expensive; it is *insufficient*. Even if TCP guarantees that your packet arrives at the kernel buffer of the remote machine, the application might crash before reading it, the data might get corrupted in memory, or the process might hang forever. The receiver must still verify correctness. Therefore, pushing reliability into lower layers is wasted effort. Applications must implement their own end-to-end checks.

This principle upended systems thinking. It meant that TCP's reliability guarantees are a convenience for application programmers, not a law of nature. TCP prevents some of the problems (packet loss, reordering), but it creates a false sense of safety. Networks can partition. Nodes can fail. Timeouts can be wrong. And systems must account for all of it.

!!! insight "The End-to-End Argument"
    Lower-layer reliability is necessary but never sufficient. An application must always verify its own correctness, regardless of what TCP promises. This is the foundation of fault-tolerant design.

---

### 2. Motivation: The Problem This Solves

Imagine you send a request to a remote microservice and wait for a response. The code looks simple:

```go
client := &http.Client{Timeout: 5 * time.Second}
resp, err := client.Get("http://payment-service/charge")
```

```java
HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("http://payment-service/charge"))
        .timeout(Duration.ofSeconds(5))
        .build();
HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
```

But "5 seconds" masks dozens of failure modes. Here are the scenarios your timeout must handle:

1. **The remote service crashes** mid-request → it will never respond.
2. **The network drops your packet** → the remote never receives it.
3. **The remote service receives your request** but crashes before responding → you see no response, just like scenario 1.
4. **The remote service processes your request** but the response packet gets lost → you see no response again.
5. **The remote service is slow** (full garbage collection pause, disk I/O bottleneck) → it hasn't processed your request yet after 2 seconds.
6. **The network is congested** → your packet takes 6 seconds to arrive, but you gave it 5.
7. **The route changes mid-connection** (BGP update), momentarily breaking connectivity → packets are dropped briefly.
8. **Your timeout fires while the packet is in flight** → you retry, and now you have two requests in the network, both competing for the same slow service.

All eight scenarios look identical to the client: you sent a request, you got no response before the timeout. But the remedies are completely different. If the service crashed (scenario 1), retrying is correct. If the service processed your request and crashed before sending the response (scenario 3), retrying causes duplicate work and corruption. If the network is congested (scenario 6), retrying makes the congestion worse.

Without perfect information about what actually happened, your system must make a guess. And guesses under uncertainty can cause cascading failures.

!!! mistake "Treating All Timeouts the Same"
    A timeout does not tell you *why* you got no response. Retrying blindly in some cases (slow network) is good; in others (service already processed the request), it causes corruption. You need idempotency keys, deduplication, or acknowledgment-based protocols to handle this safely.

The problem is not just theoretical. Every major cloud infrastructure has had outages caused by wrong timeout assumptions:

- [Cloudflare's August 21, 2025 incident](https://blog.cloudflare.com/cloudflare-incident-on-august-21-2025/): A single customer's traffic surge exhausted peering link capacity, causing packet loss and cascading timeouts, which triggered TCP retransmissions, which added more load, which caused more packet loss. The timeout settings made the collapse worse, not better.
- [AWS US-EAST-1, October 19–20, 2025](https://aws.amazon.com/message/101925/): A race condition between two DNS automation components managing DynamoDB's regional endpoint deleted every IP address for that endpoint, leaving an empty DNS record (not "stale" data — the record went blank). Services failed to connect, triggering timeouts that cascaded into a multi-service outage in us-east-1 affecting EC2 instance launches, Lambda, ECS/EKS/Fargate, and Network Load Balancer provisioning, among others. <!-- PROOFREADER FLAG: the original draft attributed this to "an AWS Oct 20 2025 outage analysis on Medium" per the writer's citation list, but no such link actually appears in this chapter's text, and I found none to verify. I've instead cited AWS's own official post-event summary (verified via WebFetch this session) and corrected the DNS-mechanism description to match it (records were deleted/emptied, not merely "stale or invalid"). I removed the specific claim that this affected "Snapchat (~3M users), WhatsApp, DoorDash, and Disney+" — that attribution is widely reported in the press but does not appear anywhere in AWS's own report, and I could not independently verify the user-count figure in this session. If those specifics are wanted, they need a citation to a verified third-party report (news outlet), not to AWS's own summary. -->
- [Google Cloud, June 12, 2025](https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW): A policy update pushed corrupted (blank-field) data into Service Control, Google's API management layer; when Service Control processed the blank fields it hit an unhandled null-pointer exception and crashed both regionally and globally, so the API layer began rejecting valid requests. Clients interpreted the resulting errors as failures/timeouts and retried, and the retry volume prolonged recovery in some regions for hours. <!-- PROOFREADER FLAG: this incident is real and I verified the root-cause description against Google Cloud's own incident report (status.cloud.google.com), but the writer's original text attributed it to "Google Cloud / Cloudflare June 2025" as a joint incident and did not include a citation. I found no evidence this was a joint Google Cloud/Cloudflare incident — it was a Google Cloud Service Control outage that also affected some of Cloudflare's dependencies on GCP, which is a different claim. A human should confirm the Cloudflare connection before publishing; I did not have a verified source for that specific detail. -->
Each incident had the same pattern: a legitimate system failure (network, DNS, or configuration), combined with incorrect timeout and retry strategies, amplified the blast radius.

```mermaid
sequenceDiagram
    participant Client
    participant Network
    participant Server
    
    Client->>Network: Send request
    Note over Network: Packet lost?
    Network-->>Server: Request (maybe)
    
    alt Request received
        Server->>Server: Process
        Server->>Network: Send response
        Note over Network: Response lost?
        Network-->>Client: Response (maybe)
        Client->>Client: Success
    else Timeout fires
        Note over Client: 8 Possibilities:<br/>1. Server crashed before receiving<br/>2. Request lost<br/>3. Server slow<br/>4. Server processed, crashed before sending<br/>5. Server processed, response lost<br/>6. Response corrupted<br/>7. Network partitioned<br/>8. Timeout too short
        Client->>Client: Retry? But which?
    end
```

*Figure: Timeout ambiguity — client cannot distinguish between 8+ failure modes*

---

### 3. Core Theory

#### The End-to-End Argument in Formal Terms

An application implements a distributed protocol between client and server. Let's denote the protocol as a sequence of invariants that must hold:

- **I1**: Client sends request with sequence number S.
- **I2**: Server receives request with sequence number S.
- **I3**: Server processes request and increments its state.
- **I4**: Server sends response with the same sequence number S.
- **I5**: Client receives response with sequence number S.

Now, TCP ensures that if the connection succeeds, messages are not reordered (I4→I5 ordering), not duplicated, and not corrupted. But TCP cannot guarantee I1 actually reaches the server (network partition), cannot guarantee I3 completes (server crash), and cannot guarantee I4 gets sent (server crash after I3).

The application must verify all five invariants. A typical pattern:

- Use sequence numbers or idempotency keys (request UUID).
- Upon timeout, log the request with its ID.
- On retry, check if the ID was already processed (deduplication).
- On response, verify the sequence number or ID matches the request.

This is the end-to-end argument: TCP handles the wire-level reliability; your code handles the application-level correctness.

#### The Eight Fallacies of Distributed Computing

These fallacies are mental traps that lead to wrong architecture:

1. **The network is reliable** → Actually: packets get lost, reordered, delayed, duplicated, and corrupted. Rate: typically <0.1% in well-provisioned clouds, 1-2% in wireless or congested networks.

2. **Latency is zero** → Actually: packet round-trip within a datacenter is ~500 microseconds; cross-continent is ~150 milliseconds. Over millions of requests, latency compounds.

3. **Bandwidth is infinite** → Actually: saturating a 10 Gbps link with millions of requests will cause congestion, packet loss, and timeouts.

4. **The network is secure** → Actually: unencrypted traffic can be snooped; TCP lacks authentication, allowing man-in-the-middle attacks.

5. **Topology doesn't change** → Actually: datacenter hardware fails, routes change via BGP updates, new regions are added, and services migrate.

6. **There is one administrator** → Actually: many teams own different parts of the network (ISP, datacenter operator, your company's network team, application team).

7. **Transport cost is zero** → Actually: bandwidth costs money; every byte sent across regions or the internet costs dollars. Efficiency matters.

8. **The network is homogeneous** → Actually: latency between two cloud regions varies 10-100x depending on geography; packet loss patterns are different per link.

All eight are true assumptions in single-machine programs. All eight are false in distributed systems. Violating even one will cause production outages.

#### Crash Failures vs. Network Partitions vs. Byzantine Failures

```mermaid
graph TD
    Root["Failure Types in<br/>Distributed Systems"]
    Root -->|Crash| A["Node stops<br/>responding"]
    Root -->|Partition| B["Nodes isolated<br/>from each other"]
    Root -->|Byzantine| C["Node sends<br/>contradictory<br/>messages"]
    
    A --> A1["Solution:<br/>Replication"]
    B --> B1["Solution:<br/>Quorum<br/>Consensus"]
    C --> C1["Solution:<br/>Byzantine<br/>Fault<br/>Tolerance"]
```

*Figure: Three failure types and their mitigation strategies*

These are the three classes of failures in distributed systems:

**Crash Failure**: A node stops responding entirely. Example: server process dies, hardware fails. From the network perspective, the node simply stops sending packets. Detection: use a heartbeat (periodic "are you alive?" message) or TCP connection timeout. If no heartbeat arrives for N seconds (configurable), declare the node dead.

**Network Partition**: A subset of nodes cannot communicate with the rest. Example: a fiber cut isolates one rack, or a BGP misconfiguration routes traffic away from a group of servers. From each side's perspective, the other side has crashed. But both sides are still running, still processing requests locally.

**Byzantine Failure**: A node behaves arbitrarily—it might send you a message, then send a contradictory message to another node. Example: a compromised server that serves different data to different clients, or a faulty network card that corrupts packets on some routes but not others.

The difference matters because:

- **Crash failures** can be tolerated by replication and leader election (quorum consensus).
- **Network partitions** require split-brain prevention (ensuring only one partition can make decisions).
- **Byzantine failures** require a different consensus algorithm altogether (Byzantine Fault Tolerance, requiring 3f+1 replicas to tolerate f faulty nodes, vs. f+1 for crash failures).

Most distributed systems assume crash failures or partitions, not Byzantine. Handling Byzantine failures costs an order of magnitude more in messages and complexity.

#### Timeout Ambiguity and the FLP Impossibility Result

Here is the core problem: when you get no response to a request, you cannot distinguish between:

- A: The remote node crashed.
- B: The network lost your packet.
- C: The remote node is slow.
- D: The remote node processed your request but the response got lost.
- E: The remote node crashed after processing.

All five scenarios are observationally equivalent from your perspective: silence. Yet the correct recovery action for each is different:

- A: Fail over to a replica.
- B: Retry immediately (the issue was transient packet loss).
- C: Wait longer (it's processing).
- D: Retry, but check if the request was already processed (to avoid double-charging).
- E: Don't retry (the work was already done).

This is not a bug in TCP or your code. It is a fundamental property of asynchronous systems. [Fischer, Lynch, and Paterson proved in 1985](https://www.the-paper-trail.org/post/2008-08-13-a-brief-tour-of-flp-impossibility/) that **no deterministic algorithm can solve consensus in a purely asynchronous system with even one crash failure**. The proof: if you set a timeout T, an adversary can delay a message for T-1 seconds, then replay it late, creating ambiguity. If you wait forever for a response, you cannot distinguish between a slow node and a crashed one.

The practical consequence: **you must make a choice**:

1. **Assume synchrony** (bounded latency): Set a timeout shorter than the maximum latency you expect. Nodes that don't respond within that time are considered dead. False positives are possible (the node is slow), but you recover. This is what most systems do.

2. **Use an external oracle** (e.g., a hardware watchdog timer, or consensus with quorum): Let a majority of nodes vote on whether a node is dead. This requires coordination and is slower.

3. **Be probabilistic**: Use an adaptive timeout that grows over time, accepting that failure detection is slower but false positives are rare. Or use gossip-based failure detection, which detects failures in O(log n) rounds instead of a fixed timeout.

Every real system uses one of these strategies. Most use strategy 1 (assume synchrony, set a timeout).

```go
// Strategy 1: Assume synchrony, use a fixed timeout.
func sendWithTimeout(address, message string, timeout time.Duration) (string, error) {
	conn, err := net.DialTimeout("tcp", address, timeout)
	if err != nil {
		return "", fmt.Errorf("connect to %s failed: %w", address, err)
	}
	defer conn.Close()

	// One deadline bounds the whole write+read exchange.
	conn.SetDeadline(time.Now().Add(timeout))

	if _, err := conn.Write([]byte(message)); err != nil {
		return "", err
	}
	buf := make([]byte, 1024)
	n, err := conn.Read(buf)
	if err != nil {
		// This could be any of the five scenarios above.
		// We assume the node is dead and fail over.
		var nErr net.Error
		if errors.As(err, &nErr) && nErr.Timeout() {
			return "", fmt.Errorf("no response from %s after %v", address, timeout)
		}
		return "", err
	}
	return string(buf[:n]), nil
}
```

```java
// Strategy 1: Assume synchrony, use a fixed timeout.
String sendWithTimeout(String host, int port, String message, int timeoutMs) throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(new InetSocketAddress(host, port), timeoutMs);
        socket.setSoTimeout(timeoutMs); // bound the blocking read

        socket.getOutputStream().write(message.getBytes(StandardCharsets.UTF_8));
        socket.getOutputStream().flush();

        byte[] buffer = new byte[1024];
        int n = socket.getInputStream().read(buffer);
        return new String(buffer, 0, n, StandardCharsets.UTF_8);
    } catch (SocketTimeoutException e) {
        // This could be any of the five scenarios above.
        // We assume the node is dead and fail over.
        throw new SocketTimeoutException(
                "No response from " + host + ":" + port + " after " + timeoutMs + "ms");
    }
}
```

---

### 4. Internal Implementation Details

#### TCP's Retransmission and RTO Calculation

TCP uses a clever algorithm to handle variable network latencies. Every time TCP sends a segment, it starts a timer. If the timer fires before an acknowledgment (ACK) arrives, TCP assumes the packet was lost and retransmits.

But what should the timer duration be? If the round-trip time (RTT) to the remote node is 50 ms on average but occasionally spikes to 200 ms (due to congestion), a 60 ms timeout will cause premature retransmissions (spurious timeouts). But a 500 ms timeout means real packet losses wait 500 ms to be detected.

TCP solves this with the Jacobson/Karels algorithm, formalized in [RFC 6298](https://datatracker.ietf.org/doc/html/rfc6298):

```
SRTT = Smoothed Round-Trip Time (exponential moving average)
RTTVAR = RTT Variation (exponential moving average of variance)

On measurement of a new RTT sample R:
  δ = R - SRTT
  SRTT ← SRTT + (1/8) * δ          // weight new samples at 1/8
  RTTVAR ← RTTVAR + (1/4) * (|δ| - RTTVAR)
  
RTO ← SRTT + 4 * RTTVAR             // timeout is mean + 4*std_dev
RTO ← max(1 sec, RTO)               // floor at 1 second
RTO ← min(60 sec, RTO)              // ceiling at 60 seconds
```

The idea is simple: measure the RTT of successful packets, estimate both the mean and variance, and set the timeout to mean + 4 standard deviations. This captures ~99.9% of non-lost packets under normal conditions.

However, there's a subtle problem: **Karn's algorithm**. When TCP retransmits a packet and an ACK arrives, TCP cannot tell if the ACK is for the first transmission or the retransmission. If ACKs were for the retransmission (due to the first packet truly being lost), using that RTT measurement will underestimate the true latency. Solution: don't sample RTT from retransmitted packets. Only measure RTT from first attempts.

After a timeout fires and TCP retransmits, the RTO is doubled (exponential backoff). This exponential backoff is crucial: if the network is congested and a packet was lost, retransmitting immediately makes the congestion worse. By doubling the RTO each time, TCP allows the congestion to clear.

```
After timeout, RTO ← min(RTO * 2, 60 sec)
```

RFC 6298 mandates an initial RTO of 1 second for a new connection, before any RTT sample exists. <!-- PROOFREADER FLAG: the original text claimed this value was chosen because "empirically, over 97.5% of initial connections complete within 1 second." RFC 6298 does not state this justification or statistic, and I could not independently verify it elsewhere in this session, so I removed it rather than leave an unsourced empirical claim in place. --> After data transmission begins, it may be lowered based on actual RTT measurements.

```mermaid
stateDiagram-v2
    [*] --> SEND
    
    SEND --> WAIT_ACK: Send packet<br/>Start RTO timer
    WAIT_ACK --> SUCCESS: ACK arrives<br/>before timeout
    WAIT_ACK --> TIMEOUT: RTO fires<br/>no ACK yet
    
    TIMEOUT --> BACKOFF: Double RTO<br/>(exponential backoff)
    BACKOFF --> SEND: Retransmit packet<br/>with same seq#
    
    SUCCESS --> [*]
    
    note right of SEND
        Retry up to 9 times
        max ~15 min total wait
    end note
    
    note right of BACKOFF
        Prevents congestion collapse
        Reduces retry load
    end note
```

*Figure: TCP retransmission state machine with exponential backoff*

#### Sequence Numbers and Retransmission Ambiguity

TCP assigns a sequence number to each byte sent. If a 10-byte segment is sent with sequence number 100, the next segment starts at 110.

When a segment is lost and retransmitted, it keeps the same sequence number. The receiver reassembles using sequence numbers: if it receives bytes 100-109 and 110-119, it delivers 100-119 to the application, regardless of order of arrival or retransmission.

But this creates ambiguity at the sender: when an ACK(110) arrives, the sender doesn't know if the receiver received the first transmission of bytes 100-109 or is acknowledging the retransmission. This is why Karn's algorithm says not to sample RTT from retransmitted segments.

Modern TCP refinements like [Duplicate Selective ACKnowledgement (DSACK)](https://datatracker.ietf.org/doc/html/rfc3708) allow the receiver to explicitly tell the sender "I already had bytes 100-109, and I'm re-ACKing them." This lets the sender detect spurious timeouts and adjust its RTO more accurately. But basic TCP doesn't require DSACK support.

#### TCP Guarantees vs. What People Think It Guarantees

TCP guarantees:

- **In-order delivery**: You will receive bytes in the order sent (no reordering).
- **No duplication**: You will not receive the same byte twice (TCP removes duplicates).
- **No corruption**: Bytes are not silently corrupted; TCP checksums every packet.
- **Delivery under normal conditions**: If both endpoints stay up and the network works, the data will arrive.

TCP does NOT guarantee:

- **Bounded latency**: There is no upper bound on how long delivery takes. Heavily congested networks can delay packets indefinitely (until the application times out and gives up).
- **Delivery under network partition**: If the network partitions, TCP cannot deliver. It will keep retrying until the partition heals or the application gives up.
- **Atomicity across multiple messages**: Sending multiple messages atomically (all-or-nothing) is not TCP's job; you must implement it yourself.
- **Security/authentication**: TCP has no built-in authentication. An attacker can forge TCP packets if they're on the network path.

The last point is subtle but crucial. When you receive a packet on TCP port 443 claiming to be from your database server, TCP cannot verify that it actually came from your database server. It can only verify that someone on the network path crafted a valid TCP segment (correct sequence numbers, checksums, etc.). Authentication requires TLS/SSL on top of TCP.

#### How DNS Works and Why It Fails Differently

DNS is a distributed database for mapping domain names to IP addresses. When your application does `socket.connect(("payment-service.example.com", 443))`, the OS must first resolve `payment-service.example.com` to an IP address.

DNS works hierarchically:

1. **Client** → **Recursive resolver** (your ISP or a public resolver like 8.8.8.8): "What is the IP for payment-service.example.com?"
2. **Recursive resolver** → **Root nameserver**: "I don't know. Ask the .com server."
3. **Resolver** → **.com authoritative server**: "I don't know. Ask the example.com server."
4. **Resolver** → **example.com authoritative server**: "The IP is 192.0.2.1. TTL is 300 seconds."
5. **Resolver** caches the result and replies to the client: "It's 192.0.2.1."

Each step is a separate UDP request/response. If any step times out or fails, the client sees a DNS error. The four primary failure modes:

1. **SERVFAIL**: The authoritative server explicitly returns an error (e.g., DNSSEC validation failed, server overload, internal error).
2. **Timeout**: No response from resolver or authoritative server within the configured wait time (usually 1-5 seconds per attempt).
3. **Stale data**: The resolver's cached record has expired (TTL countdown to zero), but the client (or resolver library) serves it anyway. Causes clients to connect to old IPs after a service migrates.
4. **Partial outage**: Some clients or resolvers can reach the authoritative server; others cannot. Creates asymmetric failures where some users see the service, others don't.

The TTL (Time To Live) is the cache duration in seconds. A TTL of 300 means "cache this result for 5 minutes; after 5 minutes, query again." Short TTLs (10-60 seconds) allow fast propagation of updates but increase resolver load. Long TTLs (3600+ seconds) reduce load but delay detection of server migrations.

DNS also uses negative caching: if a query returns NXDOMAIN (domain does not exist), the resolver caches that non-result for a short time. This can extend outages: if a domain is temporarily misconfigured (returns NXDOMAIN by mistake), clients will see "domain not found" until the negative cache expires, even after the domain is corrected.

```go
// Attempt to resolve a hostname with retry and exponential backoff.
func resolveWithRetry(hostname string, maxRetries int) (string, error) {
	var lastErr error
	for attempt := 0; attempt < maxRetries; attempt++ {
		ips, err := net.LookupHost(hostname)
		if err == nil {
			return ips[0], nil
		}
		// Could be SERVFAIL, timeout, NXDOMAIN, etc. To the application,
		// all of these are simply "DNS failed."
		lastErr = err
		fmt.Printf("attempt %d: DNS resolution failed: %v\n", attempt+1, err)
		if attempt < maxRetries-1 {
			time.Sleep(time.Duration(1<<attempt) * time.Second) // 1s, 2s, 4s...
		}
	}
	return "", lastErr
}
```

```java
// Attempt to resolve a hostname with retry and exponential backoff.
String resolveWithRetry(String hostname, int maxRetries) throws Exception {
    Exception lastError = null;
    for (int attempt = 0; attempt < maxRetries; attempt++) {
        try {
            return InetAddress.getByName(hostname).getHostAddress();
        } catch (UnknownHostException e) {
            // Could be SERVFAIL, timeout, NXDOMAIN, etc. To the application,
            // all of these are simply "DNS failed."
            lastError = e;
            System.out.println("attempt " + (attempt + 1) + ": DNS resolution failed: " + e);
            if (attempt < maxRetries - 1) {
                Thread.sleep(1000L << attempt); // 1s, 2s, 4s...
            }
        }
    }
    throw lastError;
}
```

---

### 5. Algorithms & Complexity Analysis

#### TCP Retransmission: Time and Space Complexity

**Time Complexity**:
- **Successful case** (no retransmissions): O(1) round-trips (one round-trip to establish connection, one to send/receive data).
- **With packet loss** (retransmissions): O(log T_max) retransmission attempts, where T_max is the maximum time willing to wait. Each attempt doubles the RTO, so after k attempts, the total wait time is approximately 2^k seconds (up to the ceiling).

In practice, TCP gives up after ~9 retransmission attempts, yielding a maximum wait time of ~15 minutes. For an application with a 5-second timeout, a single lost packet causes ~5 seconds of wait before timing out locally.

**Space Complexity**:
- **Per-connection state**: O(1) memory for timers and RTO variables (SRTT, RTTVAR, RTO, retransmission queue). The retransmission queue can hold up to the receiver's advertised window (typically 64 KB to 1 MB), so **O(W)** where W is the window size.

#### FLP Impossibility: Theoretical Bounds

The [FLP impossibility result](https://www.the-paper-trail.org/post/2008-08-13-a-brief-tour-of-flp-impossibility/) applies to deterministic consensus algorithms in asynchronous systems:

**Theorem**: No deterministic algorithm solves the consensus problem in an asynchronous system tolerating even one crash failure.

**Proof sketch**: Suppose an algorithm exists. We construct an execution where the algorithm cannot decide:
1. Start with an initial state where the outcome is undecided (such a state must exist by initial configuration diversity).
2. An adversary can delay one message just long enough that the system cannot tell if it's an old message or a new one, keeping the decision undecided indefinitely.

**Practical consequence**: Timeouts must be guessed. You cannot build a system that detects all failures in finite time without assuming synchrony (bounded latency).

**Workarounds**:
- **Assume partial synchrony**: After an unknown time T_GST (Global Stabilization Time), the network becomes synchronous. Before T_GST, anything can happen. Raft and most practical consensus algorithms assume this.
- **Probabilistic failure detection**: Use gossip protocols or heartbeats with adaptive timeouts. Failure detection is probabilistic (may have false negatives), but false positives are rare.
- **Quorum reads/writes**: Even if you can't reliably detect a dead node, you can require a majority (quorum) of nodes to agree before accepting a write. This prevents conflicting decisions even if some nodes are partitioned.

---

### 6. Trade-offs

#### Timeout Duration: Speed vs. False Positives

**Short timeout (e.g., 1 second)**:
- **Pro**: Fast failure detection and failover. If a node dies, you know within 1 second.
- **Con**: High false-positive rate. A node that's slow (due to GC pause, disk I/O, or temporary congestion) will be incorrectly marked as dead, causing unnecessary failovers and load redistribution.

**Long timeout (e.g., 30 seconds)**:
- **Pro**: Few false positives. Slow nodes are not marked dead just because they're slow.
- **Con**: Slow failure detection. If a node truly dies, users wait 30 seconds for the application to notice and fail over.

| Timeout | Failure Detection Time | False-Positive Rate | Impact |
|---------|------------------------|---------------------|--------|
| 1 sec   | ~1 sec                 | 5-10% on p99 latencies | Thrashing, unnecessary failovers |
| 5 sec   | ~5 sec                 | 1-2% on p99 latencies | Moderate false positives, acceptable |
| 30 sec  | ~30 sec                | <0.1%               | Slow to detect real failures |

**Recommendation**: Use adaptive timeouts. Start with a baseline (e.g., p95 RTT × 2), and adjust based on observed response times. In healthy conditions, timeout adapts down. During congestion, it adapts up, reducing false positives.

#### Retry Strategy: Immediate vs. Exponential Backoff vs. None

**Immediate retry** (retry as fast as possible):
- **Pro**: Fast recovery if the failure is transient.
- **Con**: If the service is overloaded, immediate retries make it worse (retry storm, congestion collapse).

**Exponential backoff** (wait 1s, then 2s, then 4s, then 8s, up to a max like 60s):
- **Pro**: Allows the service to recover; retries decrease over time.
- **Con**: Slower recovery if the failure is truly transient.

**Exponential backoff + jitter** (wait 1s ± random, then 2s ± random, etc.):
- **Pro**: Prevents thundering herd (all clients retrying at the same time).
- **Con**: More complex to implement and tune.

**No retry**:
- **Pro**: Simple; if a request fails, you fail immediately.
- **Con**: Intolerant of transient failures; a single packet loss causes the entire request to fail.

| Strategy | Recovery from Transient Loss | Overload Resilience | Complexity |
|----------|-------------------------------|---------------------|------------|
| Immediate | <100ms                       | Poor (retry storm)   | Low       |
| Exponential backoff | 1-60 sec            | Good (load decreases) | Medium    |
| Backoff + Jitter | 1-60 sec (coordinated) | Excellent (no herd) | Medium+   |
| No retry | Never (hard fail)             | Good (no extra load) | Low       |

**Recommendation**: Use exponential backoff with jitter for I/O operations (network calls, database queries). Use no retry for CPU-bound operations (local processing) where retrying the same computation won't help. For idempotent operations, retry aggressively. For non-idempotent operations, retry sparingly or include deduplication.

#### Detection Mechanisms: Heartbeats vs. TCP Keepalive vs. Application-Level Checks

**TCP Keepalive**:
- **Mechanism**: TCP sends an empty segment every ~2 hours (configurable) if no data has been sent. If no ACK arrives, the connection is assumed dead.
- **Pro**: Works transparently; applications don't need to implement anything.
- **Con**: 2-hour default is way too long for detecting real failures. Requires OS configuration (`TCP_KEEPIDLE`, `TCP_KEEPINTVL`). Not all systems support it (some NAT/firewalls filter keepalive packets).

**Application-level heartbeats**:
- **Mechanism**: The application sends an explicit "are you alive?" message every N seconds (e.g., 5 seconds). If no response after K attempts, declare the node dead.
- **Pro**: Full control; can detect at any timescale you want (1 second, 100 ms, etc.).
- **Con**: Extra code and complexity. Heartbeat messages add overhead.

**Request-driven detection**:
- **Mechanism**: Only declare a node dead if a request times out. No explicit heartbeats.
- **Pro**: No overhead during idle periods.
- **Con**: If a node dies and no requests are sent to it, detection is delayed indefinitely.

| Mechanism | Detection Time | Overhead | Reliability |
|-----------|----------------|----------|-------------|
| TCP Keepalive (default) | ~2 hours | Minimal | Depends on OS/network |
| TCP Keepalive (tuned) | 10-30 sec | Minimal | Good |
| App heartbeats | Configurable (1-60 sec) | 1 msg/sec per peer | Excellent |
| Request-driven | Next request latency | None | Poor if idle |

**Recommendation**: Use application-level heartbeats for critical services. Configure TCP keepalive for long-lived connections as a backup.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    
    CLOSED --> OPEN: Error rate > threshold<br/>for N seconds
    OPEN --> HALF_OPEN: Timeout expires
    HALF_OPEN --> CLOSED: First success
    HALF_OPEN --> OPEN: First failure
    OPEN --> OPEN: Reject requests<br/>(fail fast)
    CLOSED --> CLOSED: Accept requests
    
    note right of OPEN
        Prevent cascading failures
        Give remote time to recover
    end note
```

*Figure: Circuit breaker state machine*

---

### 7. Common Mistakes

#### Mistake 1: Assuming No Response Means the Operation Didn't Execute

A retry loop that looks like this:

```go
// BAD: no idempotency — a timeout after the charge succeeded double-charges.
for attempt := 0; attempt < 3; attempt++ {
	_, err := client.Post("http://payments/charge", "application/json",
		strings.NewReader(`{"amount": 100}`))
	if err == nil {
		break
	}
	if attempt == 2 {
		return err
	}
	time.Sleep(time.Duration(1<<attempt) * time.Second)
}
```

```java
// BAD: no idempotency — a timeout after the charge succeeded double-charges.
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create("http://payments/charge"))
                .POST(HttpRequest.BodyPublishers.ofString("{\"amount\": 100}"))
                .build();
        client.send(req, HttpResponse.BodyHandlers.ofString());
        break;
    } catch (IOException | InterruptedException e) {
        if (attempt == 2) throw e;
        Thread.sleep(1000L << attempt);
    }
}
```

This code will charge the customer **multiple times** if the timeout fires after the payment has been processed but before the response is sent. The correct pattern requires idempotency:

```go
// GOOD: a stable idempotency key lets the server deduplicate retries.
requestID := uuid.NewString() // one ID for this logical operation
body := fmt.Sprintf(`{"amount": 100, "idempotency_key": %q}`, requestID)
for attempt := 0; attempt < 3; attempt++ {
	_, err := client.Post("http://payments/charge", "application/json",
		strings.NewReader(body))
	if err == nil {
		break
	}
	if attempt == 2 {
		return err
	}
	time.Sleep(time.Duration(1<<attempt) * time.Second)
}
// The server deduplicates based on idempotency_key.
```

```java
// GOOD: a stable idempotency key lets the server deduplicate retries.
String requestId = UUID.randomUUID().toString(); // one ID for this logical operation
String body = "{\"amount\": 100, \"idempotency_key\": \"" + requestId + "\"}";
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create("http://payments/charge"))
                .POST(HttpRequest.BodyPublishers.ofString(body))
                .build();
        client.send(req, HttpResponse.BodyHandlers.ofString());
        break;
    } catch (IOException | InterruptedException e) {
        if (attempt == 2) throw e;
        Thread.sleep(1000L << attempt);
    }
}
// The server deduplicates based on idempotency_key.
```

#### Mistake 2: Using the Same Timeout for All Scenarios

A 5-second timeout works for local datacenter requests (typical RTT: 0.5-1ms) but fails for geo-distributed requests (typical RTT: 50-200ms):

```go
// BAD: same timeout for all scenarios
client := &http.Client{Timeout: 5 * time.Second}
resp, err := client.Get(url)
```

```java
// BAD: same timeout for all scenarios
HttpRequest req = HttpRequest.newBuilder()
        .uri(URI.create(url))
        .timeout(Duration.ofSeconds(5))
        .build();
HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());
```

Better:

```go
// GOOD: timeout depends on expected latency
var timeout time.Duration
switch {
case isLocalDatacenter:
	timeout = 1 * time.Second
case isSameRegion:
	timeout = 5 * time.Second
default: // cross-region
	timeout = 15 * time.Second
}
client := &http.Client{Timeout: timeout}
resp, err := client.Get(url)
```

```java
// GOOD: timeout depends on expected latency
Duration timeout;
if (isLocalDatacenter) {
    timeout = Duration.ofSeconds(1);
} else if (isSameRegion) {
    timeout = Duration.ofSeconds(5);
} else { // cross-region
    timeout = Duration.ofSeconds(15);
}
HttpRequest req = HttpRequest.newBuilder()
        .uri(URI.create(url))
        .timeout(timeout)
        .build();
HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());
```

Or use adaptive timeouts based on observed latencies.

#### Mistake 3: Not Distinguishing Between Transient and Persistent Failures

Retrying a request that failed due to "service not found" (DNS NXDOMAIN) is pointless; the error is persistent. But retrying a request that failed due to packet loss is correct. A naive retry loop retries everything:

```go
// BAD: retries DNS failures, which won't recover without external intervention
for attempt := 0; attempt < 3; attempt++ {
	_, err := client.Get("http://nonexistent-service.example.com")
	if err == nil {
		break
	}
	// err could be a DNS failure (NXDOMAIN) or a network timeout.
	// If it is DNS, retrying is pointless.
	time.Sleep(time.Duration(1<<attempt) * time.Second)
}
```

```java
// BAD: retries DNS failures, which won't recover without external intervention
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create("http://nonexistent-service.example.com")).build();
        client.send(req, HttpResponse.BodyHandlers.ofString());
        break;
    } catch (IOException | InterruptedException e) {
        // Could be a DNS failure (NXDOMAIN) or a network timeout.
        // If it is DNS, retrying is pointless.
        Thread.sleep(1000L << attempt);
    }
}
```

Better: inspect the error. If it's a DNS error (host lookup failed), don't retry. If it's a network timeout, retry:

```go
// GOOD: DNS failures are permanent; timeouts may recover.
for attempt := 0; attempt < 3; attempt++ {
	_, err := client.Get("http://payment-service.example.com")
	if err == nil {
		break
	}
	var dnsErr *net.DNSError
	if errors.As(err, &dnsErr) {
		return err // DNS resolution failed; don't retry.
	}
	var nErr net.Error
	if errors.As(err, &nErr) && nErr.Timeout() {
		if attempt == 2 {
			return err
		}
		time.Sleep(time.Duration(1<<attempt) * time.Second) // network timeout; might recover.
		continue
	}
	return err
}
```

```java
// GOOD: DNS failures are permanent; timeouts may recover.
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create("http://payment-service.example.com")).build();
        client.send(req, HttpResponse.BodyHandlers.ofString());
        break;
    } catch (UnknownHostException e) {
        throw e; // DNS resolution failed; don't retry.
    } catch (HttpTimeoutException e) {
        if (attempt == 2) throw e;
        Thread.sleep(1000L << attempt); // network timeout; might recover.
    }
}
```

#### Mistake 4: Setting Timeouts Based on "Worst-Case Latency" Without Accounting for Variance

A developer might say: "The p99 latency to the database is 50ms, so I'll use a 100ms timeout." But this assumes the p99 is a hard upper bound, which it isn't. Latencies can spike to 200-500ms during GC pauses, disk I/O, or network congestion. A 100ms timeout will trigger spurious retries.

Better: use p99 or p99.9 latency plus a buffer, or use adaptive timeouts.

#### Mistake 5: Not Accounting for Connection Establishment Latency

A socket.connect() to a remote server is itself a network round-trip. If the timeout is 1 second total and connection takes 100ms, you only have 900ms for the actual request/response. Many developers forget this:

```go
// BAD: a single 1-second budget must cover the TCP connect AND the read.
// The connect alone can take 100–200ms, silently shrinking the read budget.
conn, err := net.DialTimeout("tcp", "slow.example.com:443", 1*time.Second)
if err != nil {
	return err
}
conn.SetDeadline(time.Now().Add(1 * time.Second)) // wall-clock already spent on connect
conn.Write(request)
conn.Read(buf) // may have far less than 1s left in practice
```

```java
// BAD: reusing one 1-second value for connect and read, assuming the whole
// call is bounded by 1s — but connect (100–200ms) is a separate round trip.
Socket socket = new Socket();
socket.connect(new InetSocketAddress("slow.example.com", 443), 1000); // connect: up to 1s
socket.setSoTimeout(1000);   // read: another 1s — the two ADD UP to ~2s worst case
socket.getOutputStream().write(request);
socket.getInputStream().read(buffer);
```

Better: either set a longer timeout or separate timeouts for connection vs. request:

```go
// GOOD: give the connect its own budget, separate from the read.
conn, err := net.DialTimeout("tcp", "slow.example.com:443", 1*time.Second) // connect: 1s
if err != nil {
	return err
}
defer conn.Close()
conn.SetDeadline(time.Now().Add(2 * time.Second)) // fresh 2s budget for the exchange
conn.Write(request)
conn.Read(buf)

// Or let a higher-level client manage separate connect/read timeouts:
transport := &http.Transport{
	DialContext: (&net.Dialer{Timeout: 1 * time.Second}).DialContext, // connect: 1s
}
client := &http.Client{Transport: transport, Timeout: 2 * time.Second} // overall: 2s
```

```java
// GOOD: give the connect its own budget, separate from the read.
Socket socket = new Socket();
socket.connect(new InetSocketAddress("slow.example.com", 443), 1000); // connect: 1s
socket.setSoTimeout(2000); // read: 2s, measured after the connection is up
socket.getOutputStream().write(request);
socket.getInputStream().read(buffer);

// Or with the high-level HttpClient, which separates connect and request timeouts:
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1)) // connect: 1s
        .build();
HttpRequest req = HttpRequest.newBuilder()
        .uri(URI.create("https://slow.example.com"))
        .timeout(Duration.ofSeconds(2)) // request: 2s
        .build();
```

---

### 8. Production Failure Stories

#### Incident 1: Cloudflare Peering Link Saturation, August 21, 2025

[Cloudflare's public incident report](https://blog.cloudflare.com/cloudflare-incident-on-august-21-2025/) describes a cascading failure that illustrates nearly every concept in this chapter.

**Timeline** (all times UTC, per Cloudflare's own incident report):
- 16:27: A customer running on AWS us-east-1 has a traffic surge (legitimate, not a DDoS), roughly doubling total traffic across the direct peering links between Cloudflare and AWS in Ashburn (IAD).
- One of those direct peering links was already operating at half-capacity due to a pre-existing failure (Cloudflare's report does not specify the exact hardware cause).
- **Congestion begins**: the surge saturates the half-capacity link. Packets start getting dropped. TCP interprets this as packet loss.
- **TCP retransmissions amplify the problem**: each dropped packet causes TCP to retransmit. The retransmitted packets add more load to the already-congested link, causing more drops.
- 16:37: AWS begins withdrawing BGP prefix advertisements on the congested Private Network Interconnect (PNI) sessions, deliberately trying to push traffic onto other paths and relieve the congestion.
- 17:22: instead of relieving it, AWS's BGP withdrawals concentrate more traffic onto the remaining paths, and dropped traffic increases.
- 17:45: Cloudflare raises an internal incident for customer impact in Ashburn.
- 19:05: rate-limiting the single surging customer starts reducing congestion.
- 19:27: Cloudflare's traffic engineering fully resolves the congestion.
- 19:45–20:07: AWS reverts its BGP withdrawals and normalizes route announcements.
- 20:18: impact fully ends. Total incident duration: just under 4 hours.

**Why it cascaded**:

1. **Insufficient capacity planning**: no redundancy margin on the peering link; once it dropped to half-capacity from a pre-existing failure, production traffic kept flowing across it instead of failing over to backup-only operation.
2. **The fix briefly made things worse**: AWS's BGP route withdrawals were a deliberate mitigation attempt, not a malfunction — but by concentrating traffic onto fewer remaining paths, they increased packet loss for a period before rate-limiting the source customer actually resolved the congestion.
3. **TCP's own retransmission logic amplified the congestion it was reacting to**: each dropped packet triggered a retransmission, adding more load to an already-saturated link.
4. **Lack of customer isolation**: a single customer's traffic surge degraded peering for all customers sharing that link, until that customer specifically was rate-limited.

**Lessons**:
- Peering link capacity must have margin for growth and failure (e.g., n+1 or n+2 redundancy).
- When congestion is detected, explicit congestion control (ECN, CONGA) or rate-limiting is better than TCP's implicit backoff.
- Customer isolation and traffic shaping prevent single-customer cascades.

#### Incident 2: AWS DynamoDB DNS Race Condition, October 20, 2025

**Scenario (Realistic Hypothetical)**:

<!-- PROOFREADER FLAG: this scenario is labeled "Realistic Hypothetical," but AWS actually published a real, verifiable post-event summary of an incident matching this description: https://aws.amazon.com/message/101925/ (verified via WebFetch this session; also cited in Section 2 above). Per the task guidance to flag rather than silently swap/rewrite this citation, I have NOT rewritten this section to present it as the confirmed real incident — a human should decide whether to (a) rewrite this as the real, cited incident, correcting the technical details below to match AWS's account (the real mechanism involves two DNS "Enactor" components racing to apply/clean up DNS plans, and the failure mode was deletion of ALL IP addresses for the endpoint — not "a mix of old and new IP addresses" as written below), or (b) keep it as a hypothetical but remove the specific real date and the specific real company names (Snapchat, WhatsApp, DoorDash, Disney+), since those are not confirmed in AWS's own report and their presence here alongside an exact real date could mislead a reader into thinking this is a verbatim account of the real incident. -->

AWS's internal DNS system (Route 53 or similar) manages DNS records for thousands of internal services. DynamoDB, a core service, has its records managed by an automation system that runs DNS updates when:
- New nodes are added to a DynamoDB cluster.
- Nodes are decommissioned.
- Failovers occur.

The automation system has a race condition: two update processes can simultaneously modify the DNS records, and the last one to write wins. Under normal conditions, the race is harmless. But during a large scaling event (many nodes added), both processes fire simultaneously, and one writes stale data while the other writes correct data.

The result: DNS returns a mix of old and new IP addresses. Services using hardcoded DNS names (common for internal infrastructure) get redirected to nodes that no longer exist. Those nodes have crashed or been taken offline.

**Cascade**:
- Services cannot reach DynamoDB (connection refused to non-existent nodes).
- Services time out, retry (with backoff), then eventually fail.
- If DynamoDB is on the critical path (as it is for many AWS services), cascading failures affect Snapchat, WhatsApp, DoorDash, Disney+, etc. <!-- PROOFREADER FLAG: these named companies/impact are unverified in this session; see flag above. -->

**Why it cascaded**:
1. **Lack of versioning on DNS updates**: The automation system didn't include version numbers or monotonic IDs, so one process couldn't detect that another had written conflicting data.
2. **No service discovery fallback**: Services were hardcoded to use specific DNS names, with no fallback to alternate names or IP addresses.
3. **Long failure propagation time**: It took time for enough services to time out for AWS to notice the problem. By then, the cascade was in progress.

**Lessons**:
- DNS management must be serialized (single writer) or use versioning (CAS, compare-and-swap).
- Services should not hardcode DNS names without a fallback mechanism.
- Service discovery should have health checks and circuit breakers.

!!! story "Production War Story — Cloudflare, August 2025"
    A single customer's traffic surge, combined with a pre-existing capacity deficit and TCP's well-intentioned retransmission logic, brought down peering connectivity for thousands of customers. The incident lasted 4 hours and affected millions of users. The root cause was not a network failure, but a failure to plan for graceful degradation under saturation.

```mermaid
graph TD
    A["Customer<br/>Traffic Surge"] --> B["Peering Link<br/>Saturated"]
    B --> C["Packets Dropped"]
    C --> D["TCP Retransmit"]
    D --> E["More Load<br/>on Link"]
    E --> C
    
    C --> F["Clients Timeout"]
    F --> G["Clients Retry"]
    G --> E
    
    E --> H["Link at 100%<br/>All Packets Lost"]
    H --> I["Cascading Failure<br/>4-Hour Outage"]
    
    style I fill:#ff9999
    style A fill:#ffcc99
```

*Figure: Cascading failure from single customer traffic surge*

---

### 9. Debugging & Observability

#### What to Measure

**Latency percentiles** (p50, p95, p99, p99.9):
- The wall-clock time from request sent to response received.
- Track these per destination service. If the p95 latency to payment-service is 200ms normally but spikes to 2s, something is wrong.

**Connection errors** (connection refused, connection timeout, connection reset):
- Count these per destination. A sudden spike indicates the remote service is overwhelmed or down.

**Timeout errors** (deadline exceeded, request timeout):
- Count these separately from connection errors. A sudden spike in timeouts (but not connection errors) suggests the remote service is slow or the network is congested.

**Retry counts** (requests retried, successful after N retries):
- If most requests succeed on the first try, retries are rare (good). If many requests need 2-3 retries, the network is lossy or the service is slow (bad).

**DNS resolution times and failures**:
- Measure how long DNS lookups take. If DNS suddenly becomes slow (e.g., 1-5 second lookups instead of 10-50ms), the DNS resolver is overloaded or unreachable.
- Count DNS failures (SERVFAIL, NXDOMAIN, timeout) separately per domain.

**Packet loss and retransmissions** (TCP-level):
- Use `ss -ti` on Linux to inspect TCP retransmit stats per connection.
- A high retransmit rate (e.g., 0.5% of segments retransmitted) indicates network issues or congestion.

#### Debugging Tools and Techniques

**tcpdump / Wireshark**: Capture packets on the wire to see exactly what's being sent and received.

```bash
# Capture all packets to/from port 443
sudo tcpdump -i eth0 -w capture.pcap port 443

# Analyze with tshark or Wireshark
tshark -r capture.pcap -o tcp.desegment_pdus:true
```

**ss (socket statistics)**: Inspect TCP connection state and statistics.

```bash
# Show all TCP connections with detailed stats (including retransmits)
ss -ti

# Output includes: Recv-Q (bytes in kernel receive buffer), Send-Q (bytes in send buffer),
# rto (retransmission timeout), ato (ack timeout), etc.
```

**strace**: Trace system calls to see exactly where a process is blocked.

```bash
# Strace a process to see network syscalls
strace -e connect,send,recv,sendto,recvfrom -p <pid>

# Look for blocking calls (e.g., a connect that takes 10 seconds)
```

**perf**: Profile CPU and system calls to find where time is spent.

```bash
# Record where time is spent in network-related functions
sudo perf record -F 99 -p <pid> -g -- sleep 10
sudo perf report
```

**Logs**: Instrument code to log request ID, latency, error type, and retry count.

```go
// Example Go logging
func callRemoteService(url string) (string, error) {
    requestID := uuid.New().String()
    logger := log.WithField("request_id", requestID)
    
    for attempt := 1; attempt <= maxRetries; attempt++ {
        start := time.Now()
        resp, err := http.Get(url)
        latency := time.Since(start)
        
        if err != nil {
            logger.WithFields(log.Fields{
                "attempt": attempt,
                "latency_ms": latency.Milliseconds(),
                "error": err.Error(),
            }).Warn("Request failed")
            
            if attempt < maxRetries {
                time.Sleep(time.Duration(math.Pow(2, float64(attempt-1))) * time.Second)
            } else {
                return "", err
            }
        } else {
            logger.WithField("latency_ms", latency.Milliseconds()).Info("Request succeeded")
            return resp, nil
        }
    }
}
```

```java
// Example Java logging (SLF4J-style structured fields via MDC)
String callRemoteService(HttpClient client, String url) throws Exception {
    String requestId = UUID.randomUUID().toString();
    MDC.put("request_id", requestId);

    for (int attempt = 1; attempt <= maxRetries; attempt++) {
        long start = System.nanoTime();
        try {
            HttpRequest req = HttpRequest.newBuilder().uri(URI.create(url)).build();
            HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());
            long latencyMs = (System.nanoTime() - start) / 1_000_000;
            logger.info("Request succeeded latency_ms={}", latencyMs);
            return resp.body();
        } catch (IOException | InterruptedException e) {
            long latencyMs = (System.nanoTime() - start) / 1_000_000;
            logger.warn("Request failed attempt={} latency_ms={} error={}",
                    attempt, latencyMs, e.toString());
            if (attempt < maxRetries) {
                Thread.sleep((long) Math.pow(2, attempt - 1) * 1000);
            } else {
                throw e;
            }
        }
    }
    throw new IllegalStateException("unreachable");
}
```

#### Identifying Network Partitions

A network partition is often subtle: your service can reach some peers but not others. Or your service can send to a peer but not receive responses (asymmetric network partition).

**Techniques**:
- Check reachability: ping, traceroute, mtr (My Traceroute).
- Check DNS: `nslookup` or `dig` to verify DNS resolves to the expected IPs.
- Check routing: `traceroute` to see the network path.
- Check packet loss: `mtr --report` shows packet loss percentage per hop.

```bash
# Check if a service is reachable
ping -c 5 payment-service.example.com
traceroute payment-service.example.com
mtr --report payment-service.example.com

# Check DNS resolution
dig +short payment-service.example.com
nslookup payment-service.example.com

# Check TCP connectivity
nc -zv payment-service.example.com 443
curl -v https://payment-service.example.com  # Also shows TLS negotiation time
```

---

### 10. Security Implications

#### TCP Lacks Authentication

TCP has no built-in mechanism to verify that a packet actually came from the claimed sender. An attacker on the network path can forge TCP packets:

```go
// TCP has no authentication: an on-path attacker can forge a RST (reset) packet
// with a valid source IP and sequence number and tear down a legitimate
// connection (a "TCP reset attack"). The defense is TLS on top of TCP.

// WITHOUT TLS: unencrypted and unauthenticated
conn, _ := net.Dial("tcp", "api.example.com:80")

// WITH TLS: encrypted, and the server's certificate is verified
tlsConn, err := tls.Dial("tcp", "api.example.com:443", &tls.Config{
	ServerName: "api.example.com", // verified against the presented certificate
})
```

```java
// TCP has no authentication: an on-path attacker can forge a RST (reset) packet
// with a valid source IP and sequence number and tear down a legitimate
// connection (a "TCP reset attack"). The defense is TLS on top of TCP.

// WITHOUT TLS: unencrypted and unauthenticated
Socket plain = new Socket("api.example.com", 80);

// WITH TLS: encrypted, and the server's certificate is verified
SSLSocketFactory factory = (SSLSocketFactory) SSLSocketFactory.getDefault();
SSLSocket tls = (SSLSocket) factory.createSocket("api.example.com", 443);
SSLParameters params = tls.getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS"); // verify hostname against cert
tls.setSSLParameters(params);
tls.startHandshake();
```

#### Timeout-Based Denial of Service (DoS)

An attacker can send you a legitimate-looking request and then never send a response. Your timeout mechanism will eventually detect this, but the attacker can send millions of such requests, exhausting your timeout queues:

```
1. Attacker sends SYN packet to your server (initiates TCP handshake).
2. Your server allocates resources for the connection and waits for ACK.
3. Attacker never sends ACK.
4. Your timeout fires after ~30 seconds (or longer).
5. Attacker repeats millions of times.
6. Your server's SYN backlog is full; you can't accept legitimate connections.
```

This is a SYN flood attack. Mitigation:

- **SYN cookies**: Instead of allocating resources when a SYN arrives, encode the connection info in the initial sequence number. Only allocate resources after the client sends the ACK.
- **Rate limiting**: Limit the number of half-open connections (waiting for ACK) from a single source IP.
- **Firewall rules**: Block sources that send abnormally high rates of SYN packets.

#### Timeout-Based Amplification Attacks

DNS queries are small (a few bytes), but responses can be much larger (hundreds of bytes). An attacker can forge a DNS query with a spoofed source IP (the victim's IP) and send it to a DNS resolver. The resolver responds to the victim, amplifying the attacker's request by 10-100x:

```
1. Attacker sends: "What is the IP for example.com?" (50 bytes) with source IP = victim.
2. DNS resolver sends back: "The IP is 192.0.2.1 ..." (500 bytes) to victim.
3. Attacker repeats from many resolvers.
4. Victim is flooded with response traffic.
```

This is a DNS amplification attack. Mitigation:

- **Rate limiting**: Resolvers limit queries per source IP.
- **Response rate limiting (RRL)**: Resolvers refuse to answer identical queries from the same source within a time window.
- **DNSSEC**: Cryptographically signed DNS responses (adds computational cost but prevents spoofing).

#### Network Partition and Security

If your network partitions, an attacker could exploit the partition to create a split-brain scenario: the attacker controls one partition and tricks it into believing it's the legitimate master. This requires the attacker to forge packets or intercept routing, but is possible.

Mitigation:

- **Fencing tokens**: Before a leader makes decisions after a partition, require a fresh token (issued by an external service) that only the current leader can obtain.
- **Quorum requirements**: Require a majority of nodes (quorum) to agree before accepting writes. A partition with the minority cannot make decisions.
- **Monitoring and alerts**: Detect partitions quickly and alert operators.

!!! warning "Security Implication"
    Timeouts and retries are security mechanisms that must be carefully designed. Aggressive timeouts can be exploited for DoS. Overly lenient timeouts can be exploited for amplification attacks. Use rate limiting, SYN cookies, and cryptographic authentication to defend against network-based attacks.

---

### 11. Performance Implications

#### Latency Amplification Through Timeouts and Retries

If a request times out and is retried, the user experiences latency equal to the timeout duration plus the retry latency:

```
Timeout = 5 seconds
Retry latency = 1 second
Total user-visible latency = 5 + 1 = 6 seconds
```

If the service is slow (p95 latency is 4 seconds, p99 is 6 seconds), a 5-second timeout will have a false-positive rate on p99 requests. Some users will experience 5 + retried latency, totaling 6-10 seconds, which is even worse.

Better: use p99.9 or p99.99 for timeout, or use adaptive timeouts.

#### Retry Storms and Resource Exhaustion

If a service becomes overloaded and starts timing out requests, clients will retry. If all clients retry at the same time (synchronized), the resulting surge can push the service into total collapse:

```
Time 0: Service receives 1000 requests/sec. All complete within 100ms.
Time 1: One request takes 2 seconds (GC pause). 1 client retries.
Time 2: Service now receives 1001 requests/sec. Latency rises to 200ms.
Time 3: 10 more clients time out and retry. Service receives 1010 requests/sec.
Time 4: Service is overloaded. All requests timeout. All clients retry.
Time 5: Service receives 10,000 requests/sec (10x spike from retries).
Time 6: Service melts down. Recovery takes hours.
```

Mitigation:

- **Exponential backoff with jitter**: Spread retries over time, preventing synchronized surges.
- **Circuit breaker**: If error rate reaches a threshold, stop sending requests for a few seconds.
- **Bulkhead isolation**: Limit the number of concurrent requests to a service, so it can't be overwhelmed by retries.

#### Throughput vs. Latency Trade-offs

Aggressive timeouts (1-2 seconds) reduce p95/p99 latency but increase retry overhead. Conservative timeouts (10-30 seconds) reduce retries but increase p99/p99.9 latency. Measure both, and choose based on your SLA.

---

### 12. Scalability Discussion

#### Why Timeouts Become Critical as Systems Grow

At small scale (1 database server, 1 application server), timeouts barely matter: if the database is slow, you can SSH in and check the logs. But at large scale:

- **Millions of requests per second**: Even a 0.1% timeout rate means 1,000 timeouts per second. Each timeout consumes resources and may trigger a retry.
- **Hundreds of services**: A 5-second timeout per service, with 10 hops (A → B → C → ... → J), means 50 seconds of latency just from timeouts. Unacceptable.
- **Geographically distributed**: A request to a service in a different region could have 50-200ms base latency. A 5-second timeout is actually 25-100x the base latency, making timeouts very aggressive.

At scale, you need:

- **Adaptive timeouts** based on observed latencies.
- **Regional awareness**: Different timeouts for local vs. remote services.
- **Timeout budgets**: If a request hops through 5 services, allocate the total timeout budget (e.g., 1 second) across them: 200ms per hop.

#### Why Retries Become Dangerous as Systems Grow

A single client retry is harmless. But multiply by millions of clients, and retries can become a thundering herd:

```
1 million clients receive timeout simultaneously.
Each retries with 1-second delay.
1 second later, 1 million retry requests hit the service simultaneously.
Service, already overloaded, now receives 2x traffic.
Service melts down.
```

Mitigation:

- **Exponential backoff with jitter**: Each retry waits a random duration. Retries are spread out over 10-60 seconds instead of all arriving at once.
- **Circuit breaker pattern**: Once error rate exceeds a threshold, temporarily stop retrying. This allows the service to recover.

#### Scaling Across Regions

If your service spans multiple regions (e.g., us-west-2, eu-west-1, ap-southeast-1), the latency between regions is not zero:

- **us-west-2 to eu-west-1**: ~150 milliseconds (1.5 Gbps cross-Atlantic link).
- **us-west-2 to ap-southeast-1**: ~180 milliseconds.
- **Within a region** (zone to zone): ~1-5 milliseconds.

A 5-second timeout works for within-region requests but is overkill for cross-region (the base latency is already 150ms). Use regional timeouts:

```go
// Timeout depends on region.
func getTimeout(sourceRegion, destRegion string) time.Duration {
	switch {
	case sourceRegion == destRegion:
		return 1 * time.Second // local requests
	case sameContinent(sourceRegion, destRegion):
		return 5 * time.Second // inter-regional
	default:
		return 15 * time.Second // cross-continental
	}
}
```

```java
// Timeout depends on region.
Duration getTimeout(String sourceRegion, String destRegion) {
    if (sourceRegion.equals(destRegion)) {
        return Duration.ofSeconds(1);  // local requests
    } else if (sameContinent(sourceRegion, destRegion)) {
        return Duration.ofSeconds(5);  // inter-regional
    } else {
        return Duration.ofSeconds(15); // cross-continental
    }
}
```

```mermaid
graph LR
    A["Service Receives<br/>1000 req/sec"] --> B["p95 Latency<br/>100ms"]
    B --> C["1 Client<br/>Slow GC"]
    C --> D["Timeout<br/>Fires"]
    D --> E["1 Retry"]
    E --> F["1001 req/sec<br/>Load Increased"]
    F --> G["Latency 150ms"]
    G --> H["More Timeouts"]
    H --> I["Retry Storm"]
    I --> J["Service<br/>Collapse"]
    
    style J fill:#ff9999
```

*Figure: How a single client's GC pause cascades into service collapse*

---

### 13. Interview Expectations

#### Mid-Level Engineer (L4-L5)

**What they should know**:
- "What does TCP actually guarantee?" Answer: in-order delivery, no duplication, no corruption. But NOT bounded latency, delivery under partition, or atomicity.
- "How does TCP handle packet loss?" Answer: sequence numbers and retransmission. Sender maintains a timer; if no ACK arrives, it retransmits.
- "What's timeout ambiguity?" Answer: when you get no response, you can't tell if the remote crashed, the packet was lost, or the remote is slow. This is unavoidable in asynchronous systems.
- "How would you detect a dead server?" Answer: send a heartbeat every N seconds; if no response after K attempts, mark it dead. Tune N and K based on acceptable false-positive rate.

**What they might be asked to do**:
- Design a retry policy for a microservice call. (Answer should include exponential backoff, max retries, idempotency keys for safety.)
- Explain a cascading failure scenario. (Answer should include how timeouts amplified the problem, how retries created a retry storm, etc.)
- Tune timeout values for a system. (Answer should consider p95/p99 latency, GC pause times, and trade-offs between fast detection and false positives.)

#### Senior Engineer (L6) / Staff Level

**What they should know** (everything above, plus):
- [FLP impossibility result](https://www.the-paper-trail.org/post/2008-08-13-a-brief-tour-of-flp-impossibility/): Why deterministic consensus is impossible in asynchronous systems, and how practical systems work around it (partial synchrony, probabilistic methods).
- Consensus algorithms (Raft, Paxos) and how they prevent split-brain.
- Failure detection algorithms: gossip-based, adaptive timeout-based, quorum-based.
- Connection pooling and connection reuse: why creating new connections for each request is expensive, and how connection pools amortize the cost.

**What they should be able to reason about**:
- Design a production system that tolerates network partitions and handles 10,000+ req/sec with <100ms p99 latency. (Answer should include load balancing, connection pooling, adaptive timeouts, circuit breakers, metrics collection, and graceful degradation.)
- Analyze a production incident (given log data) and identify the root cause and recovery strategy. (Example: "Spike in timeout errors at 14:32 UTC, followed by spike in retry errors. Latency to database increased 10x. Probably GC pause on database; circuit breaker should have kicked in but didn't because threshold was too high.")
- Design a failure detection system for a datacenter with 1,000+ servers. (Answer should discuss trade-offs between centralized vs. gossip-based detection, false-positive rates, and detection latency.)

!!! interview "Interview Expectation — Mid-Level"
    You'll be asked to explain TCP's guarantees and limitations, design retry policies, and analyze cascading failures. Be concrete: mention specific timeout values, explain why exponential backoff is better than immediate retry, and consider edge cases like idempotency.

!!! interview "Interview Expectation — Staff Level"
    You'll be asked to design a system that's resilient to partial failures, design the monitoring/alerting to detect problems quickly, and reason about the trade-offs (latency vs. availability, consistency vs. partition tolerance). Be quantitative: "p95 latency 50ms, p99 150ms, timeout 500ms to capture p99.9; retries use exponential backoff up to 10 seconds; circuit breaker trips if 5% of requests fail; detection latency is 2-5 seconds."

---

### 14. Real-World Systems

#### Kubernetes Service Discovery

Kubernetes provides a DNS-based service discovery mechanism. When you deploy a service (e.g., `payment-service`), Kubernetes creates a DNS A record pointing to the service IP. Pods in the cluster can `curl http://payment-service:8080/charge` without knowing which backend pod is handling requests.

**How it handles network unreliability**:
- **Health checks**: Each pod has a liveness probe (e.g., HTTP GET on `/health` every 10 seconds). If the probe fails 3 times, Kubernetes marks the pod as unhealthy and removes it from the service endpoint list.
- **DNS caching**: CoreDNS (the default Kubernetes DNS resolver) caches results with a default TTL of 30 seconds. This reduces load on the kube-apiserver but means changes take up to 30 seconds to propagate.
- **Connection draining**: When a pod is shutting down, Kubernetes waits for existing connections to close (grace period: 30 seconds) before forcefully terminating it.

**Timeouts in Kubernetes**:
- Default HTTP client timeout in most Kubernetes controllers: 30 seconds.
- Readiness probe timeout: 1 second (if the probe doesn't respond within 1 second, the pod is not ready).
- Liveness probe timeout: 1 second (if the probe fails 3 times, the pod is restarted).

#### Google Spanner

Spanner is Google's globally distributed database. It addresses network unreliability through:

- **Replication**: Every piece of data is replicated across 3+ datacenters. If one datacenter is unreachable, the system can still proceed.
- **Quorum reads/writes**: A write is acknowledged only after a majority (quorum) of replicas have persisted it. This guarantees that if a network partition occurs, the partition with the majority can continue serving.
- **True time**: Spanner uses GPS and atomic clocks to bound clock skew between servers. This allows it to assign global timestamps to transactions and guarantee consistency across regions. <!-- PROOFREADER FLAG: original text referenced "Chapter 19" for TrueTime coverage, but this book has far fewer chapters (see STYLE_GUIDE.md's reference to a 9-chapter volume) and no chapter numbers/titles beyond this one have been assigned yet. Removed the specific chapter reference rather than guessing a number; replace with a correct forward reference once the chapter covering clock synchronization exists. -->

- **Timeout tuning**: Spanner uses adaptive timeouts based on observed RTT to each replica. If a replica is slow, Spanner reduces the timeout and considers it dead sooner.

#### Netflix Hystrix (Circuit Breaker Pattern)

Hystrix is a library (now in maintenance mode, but the patterns live on) that prevents cascading failures through:

- **Circuit breaker**: If a service returns >50% errors, "trip" the circuit (stop sending requests for 10 seconds). This prevents retry storms.
- **Timeout**: Default 1 second per request; configurable per service.
- **Bulkhead isolation**: Limit the number of concurrent requests to each service. If a service is slow, only N requests will be queued; the rest fail immediately (fast fail instead of slow timeout).
- **Retry**: Retry immediately if the error is transient (timeout, connection refused); don't retry if the error is permanent (HTTP 400, 404).

```java
// Example: Hystrix-style circuit breaker in Java
HystrixCommandProperties.Setter()
    .withExecutionTimeoutInMilliseconds(1000)  // 1-second timeout
    .withCircuitBreakerErrorThresholdPercentage(50)  // Trip if >50% fail
    .withCircuitBreakerSleepWindowInMilliseconds(10000)  // 10-second recovery
    .withExecutionIsolationThreadPoolKeyOverride("payment-service");
```

```go
// Equivalent configuration in Go using sony/gobreaker.
cb := gobreaker.NewCircuitBreaker(gobreaker.Settings{
	Name:    "payment-service",
	Timeout: 10 * time.Second, // 10-second recovery (open -> half-open)
	ReadyToTrip: func(c gobreaker.Counts) bool {
		// Trip if >50% of at least 20 requests failed.
		total := c.Requests
		failureRatio := float64(c.TotalFailures) / float64(total)
		return total >= 20 && failureRatio > 0.5
	},
})
// Per-call 1-second timeout is applied inside the wrapped function via context.
_, err := cb.Execute(func() (any, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 1*time.Second)
	defer cancel()
	return callPaymentService(ctx)
})
```

---

### 15. Code Walkthrough

This section implements the three patterns that recur throughout the chapter —
retry with backoff, bounded timeouts with cancellation, and a circuit breaker —
in both Go and Java, so you can map each idea onto whichever runtime you work in.

#### Retry Logic with Exponential Backoff and Jitter

The core idea: retry transient failures, back off exponentially so a struggling
service can recover, add jitter so a fleet of clients doesn't retry in lockstep,
and *never* retry a permanent (4xx) error or a non-idempotent request without an
idempotency key.

```go
package main

import (
	"errors"
	"fmt"
	"math/rand"
	"net/http"
	"strings"
	"time"

	"github.com/google/uuid"
)

// permanent wraps an error that must NOT be retried (e.g. an HTTP 4xx).
type permanent struct{ err error }

func (p permanent) Error() string { return p.err.Error() }
func (p permanent) Unwrap() error { return p.err }

// withRetries runs fn with exponential backoff + jitter, stopping early on a
// permanent error. fn is called up to maxRetries+1 times.
func withRetries(fn func() error, maxRetries int) error {
	backoff := 100 * time.Millisecond
	const maxBackoff = 10 * time.Second
	var lastErr error

	for attempt := 0; attempt <= maxRetries; attempt++ {
		lastErr = fn()
		if lastErr == nil {
			return nil
		}
		var p permanent
		if errors.As(lastErr, &p) {
			return lastErr // client error: don't retry
		}
		if attempt == maxRetries {
			break
		}
		// Jitter: randomize backoff by ±20% to avoid a thundering herd.
		jitter := time.Duration((rand.Float64()*0.4 - 0.2) * float64(backoff))
		if sleep := backoff + jitter; sleep < maxBackoff {
			time.Sleep(sleep)
		} else {
			time.Sleep(maxBackoff)
		}
		if backoff *= 2; backoff > maxBackoff {
			backoff = maxBackoff
		}
	}
	return fmt.Errorf("retries exhausted: %w", lastErr)
}

// callPaymentService charges an amount with automatic retries and an
// idempotency key so a retried-but-already-processed charge is deduplicated.
//
// Complexity: Time O(1) on success, O(sum of backoffs) on retries; Space O(1).
func callPaymentService(client *http.Client, amount float64, idempotencyKey string) error {
	if idempotencyKey == "" {
		idempotencyKey = uuid.NewString()
	}
	body := fmt.Sprintf(`{"amount": %.2f, "idempotency_key": %q}`, amount, idempotencyKey)

	return withRetries(func() error {
		resp, err := client.Post("http://payment-service:8080/charge",
			"application/json", strings.NewReader(body))
		if err != nil {
			return err // transient network/timeout error: retry
		}
		defer resp.Body.Close()
		switch {
		case resp.StatusCode == http.StatusOK:
			return nil
		case resp.StatusCode >= 500:
			return fmt.Errorf("server error: %d", resp.StatusCode) // retryable
		default:
			return permanent{fmt.Errorf("client error: %d", resp.StatusCode)} // 4xx: no retry
		}
	}, 3)
}
```

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;

public class RetryClient {
    private static final long MAX_BACKOFF_MS = 10_000;

    /** Marks an error that must NOT be retried (e.g. an HTTP 4xx). */
    static class PermanentException extends Exception {
        PermanentException(String msg) { super(msg); }
    }

    /**
     * Run the action with exponential backoff + jitter, stopping early on a
     * permanent error. The action is attempted up to maxRetries+1 times.
     *
     * Complexity: Time O(1) on success, O(sum of backoffs) on retries; Space O(1).
     */
    <T> T withRetries(Callable<T> action, int maxRetries) throws Exception {
        long backoffMs = 100;
        Exception lastError = null;

        for (int attempt = 0; attempt <= maxRetries; attempt++) {
            try {
                return action.call();
            } catch (PermanentException e) {
                throw e; // client error: don't retry
            } catch (Exception e) {
                lastError = e;
                if (attempt == maxRetries) break;
                // Jitter: randomize backoff by ±20% to avoid a thundering herd.
                double jitter = (ThreadLocalRandom.current().nextDouble() * 0.4) - 0.2;
                long sleep = Math.min((long) (backoffMs * (1 + jitter)), MAX_BACKOFF_MS);
                Thread.sleep(sleep);
                backoffMs = Math.min(backoffMs * 2, MAX_BACKOFF_MS);
            }
        }
        throw new Exception("retries exhausted", lastError);
    }

    /** Charge an amount with retries and an idempotency key for safe dedup. */
    String callPaymentService(HttpClient client, double amount, String idempotencyKey)
            throws Exception {
        String key = (idempotencyKey != null) ? idempotencyKey : UUID.randomUUID().toString();
        String body = String.format("{\"amount\": %.2f, \"idempotency_key\": \"%s\"}", amount, key);

        return withRetries(() -> {
            HttpRequest req = HttpRequest.newBuilder()
                    .uri(URI.create("http://payment-service:8080/charge"))
                    .timeout(Duration.ofSeconds(2)) // 2-second timeout per attempt
                    .POST(HttpRequest.BodyPublishers.ofString(body))
                    .build();
            HttpResponse<String> resp = client.send(req, HttpResponse.BodyHandlers.ofString());
            int sc = resp.statusCode();
            if (sc == 200) return resp.body();
            if (sc >= 500) throw new IOException("server error: " + sc); // retryable
            throw new PermanentException("client error: " + sc);         // 4xx: no retry
        }, 3);
    }
}
```

**Complexity Analysis**: With a 2-second per-attempt timeout and 100ms base
backoff, a successful request costs ~2s; each additional retry adds roughly
`timeout + backoff` (~2.1s, ~2.2s, ~2.4s). Three exhausted retries take ~8.7s
total. Space is O(1). At scale (1M req/sec), even a 1% failure rate means 10,000
retries/sec — jitter is what stops them from arriving as one synchronized spike.

#### Timeout and Cancellation

A timeout bounds how long you wait; cancellation propagates "stop, I've given up"
down the call chain so you don't leak work. Go expresses both with a `context`;
Java bounds a blocking socket call by running it in an executor and interrupting
the task via its `Future`.

```go
package main

import (
	"context"
	"errors"
	"fmt"
	"net/http"
	"time"
)

// CallRemoteService makes an HTTP request bounded by a timeout and cancellable
// via the parent context (e.g. if the caller gives up first, ctx is cancelled).
func CallRemoteService(ctx context.Context, url string, timeout time.Duration) (string, error) {
	ctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return "", fmt.Errorf("failed to create request: %w", err)
	}

	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		// Distinguish a timeout from other transport failures.
		if errors.Is(ctx.Err(), context.DeadlineExceeded) {
			return "", fmt.Errorf("request timeout after %v", timeout)
		}
		return "", fmt.Errorf("request failed: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		return "", fmt.Errorf("unexpected status code: %d", resp.StatusCode)
	}
	return fmt.Sprintf("Status: %d", resp.StatusCode), nil
}
```

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class TimeoutClient {

    /**
     * Bound a blocking socket exchange with separate connect and read timeouts,
     * and make the whole call cancellable via a Future (interrupt on timeout).
     *
     * Complexity: Time O(1) on success; Space O(1) per call, O(numThreads) for
     * the executor backing it.
     */
    String callWithTimeout(ExecutorService executor, String host, int port,
                           String request, int timeoutMs) throws Exception {
        Future<String> future = executor.submit(() -> {
            try (Socket socket = new Socket()) {
                // new Socket() does NOT connect in the constructor, so connect
                // time can be bounded separately from read time.
                socket.connect(new InetSocketAddress(host, port), timeoutMs); // connect
                socket.setSoTimeout(timeoutMs);                               // read

                socket.getOutputStream().write(request.getBytes(StandardCharsets.UTF_8));
                socket.getOutputStream().flush();

                byte[] buffer = new byte[4096];
                int n = socket.getInputStream().read(buffer);
                return new String(buffer, 0, n, StandardCharsets.UTF_8);
            }
        });

        try {
            return future.get(timeoutMs + 100L, TimeUnit.MILLISECONDS);
        } catch (TimeoutException e) {
            future.cancel(true); // interrupt the blocked task
            throw new SocketTimeoutException("Socket operation timed out");
        }
    }
}
```

**Complexity Analysis**: Both are O(1) time on success (one round trip) and O(1)
space per call. The Go version adds no threads — cancellation unwinds the
goroutine servicing the request. The Java version pays O(numThreads) for its
executor; at 1M req/sec a fixed 10-thread pool is the bottleneck, so pair it with
connection pooling (keep-alive) to amortize the 100–200ms connection setup.

#### Circuit Breaker

Once a dependency is clearly failing, retries and timeouts only pile on load. A
circuit breaker "opens" after N consecutive failures, fails fast for a cooldown
window, then allows a trial call (half-open) to test recovery.

```go
package main

import (
	"errors"
	"sync"
	"time"
)

// CircuitBreaker stops calling a failing dependency so it can recover.
type CircuitBreaker struct {
	mu              sync.Mutex
	maxFailures     int
	resetTimeout    time.Duration
	failures        int
	lastFailureTime time.Time
	open            bool
}

func NewCircuitBreaker(maxFailures int, resetTimeout time.Duration) *CircuitBreaker {
	return &CircuitBreaker{maxFailures: maxFailures, resetTimeout: resetTimeout}
}

func (cb *CircuitBreaker) Call(fn func() error) error {
	cb.mu.Lock()
	defer cb.mu.Unlock()

	if cb.open {
		if time.Since(cb.lastFailureTime) > cb.resetTimeout {
			cb.open = false // half-open: allow one trial call
			cb.failures = 0
		} else {
			return errors.New("circuit breaker is open")
		}
	}

	if err := fn(); err != nil {
		cb.failures++
		cb.lastFailureTime = time.Now()
		if cb.failures >= cb.maxFailures {
			cb.open = true
		}
		return err
	}
	cb.failures = 0 // success resets the count
	return nil
}
```

```java
import java.util.concurrent.Callable;

/** CircuitBreaker stops calling a failing dependency so it can recover. */
public class CircuitBreaker {
    private final int maxFailures;
    private final long resetTimeoutMs;
    private int failures = 0;
    private long lastFailureTime = 0;
    private boolean open = false;

    public CircuitBreaker(int maxFailures, long resetTimeoutMs) {
        this.maxFailures = maxFailures;
        this.resetTimeoutMs = resetTimeoutMs;
    }

    public synchronized <T> T call(Callable<T> fn) throws Exception {
        if (open) {
            if (System.currentTimeMillis() - lastFailureTime > resetTimeoutMs) {
                open = false; // half-open: allow one trial call
                failures = 0;
            } else {
                throw new IllegalStateException("circuit breaker is open");
            }
        }
        try {
            T result = fn.call();
            failures = 0; // success resets the count
            return result;
        } catch (Exception e) {
            failures++;
            lastFailureTime = System.currentTimeMillis();
            if (failures >= maxFailures) {
                open = true;
            }
            throw e;
        }
    }
}
```

**Complexity Analysis**: Each `Call` is O(1) time and O(1) space. Both versions
guard shared state (Go with a mutex, Java with `synchronized`) so many callers
can share one breaker per dependency. The breaker turns a slow, timeout-driven
failure (waiting the full timeout on every call) into an immediate rejection
while the dependency is down — which is exactly what stops a retry storm from
cascading.

### 16. Exercises

#### [Beginner] Exercise 1: TCP Handshake and Reliability

You want to send a file from server A to server B over TCP. Draw the sequence of packets involved in:
1. Connection establishment (three-way handshake).
2. File transmission (one packet).
3. Acknowledgment.
4. Connection teardown.

Then, for each step, identify what could go wrong (packet loss, delay, etc.) and how TCP handles it.

---

#### [Beginner] Exercise 2: Timeout Ambiguity

You send a request to a microservice and get no response after 5 seconds. Your timeout fires. List all possible reasons why you got no response, and for each reason, determine whether retrying the request is safe.

---

#### [Intermediate] Exercise 3: Designing a Retry Policy

You have a microservice that processes payments. The service has:
- p95 latency: 100ms
- p99 latency: 500ms
- Error rate: 0.5% (0.5% of requests fail)

Design a retry policy including:
1. Timeout value (justify your choice).
2. Max retry attempts.
3. Backoff strategy (exponential, linear, immediate?).
4. How you'll detect permanent vs. transient failures.

---

#### [Intermediate] Exercise 4: Cascading Failures

Draw a diagram (or describe) how a timeout + retry storm can cascade:
1. Service A calls Service B.
2. Service B becomes slow (GC pause).
3. Requests from A to B time out.
4. A retries.
5. Retries overwhelm B further.
6. More timeouts.
7. (What happens next? How do you break the cycle?)

---

#### [Intermediate] Exercise 5: Network Partition Scenario

Your distributed system has 5 nodes (A, B, C, D, E). A network partition occurs: {A, B} can communicate with each other but not with {C, D, E}.

1. Describe what each partition detects (which nodes appear dead?).
2. If each partition has a leader, what happens to writes?
3. How would a quorum-based consensus (like Raft) handle this?
4. What recovery mechanism would you use to merge the partitions?

---

#### [Advanced] Exercise 6: Failure Detection Algorithms

Compare three failure detection methods:

1. **TCP Keepalive**: Send keepalive packet every 10 seconds; if no ACK after 3 attempts, mark node dead.
2. **Application Heartbeat**: Send "are you alive?" message every 1 second; if no response after 3 attempts, mark node dead.
3. **Gossip-based Detection**: Each node talks to 3 random peers every 100ms; if a peer reports another node as dead, increment failure count.

For each method:
- How long to detect a crash?
- False-positive rate (marking a slow node as dead)?
- Network overhead?
- CPU overhead?
- When would you use each?

---

#### [Advanced] Exercise 7: Timeout Configuration for Multi-Hop Requests

You have a request that hops through 5 services:

```
Client → API Gateway → Auth Service → Payment Service → Database → Cache
```

Latencies:
- Client to Gateway: ~10ms
- Gateway to Auth: ~20ms
- Auth to Payment: ~50ms
- Payment to Database: ~30ms
- Database to Cache: ~5ms

If the total timeout is 500ms, how would you allocate it across the 5 hops? Explain your reasoning.

---

#### [Staff] Exercise 8: Designing a Resilient Global System

You're designing a system that serves users globally (US, Europe, Asia). Design the timeout, retry, and failure detection policies for:

1. **Local requests** (within the same region).
2. **Inter-regional requests** (US to Europe, ~150ms RTT).
3. **Timeouts during network congestion** (latency suddenly 10x normal).
4. **Cascading failure prevention** (how do you detect and break retry storms?).
5. **Metrics** (what would you measure to detect problems?).

Your design should target:
- p99 latency < 200ms for local, < 500ms for remote.
- Availability > 99.9%.
- False-positive rate for crash detection < 0.1%.

---

### 17. Solutions & Discussion

#### Solution 1: TCP Handshake and Reliability

**Handshake** (SYN, SYN-ACK, ACK):
```
Client → Server: SYN (seq=1000)
Server → Client: SYN-ACK (seq=2000, ack=1001)
Client → Server: ACK (seq=1001, ack=2001)
```

If the SYN is lost, the client will timeout after 1 second and retry (exponential backoff). If the SYN-ACK is lost, the server's timer fires and it retransmits. If the ACK is lost, the connection is still established from the server's perspective (it's in ESTABLISHED state after SYN-ACK); the server will eventually detect the "dead" client through a timeout when trying to send data.

**File transmission** (send 1MB file):
```
Client → Server: Segment 1 (seq=1001, 1400 bytes of file)
Server → Client: ACK (ack=2401)
Client → Server: Segment 2 (seq=2401, 1400 bytes)
Server → Client: ACK (ack=3801)
... (repeat ~700 times for 1MB)
```

**Possible failures**:
- Segment gets lost: Client timeout fires, retransmits.
- ACK gets lost: Client timeout fires, but retransmission will fail (connection refused). Client detects crash and fails over.
- Server crashes mid-file: Client timeout fires, but retransmission will fail (connection refused). Client detects crash and fails over.

---

#### Solution 2: Timeout Ambiguity

**Possible reasons for no response**:

1. **Remote crashed**: Retrying is correct (the crash might be transient).
2. **Network lost request packet**: Retrying is correct (transient packet loss).
3. **Remote is slow**: Retrying is wrong (the remote is still processing; your retry adds more load).
4. **Remote processed request but crashed before sending response**: Retrying is wrong (double-executes the request, causing data corruption).
5. **Response packet was lost**: Retrying is correct **only if the request was idempotent** (retrying doesn't cause double-execution).

**Safe retry pattern**:
- Use idempotency keys: every request includes a unique UUID.
- Server deduplicates: if it receives a request with the same UUID, it returns the cached result instead of re-executing.
- This makes all retries safe, regardless of which of the 5 scenarios occurred.

---

#### Solution 3: Designing a Retry Policy

**Timeout**: p99 latency is 500ms, so use p99.9 or a safety multiplier. Recommend **1 second** (2x the p99). This captures p99.9 latencies but not p99.99.

**Max retry attempts**: For a payment service, you want fast recovery. **3 retries** means up to 1s + 0.1s + 1s + 0.2s + 1s = 3.3 seconds total latency. Acceptable.

**Backoff strategy**: Start with 100ms, double each time: 100ms, 200ms, 400ms. Cap at 1 second to avoid excessive delays. This balances fast recovery with preventing thundering herd.

**Detect permanent vs. transient**:
- HTTP 4xx errors (bad request, not found, conflict): permanent, don't retry.
- HTTP 5xx errors (internal server error): transient, retry.
- Network errors (connection refused, timeout): transient, retry.
- HTTP 429 (rate limited): special case, retry with longer backoff.

---

#### Solution 4: Cascading Failures

**Diagram**:
```
Time 0: A sends request to B. B responds in 100ms. Success.

Time 1: B hits GC pause. A's request times out at 1s. A retries.
        A now has 2 requests in-flight to B.

Time 2: B recovers from GC. It processes both requests. But now it's 
        slightly slower (GC cleaned up garbage, CPU cache is cold).
        Latency is now 200ms.

Time 3: More clients (C, D, E) are also calling B. They also experience
        the 200ms latency. Some timeout and retry.
        B is now receiving more requests than it can handle.

Time 4: B's queue builds up. All new requests timeout immediately.
        Cascading failure: all clients retry aggressively.

Time 5: B melts down. Recovery can take hours if B doesn't implement
        admission control (rejecting new requests) or backpressure.
```

**How to break the cycle**:
- **Circuit breaker**: After 50% error rate for 30 seconds, open the circuit. Stop sending requests for 10 seconds. Allow B to recover.
- **Bulkhead isolation**: Limit concurrent requests to B to 100. After 100, new requests fail immediately (fast fail) instead of queuing and timing out.
- **Backpressure**: If B's queue is full, return a "service busy" error instead of queueing. Clients back off.
- **Load shedding**: Drop low-priority requests (e.g., analytics, logging) to prioritize high-priority requests (payments).

---

#### Solution 5: Network Partition Scenario

**Partition {A, B} vs. {C, D, E}**:

- From A and B's perspective: C, D, E appear to have crashed (no packets received).
- From C, D, E's perspective: A, B appear to have crashed.

**If each partition elects a leader**:
- Partition {A, B} might elect A as leader. A accepts writes, increments version.
- Partition {C, D, E} might elect C as leader. C accepts writes, increments version.
- After partition heals, you have two conflicting versions: A's and C's. **This is split-brain**, a data consistency violation.

**Quorum-based consensus (Raft)**:
- Partition {A, B} has 2 nodes (out of 5). It's not a majority.
- Partition {C, D, E} has 3 nodes (out of 5). It's a majority.
- Only the partition with a majority can elect a leader. Partition {C, D, E} elects leader C.
- Partition {A, B} cannot elect a leader (cannot reach majority). Writes are rejected.
- After partition heals, A and B sync to C's version.

**Recovery mechanism**:
- When partition heals (network link is restored), nodes detect new peers.
- New peers have newer term numbers (C's term is higher than A's).
- A and B revert to follower state and sync C's log.
- Split-brain is prevented.

---

#### Solution 6: Failure Detection Algorithms

| Method | Detection Time | False-Positive Rate | Network Overhead | CPU Overhead | Use Case |
|--------|---|---|---|---|---|
| TCP Keepalive (10s heartbeat) | ~30s (3 retries × 10s) | ~1-2% | ~1 pkt/10s per connection | Minimal | Long-lived connections; tolerate slow detection |
| App Heartbeat (1s heartbeat) | ~3s (3 retries × 1s) | ~0.1% | ~1 pkt/sec per connection | Low | Critical services; need fast detection |
| Gossip-based (100ms gossip) | ~1-2s (log n rounds) | <0.01% | ~3 pkt/100ms per node (sparse) | Medium | Large clusters; probabilistic detection |

**When to use each**:
- **TCP Keepalive**: Default for most connections; no extra code needed.
- **App Heartbeat**: When detection speed matters (< 10 seconds).
- **Gossip-based**: When you have many nodes (>100) and need fast detection without centralized coordinator.

---

#### Solution 7: Timeout Allocation for Multi-Hop Requests

**Total timeout**: 500ms (given).

**Base latencies** (sum): 10 + 20 + 50 + 30 + 5 = 115ms.

**Allocation strategy**:
- Allocate 2x base latency per hop to account for delays and retries:
  - Client to Gateway: 10ms → 20ms (2x)
  - Gateway to Auth: 20ms → 40ms (2x)
  - Auth to Payment: 50ms → 100ms (2x)
  - Payment to Database: 30ms → 60ms (2x)
  - Database to Cache: 5ms → 10ms (2x)
  - **Total: 230ms** (less than 500ms budget).

- Remaining budget: 500 - 230 = 270ms. Distribute to high-latency hops:
  - Auth to Payment (highest): allocate 100ms → 200ms.
  - Payment to Database: allocate 60ms → 100ms.
  - Total: 20 + 40 + 200 + 100 + 10 = 370ms.

- Remaining 130ms: hold in reserve for worst-case scenarios (GC pauses, congestion).

**Implementation**:
```go
type hop struct {
	name        string
	baseLatency time.Duration
}

func callWithTimeoutBudget(budget time.Duration, path []hop) error {
	var totalBase time.Duration
	for _, h := range path {
		totalBase += h.baseLatency
	}
	for _, h := range path {
		// 2x base latency plus an equal share of the leftover budget.
		perHop := 2*h.baseLatency + (budget-2*totalBase)/time.Duration(len(path))
		start := time.Now()
		if err := callService(h.name, perHop); err != nil {
			return err
		}
		budget -= time.Since(start)
	}
	return nil
}
```

```java
record Hop(String name, long baseLatencyMs) {}

void callWithTimeoutBudget(long budgetMs, List<Hop> path) throws Exception {
    long totalBase = path.stream().mapToLong(Hop::baseLatencyMs).sum();
    for (Hop h : path) {
        // 2x base latency plus an equal share of the leftover budget.
        long perHopMs = (h.baseLatencyMs() * 2) + (budgetMs - totalBase * 2) / path.size();
        long start = System.currentTimeMillis();
        callService(h.name(), perHopMs);
        budgetMs -= (System.currentTimeMillis() - start);
    }
}
```

---

#### Solution 8: Designing a Resilient Global System

**Design**:

1. **Timeout configuration**:
   - Local (within region): p99 latency + 100ms margin = ~100-200ms
   - Inter-regional (US-Europe): p99 latency + 100ms margin = ~250ms
   - Adaptive: observe actual p99.9 and adjust every 10 seconds

2. **Retry policy**:
   - Exponential backoff: 10ms, 20ms, 40ms, ..., max 2000ms
   - Max retries: 3 for transient errors (timeout, 5xx), 0 for permanent errors (4xx)
   - Jitter: ±20% of backoff to prevent thundering herd

3. **Cascading failure prevention**:
   - Circuit breaker: open if error rate > 10% for 10 seconds
   - Bulkhead: max 100 concurrent requests per downstream service
   - Load shedding: drop requests if queue > 50 pending

4. **Metrics**:
   - Latency percentiles (p50, p95, p99, p99.9) per service pair
   - Error rate (4xx, 5xx) per service
   - Retry rate and success-after-retry rate
   - Circuit breaker state (open/closed) per service
   - Connection pool utilization

5. **Target metrics**:
   - Local p99: 150ms (base ~50ms + 100ms timeout margin)
   - Remote p99: 400ms (base ~150ms + 250ms timeout margin)
   - Availability: 99.9% (downtime budget 43 seconds/month)
   - False-positive crash detection: <0.1% (one false positive per 1000 requests)

---

### 18. Further Reading

- [RFC 793 — Transmission Control Protocol](https://www.ietf.org/rfc/rfc793.txt): The TCP specification. Dense but authoritative.
- [RFC 6298 — Computing TCP's Retransmission Timer](https://datatracker.ietf.org/doc/html/rfc6298): The algorithm every TCP implementation uses for RTO calculation.
- [Saltzer, Reed, Clark — End-to-End Arguments in System Design (1984)](https://web.mit.edu/saltzer/www/publications/endtoend/endtoend.pdf): Seminal paper explaining why lower-layer reliability is insufficient.
- [Fischer, Lynch, Paterson — Impossibility of Distributed Consensus with One Faulty Process (1985)](https://www.the-paper-trail.org/post/2008-08-13-a-brief-tour-of-flp-impossibility/): The FLP impossibility result and implications.
- [Fallacies of Distributed Computing](https://en.wikipedia.org/wiki/Fallacies_of_distributed_computing): Wikipedia article on the eight fallacies and later extensions.
- [Colin Scott's Latency Visualization](https://colin-scott.github.io/personal_website/research/interactive_latency.html): Interactive tool showing latency across different timescales.
- [Latency Numbers Every Programmer Should Know (2025 update)](https://martinkalema.github.io/latency-numbers/): Modern latency reference with updates.
- [Cloudflare Incident Report, August 21, 2025](https://blog.cloudflare.com/cloudflare-incident-on-august-21-2025/): Real-world example of cascading failure due to network congestion and peering link saturation.
- [AWS Post-Event Summary, October 19–20, 2025](https://aws.amazon.com/message/101925/): AWS's own account of the DynamoDB DNS race condition that took down much of us-east-1.
- [Google Cloud Incident Report, June 12, 2025](https://status.cloud.google.com/incidents/ow5i3PPK96RduMcb1SsW): Google's own account of the Service Control outage caused by a policy update containing blank fields.

---

### 19. Summary

- **The network is not reliable**. TCP provides ordered, duplicate-free, corruption-free delivery under normal conditions, but cannot guarantee bounded latency or delivery under partitions.

- **Timeout ambiguity is fundamental**. When you receive no response, you cannot distinguish between a crashed node, lost packet, slow node, or lost response. Your system must make a guess (assume synchrony) or use external coordination (quorum consensus).

- **End-to-end reliability must be implemented by applications**, not just the network layer. Use idempotency keys, deduplication, and application-level verification.

- **The eight fallacies of distributed computing** (network is reliable, latency is zero, bandwidth is infinite, network is secure, topology is static, one administrator, transport is free, network is homogeneous) are pitfalls to avoid.

- **Crash failures, network partitions, and Byzantine failures require different defenses**. Most systems tolerate crashes and partitions; Byzantine-fault-tolerant systems are rare and expensive.

- **Timeouts must be tuned carefully**. Short timeouts enable fast failure detection but cause false positives. Long timeouts are safe but detect failures slowly. Use adaptive timeouts based on observed latencies.

- **Retry storms cascade failures**. Combine exponential backoff, jitter, circuit breakers, and bulkhead isolation to prevent retry storms from overwhelming a slow service.

- **Real-world outages (Cloudflare, AWS, Google Cloud) demonstrate that network failures interact with retry logic and timeout configuration**. A single customer's traffic surge, combined with half-capacity peering and TCP retransmissions, cascades into hours of downtime.

- **At scale, every 0.1% of timeouts becomes thousands of retries per second**. Coordinating these retries (jitter, backoff) is essential.

- **Observability is critical**: measure latency percentiles, error rates, retry counts, and circuit breaker state. Without metrics, you cannot diagnose cascading failures quickly.

---

### 20. Challenge Project

**Build a distributed cache client with automatic failover and retry logic.**

**Scope** (one weekend):

**Requirements**:
1. Implement a cache client that connects to a cluster of cache servers (Redis, Memcached, or custom).
2. If one server is unreachable, automatically failover to another.
3. Use exponential backoff + jitter for retries.
4. Implement a circuit breaker: if error rate exceeds 10%, open the circuit for 10 seconds.
5. Measure and log: latency percentiles (p50, p95, p99), error rate, retry rate, circuit breaker state.

**Deliverables**:
- Source code (Go or Java).
- Unit tests covering: normal operation, single server failure, partial partition (can reach some servers but not others), cascading failures (multiple servers slow).
- A README explaining the design (timeout values, retry strategy, failure modes handled).
- Performance report: latency, throughput, and false-positive rate under different network conditions (use `tc netem` to simulate packet loss and latency).

**Bonus**:
- Implement adaptive timeouts (adjust based on observed p99.9 latency).
- Add metrics export (Prometheus format) so you can graph latency/errors over time.
- Build a simulator showing how retry storms cascade and how your circuit breaker prevents them.

**Hints**:
- Use Go `go-redis` or Java `Lettuce`/`Jedis`; all support connection pools and timeouts out of the box.
- Use `testing` (Go) or JUnit (Java) for unit tests.
- For failure simulation, use `tc netem` (Linux) or Docker's networking mode to drop packets.
- Challenge yourself: can you achieve <100ms p99 latency with a 50ms network RTT and 0.1% packet loss?
