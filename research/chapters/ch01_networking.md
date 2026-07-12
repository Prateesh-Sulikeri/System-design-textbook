## Chapter 1: The Network Is Not Reliable

### Learning Objectives

By the end of this chapter, you will be able to:

- Explain what actually happens on the wire during a TCP connection's life — handshake, congestion control, flow control, and teardown — and reason about why a slow API call might be a network problem, not a code problem.
- Choose between TCP, UDP, and QUIC for a given system based on their actual delivery, ordering, and head-of-line blocking guarantees, not folklore.
- Walk through a DNS resolution end to end, explain how TTLs and anycast are used for load balancing and failover, and diagnose stale-DNS incidents.
- Explain why HTTP evolved from 1.0 to 1.1 to 2 to 3, what specific pain each version fixed, and what new pain it introduced.
- Describe the TLS 1.3 handshake, explain why it's faster than TLS 1.2, and know what a backend engineer needs to configure correctly at a load balancer or service mesh boundary.
- Write and reason about raw socket code in Python, Go, and Java, and explain what breaks when you go from 10 connections to 100,000.

### Prerequisites

General programming literacy: you should be comfortable with functions, threads/processes, and reading code in at least one C-family language. No prior networking or distributed systems knowledge is assumed — that's what this chapter builds. You should know what an IP address and a port number are, conceptually, and have used curl or a browser dev tools network tab at least once.

### 1. Historical Background

In 1994, L. Peter Deutsch, a Sun Microsystems Fellow, wrote down a list of assumptions that he watched engineer after engineer make about distributed systems — assumptions that were false every time, and that cost real money and real outages every time. Bill Joy and Dave Lyon had already identified four of them; James Gosling, the creator of Java, added an eighth around 1997. The list became known as the [Fallacies of Distributed Computing](https://en.wikipedia.org/wiki/Fallacies_of_distributed_computing), and fallacy number one is the title of this chapter: "the network is reliable."

That fallacy exists because the alternative — designing every system as if the network *can and will* fail — is more work, and humans default to the easier mental model. This chapter is about replacing that easier mental model with the real one, in enough technical depth that you can predict how a network will misbehave before it does, in production, at 3 a.m.

The internet's plumbing was not born TCP/IP. Early networking research in the 1960s and 70s (ARPANET, running the Network Control Program) assumed a fairly homogeneous, trusted set of hosts. The protocol that replaced NCP came out of a 1974 paper by Vint Cerf and Bob Kahn, "A Protocol for Packet Network Intercommunication," which proposed splitting the problem into two protocols: one for reliable, ordered byte streams (TCP) and one for addressing and routing packets across heterogeneous networks (IP). ARPANET fully cut over from NCP to TCP/IP on January 1, 1983 — a date network engineers still refer to as "flag day," because there was no graceful migration path; every host had to switch at once or stop talking to the network.

TCP itself was formally specified in [RFC 793](https://datatracker.ietf.org/doc/html/rfc9293) in 1981. That specification, patched by dozens of follow-on RFCs over four decades (congestion control, selective acknowledgment, window scaling, security hardening), was finally consolidated into a single modern document, [RFC 9293](https://datatracker.ietf.org/doc/html/rfc9293), published in August 2022. If you read one primary source after this chapter, make it that one — it's the actual contract every TCP stack on Earth implements.

In parallel, the International Organization for Standardization was building a different, more theoretically complete model: OSI, finalized around 1984. OSI lost the deployment war — it was over-engineered for the hardware of its era and arrived after TCP/IP already had a working, growing network behind it — but its seven-layer vocabulary won the *conversation*. Engineers still say "L3" and "L7" load balancer, still say "that's a layer 2 problem," even though nothing in production actually runs a pure OSI stack.

HTTP arrived later and evolved even faster: HTTP/0.9 in 1991 was one line of text and a single request per connection. HTTP/1.1 (1997) added persistent connections. HTTP/2 (2015) added multiplexing and binary framing. HTTP/3, standardized as [RFC 9114](https://datatracker.ietf.org/doc/html/rfc9114) in June 2022, threw out TCP entirely in favor of QUIC ([RFC 9000](https://datatracker.ietf.org/doc/html/rfc9000)) running over UDP. We'll walk through exactly what problem each of those jumps solved, because the *motivation* is what you're actually expected to know in an interview — not just the version numbers.

```mermaid
gantt
    dateFormat YYYY
    title Timeline: The Protocols This Chapter Covers
    section Transport
    ARPANET (NCP)           :done, ncp, 1969, 1983
    TCP/IP flag day 1983    :milestone, m1, 1983, 0d
    TCP congestion control (Reno) :active, reno, 1988, 2000
    CUBIC (Linux default)   :cubic, 2006, 2020
    BBR (Google)            :bbr, 2016, 2026
    QUIC / HTTP-3           :quic, 2018, 2026
    section Application
    HTTP/0.9                :h09, 1991, 1996
    HTTP/1.1                :h11, 1997, 2015
    HTTP/2                  :h2, 2015, 2026
    HTTP/3                  :h3, 2022, 2026
    section Security
    SSL 3.0 / TLS 1.0       :tls1, 1996, 2008
    TLS 1.2                 :tls12, 2008, 2018
    TLS 1.3                 :tls13, 2018, 2026
```

*Figure: The protocols in this chapter didn't arrive together — each layer evolved on its own multi-decade timeline, often overlapping with its predecessor in production for years.*

### 2. Motivation: The Problem This Solves

Here is the pain, quantified. Say you run a payments API. A client calls `POST /charge`. Your server debits the ledger, then the response packet is lost on the way back. The client, having received nothing within its timeout, retries. If your `POST /charge` handler isn't idempotent, you now have two charges for one purchase. Nothing was "down." No 5xx was logged on your side — your server successfully processed the request and returned 200. The network simply ate one packet on the way home. This is not a hypothetical; it's the single most common root cause of duplicate-charge bugs at every payments company, and it's why idempotency keys exist as a first-class API concept at Stripe, and it's why we build in retries, timeouts, and idempotency from Chapter 1, not as an afterthought.

Or: your service calls a downstream dependency with a 100ms timeout, tuned against p99 latency measured from your own datacenter. Then someone moves the downstream service to a different AWS region for compliance reasons, adding 40ms of pure speed-of-light propagation delay. Your timeout budget is now blown on every call before your dependency does a single unit of work. No code changed. No bug was introduced. The physics of the network changed underneath you.

Or, the one every backend engineer hits eventually: your load-balanced pool of 500 backend connections works fine at 1,000 requests/second. At 10,000 requests/second the same pool starts throwing `connect: cannot assign requested address`. You didn't run out of backend capacity — you ran out of ephemeral source ports because every short-lived connection leaves a `TIME_WAIT` socket behind for 60 seconds, and 10,000 new connections/second times 60 seconds is 600,000 sockets competing for roughly 28,000 usable ports. We'll return to this exact failure mode in Section 4.

!!! insight "Key Insight"
    Every one of these bugs looks, from the application code, like it "shouldn't be possible." That's the tell. If a bug looks impossible from inside your process, the explanation usually lives one layer down, in the network. This chapter is that layer.

The rest of this book — caching, replication, consensus, distributed transactions — is built on top of the assumption that messages can be delayed, duplicated, reordered, or lost, and that you cannot always tell the difference between "the server is slow" and "the server is dead." Everything downstream depends on getting this chapter right.

### 3. Core Theory

#### 3.1 OSI vs. TCP/IP: what actually matters

The OSI model has seven layers: Physical, Data Link, Network, Transport, Session, Presentation, Application. The TCP/IP model (the one actually deployed) collapses this to four or five, depending on who's drawing the diagram: Link, Internet, Transport, Application.

```mermaid
graph TD
    subgraph OSI["OSI Model (7 layers)"]
        O7["7. Application"]
        O6["6. Presentation"]
        O5["5. Session"]
        O4["4. Transport"]
        O3["3. Network"]
        O2["2. Data Link"]
        O1["1. Physical"]
    end
    subgraph TCPIP["TCP/IP Model (4-5 layers, as deployed)"]
        T4["Application (HTTP, gRPC, DNS)"]
        T3["Transport (TCP, UDP, QUIC)"]
        T2["Internet (IP, ICMP, BGP)"]
        T1["Link (Ethernet, Wi-Fi)"]
    end
    O7 -.maps to.-> T4
    O6 -.maps to.-> T4
    O5 -.maps to.-> T4
    O4 -.maps to.-> T3
    O3 -.maps to.-> T2
    O2 -.maps to.-> T1
    O1 -.maps to.-> T1
```

*Figure: OSI's seven layers collapse to the four that actually ship in production networking stacks; Session and Presentation were absorbed into the application layer.*

What matters in practice: when someone says "L4 load balancer" they mean a load balancer that routes on IP + port and forwards TCP/UDP segments without looking inside them (fast, protocol-agnostic, can't route on URL path). When someone says "L7 load balancer" they mean one that terminates the connection, parses HTTP, and can route on hostname, path, or header (slower per-request, but lets you do `/api/*` → service A, `/static/*` → service B on the same domain). Every ingress controller, every API gateway, every service mesh sidecar decision you'll make in a system design interview reduces to "do I need L4 or L7 here, and what does L7 cost me." That's the entire practical payoff of memorizing OSI — the vocabulary, not the seven-layer diagram itself.

#### 3.2 TCP: the reliable byte stream, in depth

TCP's job is to take an unreliable, unordered, packet-loss-prone IP layer underneath it and present the application with something that *looks* like a reliable, ordered, in-order byte stream. It does this with four mechanisms: connection establishment (handshake), reliable delivery (sequence numbers + acknowledgments + retransmission), flow control (receive window), and congestion control (send window, algorithmically throttled).

**The three-way handshake.** Before a byte of application data moves, client and server exchange three segments to agree on starting sequence numbers and confirm both directions of the path work:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN (seq=x)
    Note right of S: Server allocates state,<br/>chooses seq=y
    S->>C: SYN-ACK (seq=y, ack=x+1)
    C->>S: ACK (seq=x+1, ack=y+1)
    Note over C,S: Connection ESTABLISHED,<br/>application data may now flow
```

*Figure: The TCP three-way handshake — one full round trip before any application byte is sent.*

That round trip is not free. On a connection with 80ms RTT (roughly US-to-Europe), the handshake alone costs 80ms before you've sent a single byte of HTTP request. This is the single biggest reason connection reuse matters — every new TCP connection pays this tax again.

Each byte transferred over a TCP connection has a 32-bit sequence number; the receiver acknowledges cumulatively ("I have everything up through byte N"). Initial sequence numbers are randomized per connection (not simply 0) both to avoid confusion with old, delayed segments from a previous incarnation of the same connection ("wrapped" sequence space) and, per [RFC 9293](https://datatracker.ietf.org/doc/html/rfc9293), to reduce the chance of blind-injection attacks against the connection. If a segment is lost, the sender notices via a retransmission timeout, computed adaptively from measured RTT samples per [RFC 6298](https://datatracker.ietf.org/doc/html/rfc6298) (roughly: `RTO = smoothed_RTT + 4 * RTT_variance`), or via a faster path called fast retransmit, triggered by duplicate ACKs — three ACKs for the same sequence number signal that a later segment arrived out of order, meaning an earlier one is probably lost, and the sender doesn't wait for the timer.

**Flow control** is separate from congestion control and solves a different problem: don't let the sender overwhelm the *receiver's* buffer. Every ACK carries a receive window (`rwnd`) advertising how many more bytes the receiver is currently willing to buffer. If a client's receive buffer fills up because its application is slow to read, `rwnd` shrinks toward zero and the sender must stop, even if the network path has plenty of capacity. The classic 16-bit window field caps this at 65,535 bytes unless both sides negotiate the window scaling option (RFC 1323 / folded into RFC 9293), which is why every modern OS enables scaling by default — without it you cannot saturate a fat, long-haul pipe no matter how much bandwidth you have.

**Congestion control** solves the opposite problem: don't overwhelm the *network path* between sender and receiver, where "overwhelm" is invisible to either endpoint except as loss or delay. This is worth understanding as an evolution, because the evolution is a case study in reasoning about a system you cannot fully observe.

- **Slow start**: a new connection has no idea how much bandwidth is available, so it starts conservatively — an initial congestion window (`cwnd`) of a few segments — and *doubles* it every round trip until it either hits a loss event or a threshold (`ssthresh`). This is exponential ramp-up, not because exponential is inherently right, but because linear ramp-up on every new connection would waste enormous amounts of time on high-bandwidth paths before ever reaching capacity.
- **Congestion avoidance (AIMD)**: once past `ssthresh`, the classic algorithm (Reno, formalized in [RFC 5681](https://datatracker.ietf.org/doc/html/rfc5681)) switches to additive increase — roughly +1 segment per RTT — and on detecting loss, multiplicative decrease — cut `cwnd` in half. This additive-increase/multiplicative-decrease (AIMD) pattern is what produces the classic sawtooth throughput graph you'll see on any bandwidth-over-time chart of a Reno connection: growth, loss, halve, growth, loss, halve.
- **Reno's problem**: Reno treats *any* packet loss as a congestion signal. On a modern data-center or trans-continental link with a large bandwidth-delay product, a single random bit error (not real congestion) can halve throughput and take many round trips to recover — brutal on high-bandwidth, high-latency paths like intercontinental replication links.
- **CUBIC**, specified in [RFC 8312](https://datatracker.ietf.org/doc/html/rfc8312) and the default congestion control algorithm in Linux since kernel 2.6.19, replaces the linear growth function with a cubic function of *time since the last congestion event*, independent of RTT. This makes CUBIC far more aggressive at reclaiming bandwidth on long-fat networks and RTT-fair regardless of path length — a connection with 200ms RTT doesn't get starved next to one with 5ms RTT the way it would under strict Reno-style per-ACK growth.
- **BBR** ("Bottleneck Bandwidth and Round-trip propagation time"), published by Google engineers in a 2016/2017 [Communications of the ACM paper](https://research.google/pubs/bbr-congestion-based-congestion-control/), abandons loss as the primary congestion signal entirely. Loss-based algorithms implicitly assume routers have deep buffers that fill up before dropping — true in the 1980s, false on modern networks with either very deep buffers ("bufferbloat," where loss-based algorithms fill the buffer and inflate latency for everyone before ever seeing a drop) or very shallow ones (drops happen too early, under-utilizing real capacity). BBR instead builds a live model of the path's actual bottleneck bandwidth and round-trip propagation time from ACK timing, and paces sending to match that model — targeting the operating point right at the bottleneck's capacity, not the point right before its buffer overflows. Google reported meaningfully higher throughput and lower latency for YouTube traffic after deploying BBR at scale.

```mermaid
stateDiagram-v2
    [*] --> SlowStart
    SlowStart --> CongestionAvoidance: cwnd reaches ssthresh
    SlowStart --> LossRecovery: packet loss detected
    CongestionAvoidance --> LossRecovery: packet loss detected
    LossRecovery --> CongestionAvoidance: ssthresh = cwnd/2,<br/>resume additive increase
    LossRecovery --> SlowStart: RTO timeout (severe loss)
```

*Figure: Reno/CUBIC-style congestion control as a state machine — slow start ramps exponentially, congestion avoidance grows additively, and loss forces a multiplicative cutback.*

**Nagle's algorithm and TCP_NODELAY.** John Nagle's 1984 memo, [RFC 896](https://datatracker.ietf.org/doc/html/rfc896), addressed a real problem: interactive protocols (think early remote terminals) that wrote one keystroke at a time generated one 41-byte TCP/IP packet per keystroke — almost all overhead. Nagle's fix: buffer small writes until either a full-sized segment accumulates or all outstanding data has been acknowledged. This is still on by default in most TCP stacks. The trap: Nagle's algorithm interacts badly with **delayed ACKs** (a receiver-side optimization from RFC 1122 that holds back an ACK for up to ~40-200ms hoping to piggyback it on outbound data). If your application does two small writes back-to-back and the OS holds the second write waiting for an ACK on the first, and the peer is delaying that very ACK waiting for something to piggyback it on, you get a real, measurable 40ms+ stall on every such write pair. This exact interaction is why virtually every low-latency RPC library (gRPC, Redis clients, database drivers) sets `TCP_NODELAY` to disable Nagle's algorithm outright — you trade a few extra small packets on the wire for eliminating a class of stalls that are invisible in application-level profiling.

!!! mistake "Common Mistake"
    Engineers debug a mysterious ~40ms latency bump in an RPC path, blame "the network," and move on after adding a retry. It's frequently Nagle + delayed ACK interacting on a socket where `TCP_NODELAY` was never set. Check this before you blame the network generically — this chapter exists partly so "the network" stops being your team's answer for everything you haven't profiled yet.

**TIME_WAIT and why it matters at scale.** When a TCP connection closes, the side that sends the final ACK (typically whichever side initiated the active close) enters `TIME_WAIT` for `2 × MSL` (Maximum Segment Lifetime — commonly implemented as 60 seconds total on Linux). This exists so that a duplicate, delayed segment from the old connection can't be misinterpreted as belonging to a *new* connection that happens to reuse the same 4-tuple (source IP, source port, dest IP, dest port). For a server accepting inbound connections, this is rarely fatal — the listening port stays available, and each `TIME_WAIT` socket is cheap kernel memory. For a client (or a service acting as a client to many downstream services) that *opens* huge numbers of short-lived outbound connections, it's a real capacity wall: the client has roughly 28,000-64,000 usable ephemeral source ports per destination IP:port pair, and if you're opening and closing 10,000 short-lived connections per second to the same downstream, you exhaust that pool in well under 3 seconds and start seeing `EADDRNOTAVAIL`. This is precisely why connection pooling exists for backend-to-backend calls — reuse, don't recreate.

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> SynSent: connect() [active open]
    Closed --> Listen: listen() [passive open]
    Listen --> SynReceived: SYN received
    SynSent --> Established: SYN-ACK received, ACK sent
    SynReceived --> Established: ACK received
    Established --> FinWait1: close() [active close]
    Established --> CloseWait: FIN received [passive close]
    FinWait1 --> FinWait2: ACK received
    FinWait1 --> Closing: simultaneous FIN
    FinWait2 --> TimeWait: FIN received
    Closing --> TimeWait: ACK received
    CloseWait --> LastAck: close()
    LastAck --> Closed: ACK received
    TimeWait --> Closed: 2×MSL timer expires
```

*Figure: TCP connection state machine — TIME_WAIT is the state that quietly exhausts ephemeral ports under high connection churn.*

#### 3.3 UDP: when you deliberately give up reliability

UDP offers no handshake, no ordering guarantee, no retransmission, no congestion control by default — just "send this datagram, best effort." That sounds strictly worse than TCP until you notice what you're paying for those guarantees: latency (handshake RTT, in-order delivery stalling later data behind an earlier lost packet) and mandatory state (every TCP connection is kernel-tracked state on both ends).

Three real reasons systems choose UDP:

1. **DNS** — a query and response are small, latency-sensitive, and idempotent; retrying a lost query costs one round trip, not a multi-segment TCP handshake plus data. [RFC 1035](https://datatracker.ietf.org/doc/html/rfc1035) specifies UDP as DNS's primary transport (falling back to TCP only for responses too large for a single UDP datagram, or for zone transfers).
2. **Real-time gaming and live video** — a position update or video frame from 200ms ago is worse than useless; retransmitting it just delays the *next*, more current update. TCP's in-order delivery guarantee actively hurts here: one lost packet head-of-line-blocks everything behind it even though the application would rather skip it and move on.
3. **WebRTC** — built on UDP for the same reason as gaming: media needs low, predictable latency more than it needs perfect delivery, and WebRTC layers its own selective reliability (via SRTP and RTCP feedback) on top rather than inheriting TCP's blanket in-order guarantee.

QUIC, discussed in depth in Section 3.4, is built on UDP not because UDP is faster in a physics sense (same wire, same NIC), but because TCP is implemented in kernel space on essentially every OS, and kernel upgrades roll out over years across billions of devices — you cannot iterate on TCP itself at software-release speed. Building a new reliable transport *on top of* UDP in user space, ossified for decades because that's genuinely all middleboxes will forward, dodges that problem entirely.

#### 3.4 DNS resolution walkthrough

When your code calls `getaddrinfo("api.stripe.com")`, here's what actually happens on the wire (assuming a cold cache):

```mermaid
sequenceDiagram
    participant App as Application
    participant Stub as Stub Resolver (OS)
    participant Rec as Recursive Resolver<br/>(e.g., 1.1.1.1)
    participant Root as Root Server
    participant TLD as .com TLD Server
    participant Auth as Authoritative NS<br/>(api.stripe.com)

    App->>Stub: resolve("api.stripe.com")
    Stub->>Rec: query A record
    Rec->>Root: who handles .com?
    Root-->>Rec: referral to .com TLD servers
    Rec->>TLD: who handles stripe.com?
    TLD-->>Rec: referral to stripe.com auth NS
    Rec->>Auth: A record for api.stripe.com?
    Auth-->>Rec: answer + TTL
    Rec-->>Stub: answer (cached for TTL seconds)
    Stub-->>App: IP address
```

*Figure: A cold-cache recursive DNS resolution — each referral is a separate round trip unless the resolver already has that level cached.*

In practice, the recursive resolver almost never starts fully cold — the root and TLD referrals are cached far more aggressively (root zone data changes rarely) than the leaf answer, so most real-world lookups skip straight to querying the authoritative server, or hit a fully cached answer and return in under a millisecond. TTL governs exactly this trade-off: a low TTL (say, 30 seconds) means changes propagate fast but every resolver re-queries authoritative servers often, adding load and latency; a high TTL (say, 24 hours) means cheap, fast resolution but slow propagation of change — directly relevant when you're trying to fail traffic away from a bad deployment via DNS and discover half your traffic is still hitting cached, stale records an hour later because some resolver ignored your TTL or a client cached beyond it.

**DNS-based load balancing and failover** exploits this same mechanism deliberately: return multiple A/AAAA records and let clients round-robin across them, or run active health checks against each backend and remove unhealthy ones from the answer set (this is what Route 53 health-checked routing and NS1 do). The catch is exactly the TTL trade-off above — DNS failover is not instant; it's bounded below by however long caches along the path hold the old answer, which is why DNS failover is typically a "minutes" tool, not a "seconds" tool, and why load balancers/service meshes (not DNS) handle sub-second failover in modern architectures.

**Anycast DNS** sidesteps the TTL/propagation problem for a different class of resilience: instead of changing *which* IP address is returned, you announce the *same* IP address from many physical locations via BGP, and routers deliver each client to whichever announcing location is topologically closest. Cloudflare's [1.1.1.1 resolver](https://blog.cloudflare.com/announcing-1111/), launched April 1, 2018, runs this way across Cloudflare's global network and was independently measured by DNSPerf at roughly 14ms average global query time — faster than the incumbent public resolvers at launch, specifically because anycast routes each query to the nearest edge location rather than to one or a handful of fixed data centers. Google Public DNS (8.8.8.8) works the same way: per [Google's own documentation](https://developers.google.com/speed/public-dns/faq), "anycast routing directs your queries to the closest Google Public DNS server," advertised from nearly all of Google's core data centers and edge points of presence, with the specific serving location shifting dynamically based on network conditions and load.

!!! insight "Key Insight"
    Anycast and DNS load-balancing solve *different* problems that people conflate. Anycast is about routing the *same* address to the *nearest* healthy instance at the network layer, instantly (BGP convergence, not TTL-bounded). DNS-based load balancing is about handing out *different* addresses and is fundamentally bounded by cache TTLs. If you need failover in under a minute, you want anycast or a load balancer, not a DNS record change.

### 4. Internal Implementation Details

#### 4.1 Socket buffers and the kernel's role

Every TCP socket has a send buffer and a receive buffer living in kernel memory, sized by `SO_SNDBUF`/`SO_RCVBUF` (or auto-tuned — modern Linux auto-tunes both by default within a min/default/max range set via `net.ipv4.tcp_rmem` and `tcp_wmem`). When your application calls `write()`, the bytes are copied into the send buffer and the kernel's TCP state machine takes over: segmenting into MSS-sized chunks, attaching sequence numbers, pacing them out according to the current congestion window, and holding a copy of each *unacknowledged* segment for potential retransmission. `write()` returning successfully means "the kernel accepted these bytes," not "the peer received them" — a distinction that trips up engineers who assume a successful write implies delivery.

On the receive side, out-of-order segments (arrived ahead of a gap caused by an earlier loss) are buffered in the kernel's out-of-order queue, not delivered to the application, until the gap is filled — this is the literal mechanism behind TCP's in-order-delivery guarantee, and it's also the literal mechanism behind TCP-level head-of-line blocking that HTTP/2 can't escape (Section 6 revisits this).

#### 4.2 Congestion control state machine, concretely

Linux exposes the live congestion control state per socket via `ss -ti`, showing `cwnd` (current congestion window, in segments), `ssthresh`, `rtt`/`rttvar`, and which algorithm is active (`cubic` by default on most distros since the mid-2000s; `bbr` if explicitly enabled, common at CDNs and hyperscalers). The algorithm is pluggable at the kernel level via `net.ipv4.tcp_congestion_control` and even per-socket via `setsockopt(TCP_CONGESTION)` — this is why a single physical machine can run BBR for outbound CDN edge traffic and CUBIC for everything else without a kernel rebuild.

#### 4.3 HTTP/2's binary framing layer

HTTP/1.1 is a text protocol: requests and responses are literally ASCII lines terminated by CRLF, parsed by scanning for delimiters. HTTP/2, specified in [RFC 9113](https://datatracker.ietf.org/doc/html/rfc9113), replaces this with a binary framing layer: every message is broken into typed, length-prefixed frames (HEADERS, DATA, SETTINGS, WINDOW_UPDATE, RST_STREAM, and others), each tagged with a stream ID, all multiplexed over one TCP connection. This is what makes true concurrent request/response multiplexing possible — the receiver demultiplexes frames back into logical streams by stream ID, so response B doesn't have to wait for response A to fully complete the way it would over a single HTTP/1.1 connection.

Headers get their own compression scheme, HPACK, because naive per-request header compression (like gzip) leaked information about the compressed content across requests — an actual attack (CRIME/BREACH-style) against earlier compressed-header designs. HPACK instead maintains a shared, indexed table of previously-seen header fields (both a static, predefined table of common headers and a dynamic table built incrementally per connection) so a repeated header like `user-agent` or `authorization` gets sent as a couple of bytes referencing an index rather than the full string, every single request.

```mermaid
graph LR
    subgraph "HTTP/1.1: N connections"
        A1["Conn 1: Request A → Response A"]
        A2["Conn 2: Request B → Response B"]
        A3["Conn 3: Request C → Response C"]
    end
    subgraph "HTTP/2: 1 connection, multiplexed streams"
        B1["TCP Connection"]
        B1 --> S1["Stream 1: Request A / Response A"]
        B1 --> S2["Stream 3: Request B / Response B"]
        B1 --> S3["Stream 5: Request C / Response C"]
    end
```

*Figure: HTTP/1.1 achieves concurrency by opening multiple TCP connections (typically 6 per host, per browser convention); HTTP/2 multiplexes multiple logical streams over one connection.*

#### 4.4 Why HTTP/2 still head-of-line-blocks, and how QUIC fixes it

Here's the internal detail that makes HTTP/2's multiplexing incomplete: all of those streams still ride on a *single* TCP connection, and TCP guarantees strictly in-order byte delivery to the application *across the whole connection*, not per logical stream — TCP has no concept of "streams" at all, that's purely an HTTP/2-layer abstraction on top. If a single IP packet carrying bytes from stream 5 is lost, the kernel's TCP receive buffer holds back *everything after it in the byte stream* — including fully-arrived, undamaged frames from streams 1 and 3 — until the lost segment is retransmitted and the gap fills. Cloudflare's engineering team [describes this precisely](https://blog.cloudflare.com/http3-the-past-present-and-future/): "when a TCP packet is lost on the network path, it creates a gap in the stream and TCP needs to fill it by resending the affected packet when the loss is detected. While doing so, none of the successfully delivered bytes that follow the lost ones can be delivered to the application." HTTP/2 traded HTTP/1.1's *application-level* head-of-line blocking (one connection, requests literally queued behind each other) for TCP's *transport-level* head-of-line blocking (one connection, all streams stall behind one lost packet) — a real improvement on lossless networks, but on lossy ones (mobile, Wi-Fi, congested links) it can be worse than opening several separate HTTP/1.1 connections, because now *every* logical stream shares fate with the one that hit packet loss.

QUIC ([RFC 9000](https://datatracker.ietf.org/doc/html/rfc9000)) fixes this by moving the "multiple independent streams" concept *into the transport layer itself*, running over UDP where the kernel imposes no ordering across the whole flow at all. Loss recovery happens per QUIC stream: a lost packet carrying stream 5 data stalls stream 5 and only stream 5. HTTP/3 ([RFC 9114](https://datatracker.ietf.org/doc/html/rfc9114)) is simply HTTP semantics mapped onto QUIC streams instead of TCP + HTTP/2's framing layer.

```mermaid
graph TD
    subgraph "HTTP/2 over TCP: one lost packet blocks all streams"
        T["TCP byte stream (strict order)"]
        T --> TS1["Stream 1 data"]
        T --> TS2["Stream 3 data — LOST PACKET"]
        T --> TS3["Stream 5 data — blocked behind loss<br/>even though it arrived fine"]
    end
    subgraph "HTTP/3 over QUIC: loss is per-stream"
        Q["QUIC connection (UDP)"]
        Q --> QS1["Stream 1 — delivered immediately"]
        Q --> QS2["Stream 3 — LOST PACKET, only this stream waits"]
        Q --> QS3["Stream 5 — delivered immediately, unaffected"]
    end
```

*Figure: TCP's connection-wide ordering guarantee means one lost packet blocks every HTTP/2 stream sharing that connection; QUIC's per-stream loss recovery contains the damage to the affected stream only.*

QUIC also folds the transport and TLS 1.3 handshakes together (Section 4.5) and supports 0-RTT resumption, and it identifies connections by a connection ID rather than the traditional 4-tuple, which is what lets a QUIC connection survive a client switching from Wi-Fi to cellular mid-request without a full reconnect — something genuinely impossible for TCP, which ties connection identity to the IP addresses and ports involved.

#### 4.5 TLS handshake internals

TLS 1.2 (RFC 5246, 2008) needs two full round trips before application data flows: ClientHello → ServerHello + certificate + ServerHelloDone → ClientKeyExchange + ChangeCipherSpec + Finished → ServerChangeCipherSpec + Finished. Stack that on top of the TCP handshake's own round trip and you're at roughly 3 RTTs of pure setup before byte one of your HTTP response leaves the server — brutal on a 150ms-RTT mobile connection.

TLS 1.3 ([RFC 8446](https://datatracker.ietf.org/doc/html/rfc8446), 2018) collapses this to one round trip in the common case by having the client guess the server's preferred key-exchange group and send its key share in the *same* flight as the ClientHello, and by dropping support for the static RSA key exchange and other constructs that needed extra round trips or weakened forward secrecy. It goes further with 0-RTT: if the client and server have talked before and share a PSK (pre-shared key) from session resumption, the client can send *application data* in its very first flight, before the handshake even completes — RFC 8446 is explicit that this trades away replay protection ("the security properties for 0-RTT data are weaker"), so 0-RTT data should be limited to operations safe to receive twice, like idempotent GETs, not `POST /charge`.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    rect rgb(235, 235, 235)
    Note over C,S: TLS 1.2 — 2 RTT before app data
    C->>S: ClientHello
    S->>C: ServerHello, Certificate, ServerHelloDone
    C->>S: ClientKeyExchange, ChangeCipherSpec, Finished
    S->>C: ChangeCipherSpec, Finished
    C->>S: Application Data
    end
```

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    rect rgb(225, 240, 225)
    Note over C,S: TLS 1.3 — 1 RTT (0-RTT with resumption PSK)
    C->>S: ClientHello + key_share (+ early app data if resuming)
    S->>C: ServerHello + key_share, EncryptedExtensions,<br/>Certificate, CertificateVerify, Finished
    C->>S: Finished, Application Data
    end
```

*Figure: TLS 1.3 removes a full round trip from the handshake by having the client guess and send its key share upfront.*

**Certificate chain validation**: the server presents a leaf certificate plus zero or more intermediate certificates. The client walks the chain — verify the leaf's signature was issued by the next certificate up, and so on — until it reaches a root CA certificate already present in its trust store. Any broken link (an expired intermediate, a leaf that doesn't match the requested hostname, a self-signed cert not in the trust store) fails validation. Revocation is checked via CRL or OCSP; because a live OCSP lookup adds its own round trip and privacy leak (the CA learns which sites you're visiting), most production TLS termination points use OCSP stapling — the server periodically fetches its own OCSP response from the CA and staples it directly into the handshake, so the client never talks to the CA at all.

**ALPN** (Application-Layer Protocol Negotiation) rides inside the TLS ClientHello/ServerHello extensions and lets client and server agree on the application protocol (`h2`, `http/1.1`, `h3`) as part of the same handshake, rather than needing a separate negotiation round trip or protocol-sniffing after the fact — this is how a browser and server agree to speak HTTP/2 over a TLS connection without either side guessing.

Operationally, what a backend engineer needs to know: TLS termination almost always happens at your edge (load balancer, CDN, or ingress controller), not at each application pod — the app usually only sees plaintext HTTP behind that boundary, over a network you're trusting implicitly (or, increasingly, re-encrypting with mTLS inside a service mesh like Istio or Linkerd for zero-trust internal traffic). If your p99 latency graph shows a mystery spike specifically on new connections and specifically correlated with certificate rotation, you're looking at handshake cost from cold TLS session caches, not application logic — check `tls_handshake` server-side histograms before you check anything else.

### 5. Algorithms & Complexity Analysis

The core recurring algorithm in this chapter is AIMD congestion control, and it's worth working through its steady-state behavior explicitly, because "what's the expected throughput of a lossy TCP connection" is a real interview question.

For a Reno-style connection with loss probability `p` per round trip, the well-known square-root throughput formula (from Mathis et al.'s 1997 analysis, widely cited in networking literature) approximates:

```
Throughput ≈ (MSS / RTT) × (C / sqrt(p))
```

where `C` is a constant near 1.22. The practical takeaway: throughput degrades with the *square root* of loss probability, not linearly, and degrades *linearly* with RTT. Doubling your RTT (say, by routing traffic through an extra hop, or serving a client from a farther datacenter) halves your achievable throughput for a given loss rate — this is precisely why intercontinental replication links are so sensitive to both distance and loss, and why CUBIC/BBR exist to correct for the "long RTT gets starved" pathology this formula implies under strict Reno.

Complexity, concretely:
- **Handshake cost**: O(1) round trips (1 for TCP, 1 more historically for TLS 1.2, folded to effectively the same 1 RTT combined for QUIC+TLS 1.3) — but that constant is *per connection*, which is exactly why connection reuse turns an O(N) round-trip cost (N = number of requests) into O(1) amortized.
- **DNS resolution**: O(depth of the domain hierarchy) round trips on a cold cache (root → TLD → authoritative, typically 2-3 hops), O(1) — a single cache lookup — once warm, which is the overwhelming common case in practice.
- **HPACK header compression**: encoding/decoding is O(header count) per request with O(1) amortized cost per repeated header via the dynamic table, versus O(header size) per request with no cross-request memory for naive per-request compression.
- **Congestion window growth**: slow start is O(log(bandwidth-delay product)) round trips to reach capacity (exponential growth), congestion avoidance is O(bandwidth-delay product) round trips to *recover* to the previous cwnd after a multiplicative decrease (linear growth) — this asymmetry is exactly why a single loss event on a high-bandwidth-delay-product link is so costly under Reno/CUBIC, and exactly the pathology BBR was built to avoid by not treating loss as the primary signal at all.

In practice, what dominates real-world latency is almost never the algorithmic complexity of these operations — it's the fixed round-trip costs (handshake, DNS, TLS) that no algorithm eliminates, only amortizes via caching and reuse.

### 6. Trade-offs

| Choice | Choose it when | Avoid it when |
|---|---|---|
| TCP | You need guaranteed, ordered delivery and don't control both endpoints' loss tolerance (HTTP APIs, databases, file transfer) | Latency to the *next* fresh datum matters more than delivering every past one (live video, gaming state) |
| UDP (raw) | You're building your own reliability/ordering semantics tuned to your data (media, custom protocols), or the data is small and idempotent (DNS) | You need TCP's guarantees and don't have engineering budget to reimplement flow/congestion control correctly |
| QUIC / HTTP-3 | High-loss networks (mobile, satellite, congested Wi-Fi), many concurrent logical streams per connection, need for 0-RTT reconnection or connection migration | Middlebox/firewall environments that block or throttle UDP; CPU-constrained servers (QUIC's userspace crypto+congestion-control work costs more CPU per byte than kernel TCP) |
| HTTP/1.1 | Simple services, debugging via plain-text inspection matters, extremely constrained clients | High-fan-out browser pages with dozens of resources — you'll pay for 6x connection overhead per host |
| HTTP/2 | Many concurrent requests to one host, low-loss networks (data-center to data-center, wired broadband) | Genuinely lossy last-mile networks, where transport-level HOL blocking can regress you below HTTP/1.1's multi-connection behavior |
| CUBIC | General-purpose default; you don't have a specific reason to change it | You're optimizing a specific high-bandwidth, high-loss-tolerance path and have measured BBR winning for your workload |
| BBR | You control both endpoints (or at least the sender) and want throughput closer to true bottleneck capacity without waiting for loss, especially on bufferbloated paths | Fairness with competing loss-based flows on the same bottleneck is a hard requirement — BBR's aggressiveness has caused documented fairness debates against CUBIC on shared links |
| DNS-based failover | Minutes-scale failover is acceptable; you need geographic/multi-region routing without new infrastructure | You need sub-second failover — use a load balancer or service mesh instead |
| Anycast | You need topologically-nearest routing and instant failover at the network layer, and you can announce the same prefix from multiple locations (requires your own AS/BGP relationship or a provider that offers it) | You don't control routing infrastructure at that level — most companies consume anycast via a CDN/DNS provider rather than running it themselves |

### 7. Common Mistakes

!!! mistake "Common Mistake"
    **Treating a timeout as "the server is down."** A timeout means "I didn't get a response within my patience budget." The request may have succeeded, failed, or still be in flight server-side. Conflating "no response yet" with "definitely failed" is the single most common source of duplicate-write bugs in distributed systems — always design the operation to be idempotent or design the retry to check state first.

!!! mistake "Common Mistake"
    **Not setting `TCP_NODELAY` on latency-sensitive RPC sockets** and then chasing a phantom 40ms tail latency that only shows up under specific write patterns (two small writes in quick succession) and disappears the moment you add `println` debugging that happens to change your write batching.

!!! mistake "Common Mistake"
    **Running a naive connection-per-request client against a downstream service under load**, then being surprised by `EADDRNOTAVAIL` or a wall of `TIME_WAIT` sockets on `netstat`, instead of maintaining a pooled, reused set of connections (Section 15 shows the pooling pattern explicitly).

!!! mistake "Common Mistake"
    **Assuming a lower DNS TTL fixes failover speed uniformly.** Resolvers and clients along the path are not obligated to honor your TTL precisely — some cache longer for their own load reasons, some clients cache in application code on top of OS-level caching. A TTL is a *request*, not a *guarantee*.

!!! mistake "Common Mistake"
    **Benchmarking HTTP/2 vs HTTP/1.1 (or HTTP/3) on a clean, low-loss local network** and generalizing the result to production mobile traffic, where the loss characteristics that make transport-level head-of-line blocking matter are completely absent in the benchmark environment.

!!! mistake "Common Mistake"
    **Enabling TLS 1.3 0-RTT for a POST endpoint** because "it's faster," without checking that the operation is genuinely replay-safe. RFC 8446 flags this explicitly as a weaker security property, not a free performance win.

### 8. Production Failure Stories

!!! story "Production War Story — GitHub, 2018"
    On October 21, 2018, a routine maintenance operation to replace failing optical networking equipment caused a network partition between GitHub's US East Coast network hub and its primary East Coast data center. The partition lasted only **43 seconds**. That is genuinely all it took. During those 43 seconds, GitHub's MySQL orchestration tooling (Orchestrator) lost leader connectivity in the East Coast site; nodes in the West Coast and public cloud regions established quorum among themselves and began failing over MySQL primaries westward. When connectivity was restored 43 seconds later, database servers on the East Coast held writes that had never replicated west, while the application had already started writing to the new West Coast primaries — two sets of primaries, diverging data, neither side safely able to fail back without risking data loss. GitHub prioritized data integrity over speed of recovery and the incident took over 24 hours to fully resolve, with significant customer-visible degradation for hours. Full writeup: [GitHub's October 21 post-incident analysis](https://github.blog/2018-10-30-oct21-post-incident-analysis/). The lesson for this chapter specifically: a network partition doesn't have to be long to be catastrophic — it has to be long enough for two sides to independently and correctly conclude the other side is gone, which for a well-tuned failover system can be under a minute.

!!! story "Production War Story — Cloudflare (Verizon BGP leak), 2019"
    On June 24, 2019 at 10:30 UTC, a small regional ISP in Pennsylvania was running a third-party "BGP optimizer" appliance that split legitimately-announced IP prefixes into smaller, more-specific sub-prefixes — a common trick, because routers prefer the most specific matching route regardless of who announced it. Those artificially-split routes leaked from the regional ISP to its transit provider, Verizon (AS701), which — lacking basic prefix filtering — propagated them to the entire internet, announcing itself as the *best path* to huge swaths of address space it had no real relationship with, including Cloudflare's. Cloudflare's own writeup put it memorably: "this was the equivalent of Waze routing an entire freeway down a neighborhood street." At the worst point, Cloudflare measured **roughly 15% of its global traffic** being misrouted and dropped; Amazon and Linode were affected too. Full detail: [How Verizon and a BGP Optimizer knocked large parts of the internet offline](https://blog.cloudflare.com/how-verizon-and-a-bgp-optimizer-knocked-large-parts-of-the-internet-offline-today/). Nothing was wrong with Cloudflare's servers, code, or DNS. The network *underneath* the network — routing itself — was the failure, and no amount of application-level retry logic protects you from your traffic being routed to the wrong place entirely. This is why large infrastructure providers invest in route filtering, [RPKI](https://blog.cloudflare.com/rpki/) origin validation, and multi-path/multi-provider transit — mitigations that live entirely below anything you'll ever see in an application stack trace.

### 9. Debugging & Observability

When a request is slow or failing and you suspect the network, this is the order to check things in:

- **`ss -ti` (Linux)** on both client and server — shows live `cwnd`, `rtt`/`rttvar`, retransmit counts, and the active congestion control algorithm per socket. Rising `rtt` with rising retransmits is a real network problem, not an application one.
- **`netstat -ant | awk '{print $6}' | sort | uniq -c`** — a fast way to see if you have a `TIME_WAIT` pileup on a high-QPS client; hundreds of thousands here is your smoking gun for ephemeral port exhaustion.
- **`tcpdump`/Wireshark** on the actual wire — the only way to tell the difference between "the peer never got my packet" and "the peer got it and is just slow to respond." Look specifically for retransmissions (`[TCP Retransmission]` in Wireshark) and duplicate ACKs.
- **DNS-specific**: `dig +trace api.example.com` walks the full resolution chain root → TLD → authoritative manually, useful for catching a misconfigured or lame delegation. Compare the TTL you *see* against the TTL you *configured* — a mismatch usually means an intermediate resolver is capping or ignoring it.
- **TLS-specific**: `openssl s_client -connect host:443 -tls1_2` vs `-tls1_3`, and check handshake timing separately from time-to-first-byte — a spike isolated to new connections and correlated with cert rotation deploys is a session-cache cold-start, not a code regression.
- **Application-level histograms, separated by phase**: DNS lookup time, TCP connect time, TLS handshake time, time-to-first-byte, time-to-last-byte, each as its own metric (most HTTP client libraries expose these — Go's `httptrace`, Python's `urllib3` with instrumentation, Java's HttpClient timing hooks). Without this separation, "the API is slow" could mean any of five completely different root causes, each with a different owner and fix.

!!! tip "Debugging Tip"
    If p50 latency looks fine but p99 is erratic and spiky in a way that doesn't correlate with load, check connection *reuse* rate before anything else. A connection pool with too few idle connections, or a client that doesn't keep-alive at all, means a meaningful fraction of your "slow" requests are actually paying full handshake + TLS + slow-start cost that the fast p50 requests skip entirely by reusing a warm connection.

### 10. Security Implications

!!! warning "Security Implication"
    TCP sequence number randomization exists specifically to defend against blind connection-hijacking and injection attacks — an off-path attacker who could predict sequence numbers could inject data into someone else's TCP stream without ever seeing the traffic. This is why RFC 9293 mandates unpredictable initial sequence numbers rather than a simple counter.

!!! warning "Security Implication"
    TLS termination points are a real trust boundary, not just a performance optimization. If you terminate TLS at a load balancer and forward plaintext to backend pods over what you assume is a "private" VPC network, you are trusting every hop and every misconfigured security group between the load balancer and the pod. Many real breaches (and many compliance failures, e.g., PCI-DSS scope creep) trace back to this exact assumption being wrong — internal traffic that was assumed encrypted but wasn't. This is the direct motivation for mTLS-everywhere service meshes.

!!! warning "Security Implication"
    Anycast DNS resolvers that log query data are, functionally, a record of every domain every one of their users visits. This is precisely why Cloudflare made a specific, audited commitment — third-party KPMG audits, per their [1.1.1.1 announcement](https://blog.cloudflare.com/announcing-1111/) — never to write querying IP addresses to disk and to purge logs within 24 hours, as a trust-building measure for a service that structurally sees an enormous amount of sensitive metadata.

!!! warning "Security Implication"
    TLS 1.3's 0-RTT data is *replayable* by design — an attacker who captures a 0-RTT ClientHello can resend it, and the server, if it doesn't specifically guard against replay, will process it again. RFC 8446 flags this explicitly. Never put a non-idempotent operation behind 0-RTT.

### 11. Performance Implications

Every round trip you can eliminate is pure latency win, and this chapter has shown you three of the biggest ones: TCP handshake (1 RTT), TLS handshake (1 RTT on TLS 1.3, 2 on TLS 1.2), and DNS resolution (0 RTT warm, 2-3 RTT cold). Stacked cold, that's up to 5-6 round trips before your application has processed a single byte of the actual request — on a 100ms RTT mobile connection, that's over half a second of pure overhead, before "your code" runs at all. Connection reuse, session resumption, and DNS caching each attack one of these, and in aggregate they're usually a bigger lever on real-world p99 latency than anything you'll do inside your request handler.

Congestion control algorithm choice matters most on high-bandwidth, high-latency paths — inter-region replication, large file transfer, video delivery — and matters least for small, latency-dominated request/response traffic where the connection never leaves slow start before the exchange is over. Know which category your workload is in before you spend time tuning `tcp_congestion_control`.

### 12. Scalability Discussion

The C10K problem — serving 10,000 concurrent connections on one machine — was a genuine engineering wall in the late 1990s, when the default answer was one thread (or worse, one process) per connection, and each carried enough kernel stack and scheduling overhead that 10,000 of them exhausted a typical server. The fix wasn't a faster network; it was event-driven I/O multiplexing — `select`, then `poll`, then Linux's `epoll` and BSD's `kqueue` — that let a single thread monitor tens of thousands of sockets and only do work on the ones that are actually ready, turning O(connections) idle threads into O(1) or a small, fixed pool of worker threads. This is the direct ancestor of every async I/O runtime you use today: Node.js's event loop, Python's `asyncio`, Go's runtime-managed goroutines multiplexed onto a small number of OS threads via its own netpoller, and Java's NIO `Selector` (which we implement directly in Section 15).

At the connection-pool layer, scaling backend-to-backend traffic is fundamentally about amortizing the fixed costs from Section 11 across as many requests as possible per connection, while keeping enough concurrent connections that you're never blocked waiting for one to free up. Undersized pools serialize unrelated requests behind each other; oversized pools waste file descriptors and, on the receiving service, waste memory on idle kernel socket buffers per connection — [nginx's own documentation on upstream keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive) is explicit that the pool size should be "small enough to let upstream servers process new incoming connections as well," i.e., there's a real cost to over-pooling on the receiving side too.

At the DNS layer, scale mostly shows up as cache-hit-rate economics: a resolver serving billions of queries a day needs the overwhelming majority answered from cache in well under a millisecond, with cold, multi-hop resolutions pushed to a small tail — which is exactly why root and TLD-level answers get cached far longer and far more aggressively than leaf records, independent of what TTL the zone owner actually set for the referral records themselves.

### 13. Interview Expectations

!!! interview "Interview Expectation"
    **Mid-level**: You should be able to draw the TCP three-way handshake from memory, explain the difference between TCP and UDP with at least two concrete "why you'd pick each" examples, describe what a connection pool is for and why it matters, and know that HTTP/2 multiplexes over one connection while HTTP/1.1 needs several. You should be able to say "TLS adds a handshake on top of TCP's" and roughly place TLS 1.3 as faster than 1.2. You are not expected to derive AIMD throughput formulas or explain BBR's internal bandwidth model.

!!! interview "Interview Expectation"
    **Staff-level**: You're expected to reason about failure modes proactively, unprompted — "if this service calls that service over a WAN link, what does connection reuse look like, what's my TIME_WAIT exposure at target QPS, and do I need a persistent connection pool or should I be thinking about a service mesh sidecar handling that for me." You should be able to explain *why* HTTP/2's multiplexing doesn't fully solve head-of-line blocking (the TCP-level detail from Section 4.4) unprompted, not just recite that HTTP/3 fixes it. You should be able to reason about anycast vs. DNS-based failover trade-offs when asked to design a globally-distributed, fault-tolerant edge, and connect congestion control behavior to real symptoms ("why does our cross-region replication throughput collapse under even 0.1% packet loss" should trigger "check RTT and congestion control algorithm" as a first instinct, not a shrug).

### 14. Real-World Systems

- **Cloudflare** operates its 1.1.1.1 resolver and broader edge network on anycast, giving every one of its (widely distributed) points of presence the same IP addresses and letting BGP route each client to the topologically nearest one — [independently measured](https://blog.cloudflare.com/announcing-1111/) at ~14ms average global resolution time at launch. Cloudflare was also an early production deployer of QUIC/HTTP-3, coordinating rollout with Google Chrome and Mozilla Firefox in 2019, specifically to address the [TCP-level head-of-line blocking problem](https://blog.cloudflare.com/http3-the-past-present-and-future/) documented in Section 4.4.
- **Google** designed and deployed BBR congestion control ([Cardwell et al., Communications of the ACM, 2017](https://research.google/pubs/bbr-congestion-based-congestion-control/)) at scale across its own infrastructure, including YouTube, moving away from loss-based congestion signals specifically because deep buffers on modern network paths let loss-based algorithms inflate latency well before ever triggering a drop. Google Public DNS (8.8.8.8) runs its own custom (non-BIND) resolver implementation on anycast across its [global edge network](https://developers.google.com/speed/public-dns/faq).
- **GitHub**'s October 2018 incident (Section 8) is a real-world demonstration of why cross-region database topologies need to account for network partitions as a first-class failure mode, not an edge case — their orchestration tooling behaved *correctly* according to its own logic during the partition, and the resulting split-brain was still costly, because "correct given available information" and "correct given ground truth" diverge exactly when the network lies to you about who's reachable.
- **nginx**, one of the most widely deployed reverse proxies/load balancers, exposes upstream `keepalive` pooling as a first-class, explicitly documented configuration surface — a direct, production-grade instance of the connection-reuse principle from Section 3.2 and Section 12, configurable per upstream block.

### 15. Code Walkthrough

All three examples implement the same thing — a line-oriented echo service — so you can compare the concurrency model directly, not the business logic.

**Python: raw TCP client/server with the `socket` module.**

```python
# server.py — blocking, one thread per connection (fine for teaching, not for 10k conns)
import socket
import threading

def handle_client(conn: socket.socket, addr: tuple[str, int]) -> None:
    with conn:
        conn.settimeout(30.0)  # don't let a dead peer pin a thread forever
        while True:
            data = conn.recv(4096)
            if not data:  # peer closed cleanly (FIN received, recv returns b"")
                break
            conn.sendall(b"ECHO: " + data)

def serve(host: str = "0.0.0.0", port: int = 9000) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((host, port))
        srv.listen(128)  # backlog: max pending connections in accept queue
        print(f"listening on {host}:{port}")
        while True:
            conn, addr = srv.accept()
            threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()

# client.py
def send_message(host: str, port: int, message: bytes) -> bytes:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.connect((host, port))
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # see Section 3.2
        sock.sendall(message)
        return sock.recv(4096)

if __name__ == "__main__":
    serve()
```

*What changes at scale*: one OS thread per connection works comfortably into the low thousands, but each thread carries real kernel stack (commonly a default 8MB virtual, though only a fraction is resident) and the OS scheduler starts paying real context-switch overhead well before you hit the C10K wall from Section 12. At real production scale you'd move this to `asyncio` (an event loop backed by `epoll` on Linux) or a bounded worker pool reading from an `epoll`-driven dispatcher — the thread-per-connection model here is intentionally the simplest correct version, not the production one.

**Go: `net` package, goroutine-per-connection.**

```go
package main

import (
	"bufio"
	"fmt"
	"log"
	"net"
	"time"
)

func handleConn(conn net.Conn) {
	defer conn.Close()
	if tcp, ok := conn.(*net.TCPConn); ok {
		tcp.SetNoDelay(true) // disable Nagle — see Section 3.2
	}
	conn.SetDeadline(time.Now().Add(30 * time.Second))

	scanner := bufio.NewScanner(conn)
	for scanner.Scan() {
		line := scanner.Text()
		if _, err := fmt.Fprintf(conn, "ECHO: %s\n", line); err != nil {
			return
		}
		conn.SetDeadline(time.Now().Add(30 * time.Second)) // reset per message
	}
}

func serve(addr string) error {
	ln, err := net.Listen("tcp", addr)
	if err != nil {
		return err
	}
	defer ln.Close()
	log.Printf("listening on %s", addr)

	for {
		conn, err := ln.Accept()
		if err != nil {
			log.Printf("accept error: %v", err)
			continue
		}
		go handleConn(conn) // goroutine, not OS thread — ~2KB initial stack
	}
}

func main() {
	if err := serve(":9000"); err != nil {
		log.Fatal(err)
	}
}
```

*What changes at scale*: this is the pattern Go was explicitly designed around — a goroutine starts at roughly 2KB of stack (growing as needed) versus a full OS thread, and Go's runtime scheduler multiplexes potentially hundreds of thousands of goroutines onto a small number of OS threads using its own netpoller (`epoll`/`kqueue` under the hood), so "one goroutine per connection" scales to 100,000+ concurrent connections on commodity hardware without the explicit event-loop code you'd need in C. What you *do* still need to manage explicitly at scale: bounding total goroutines (a malicious or buggy client opening unbounded connections can still exhaust memory), setting real deadlines (shown above — without them, one slow/dead peer pins resources indefinitely), and connection pooling on the client side of any outbound calls this server makes downstream.

**Java: non-blocking NIO with `java.nio.channels.Selector`.**

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.util.Iterator;

public class EchoServer {
    public static void main(String[] args) throws IOException {
        Selector selector = Selector.open();
        ServerSocketChannel serverChannel = ServerSocketChannel.open();
        serverChannel.bind(new InetSocketAddress(9000));
        serverChannel.configureBlocking(false);
        serverChannel.register(selector, SelectionKey.OP_ACCEPT);
        System.out.println("listening on :9000");

        while (true) {
            selector.select(); // blocks until >=1 channel is ready — this IS the epoll_wait call
            Iterator<SelectionKey> keys = selector.selectedKeys().iterator();
            while (keys.hasNext()) {
                SelectionKey key = keys.next();
                keys.remove();

                if (key.isAcceptable()) {
                    SocketChannel client = serverChannel.accept();
                    client.configureBlocking(false);
                    client.setOption(java.net.StandardSocketOptions.TCP_NODELAY, true);
                    client.register(selector, SelectionKey.OP_READ);
                } else if (key.isReadable()) {
                    SocketChannel client = (SocketChannel) key.channel();
                    ByteBuffer buf = ByteBuffer.allocate(4096);
                    int read;
                    try {
                        read = client.read(buf);
                    } catch (IOException e) {
                        key.cancel();
                        client.close();
                        continue;
                    }
                    if (read == -1) { // peer closed (FIN)
                        key.cancel();
                        client.close();
                        continue;
                    }
                    buf.flip();
                    ByteBuffer out = ByteBuffer.allocate(buf.remaining() + 6);
                    out.put("ECHO: ".getBytes()).put(buf).flip();
                    client.write(out); // single write attempt; production code must
                                        // handle partial writes via OP_WRITE interest
                }
            }
        }
    }
}
```

*What changes at scale*: this single-threaded `Selector` loop is Java's direct equivalent of Go's netpoller made explicit and manual — one thread services every ready channel via the same `epoll`-family syscall under the hood, so you get C10K-class scaling from one thread instead of one-per-connection. The cost of that control is that *you* now own everything the runtime handled implicitly in the Go example: partial-write handling (a `write()` on a non-blocking channel can write fewer bytes than you asked and you must track remaining bytes and re-register `OP_WRITE`), buffer lifecycle per connection, and fairness if one connection's handling logic blocks the loop. Production Java servers at real scale (Netty, for instance) build exactly this pattern but generalize it into a proper event-loop framework with multiple selector threads, back-pressure, and pooled buffers — this raw version is what that framework is hiding from you.

### 16. Exercises

1. **[Beginner]** Draw the TCP three-way handshake from memory, labeling sequence and ack numbers with example values. What state is the server in immediately after sending SYN-ACK, before receiving the final ACK?
2. **[Beginner]** Explain, in your own words, why DNS primarily uses UDP but falls back to TCP for some responses. What triggers the fallback?
3. **[Intermediate]** You measure that enabling `TCP_NODELAY` on a Redis client connection reduces p99 latency by 35ms on small commands but slightly increases total bytes on the wire. Explain the mechanism causing both effects.
4. **[Intermediate]** A service opens a brand-new outbound HTTPS connection for every downstream call, at 8,000 calls/second, to a single downstream host:port. Calculate roughly how long until it exhausts ephemeral ports (assume ~28,000 usable ports and 60-second TIME_WAIT), and propose two independent fixes.
5. **[Debugging]** Your p50 API latency is 12ms but p99 is 340ms, and the spike doesn't correlate with CPU, memory, or downstream service latency on your dashboards. List, in order, the three network-layer things you'd check first, and why each is a plausible cause.
6. **[Architecture]** Design the DNS strategy for a service that must fail over from us-east to us-west within 30 seconds of a health check failing. Explain why plain DNS TTL tuning alone cannot meet that bound, and what you'd use instead.
7. **[Incident Response]** During an incident, you notice 15% of requests from a specific ISP's users are timing out, while all other traffic is healthy, and your own infrastructure shows no errors, no elevated CPU, and no failed health checks anywhere. Walk through how you'd distinguish "our problem" from "a routing/BGP problem between us and that ISP," referencing the Cloudflare/Verizon story in Section 8.
8. **[Scaling]** You're moving a service from HTTP/1.1 with 6 connections-per-host to HTTP/2. Under what specific network conditions would you expect this migration to make tail latency *worse*, not better, and how would you validate that before rolling it out broadly?
9. **[Cost Optimization]** Your NAT gateway bill is dominated by connection-count-based pricing, and you're opening a fresh outbound TCP+TLS connection per request to three downstream SaaS APIs. Propose a redesign, and estimate (in RTTs saved per request) the latency win alongside the cost win.
10. **[Staff, open-ended]** Your company operates services in three regions and is evaluating whether to build (or buy) an anycast network for its public API ingress versus relying on DNS-based geo-routing with per-region load balancers. Lay out the real trade-offs — cost, operational complexity, failover speed, who you'd need on your team — and state what you'd actually recommend for a company at ~50,000 requests/second globally, and why.

### 17. Solutions & Discussion

1. Client sends SYN(seq=x); server responds SYN-ACK(seq=y, ack=x+1); client sends ACK(seq=x+1, ack=y+1). After sending SYN-ACK, the server is in `SYN_RECEIVED` — it has allocated connection state but the handshake isn't confirmed from its side until the final ACK arrives (see the state diagram in Section 3.2).
2. UDP is used for the vast majority of ordinary queries because it avoids handshake overhead for a single small request/response exchange. TCP is used when a response would exceed a single UDP datagram's practical size (large record sets, DNSSEC-signed responses) or for zone transfers between nameservers, per [RFC 1035](https://datatracker.ietf.org/doc/html/rfc1035).
3. `TCP_NODELAY` disables Nagle's algorithm, so each small `write()` (e.g., a Redis `GET key`) is sent immediately as its own segment instead of potentially being held back waiting to coalesce with a subsequent write or an ACK (the Nagle/delayed-ACK interaction from Section 3.2). The latency win is real and large because Redis workloads are exactly the small-request, latency-sensitive pattern this interaction hurts most; the extra bytes-on-wire cost is real but small — a handful of extra IP/TCP headers per command, negligible next to the latency win for most workloads.
4. 8,000 connections/sec × 60s TIME_WAIT ≈ 480,000 sockets worth of port-hold demand against ~28,000 available ports — you exhaust the pool in roughly 3.5 seconds. Fixes: (a) maintain a persistent, reused connection pool instead of opening per-call (eliminates the churn entirely — this is the primary real-world fix); (b) if you must churn connections, enable `SO_REUSEADDR`/tune `net.ipv4.tcp_tw_reuse` on Linux to allow safe reuse of TIME_WAIT sockets for new outbound connections, and/or widen the ephemeral port range via `net.ipv4.ip_local_port_range`.
5. First: check connection reuse rate / pool exhaustion (a subset of requests paying full handshake+TLS cost while most reuse a warm connection matches a long tail exactly). Second: check DNS resolution time distribution (a resolver occasionally falling back to a slow or cold-cache path). Third: `tcpdump`/`ss -ti` for retransmissions specifically on the slow subset — intermittent loss on a specific network path segment produces exactly this p50-fine/p99-terrible shape without moving CPU or memory metrics at all.
6. Plain TTL tuning fails the 30-second bound because you don't control every cache on the path — some resolvers and clients cache longer than your TTL regardless. Use a managed DNS failover product with active health checks and short, honored TTLs as a first layer (accepting it's probabilistic, not guaranteed, within 30s for 100% of clients), backed by a global load balancer/anycast-based ingress (e.g., an anycast IP fronting both regions) so that *most* clients get instant, network-layer failover regardless of DNS caching behavior, with DNS as a secondary/coarser mechanism.
7. Check whether the affected ISP's users share a specific network path (traceroute samples from affected users, or from a vantage point in that ISP's network via a tool like RIPE Atlas) — a routing anomaly (like the Verizon BGP leak in Section 8) would show a specific, unusual path or an outright unreachable hop that's consistent across affected users and absent for everyone else, while your own infrastructure remains fully healthy throughout. If you find a specific AS or router hop implicated, that's a strong signal to escalate to your transit/CDN provider rather than continuing to search your own stack.
8. Expect regression specifically on high-loss last-mile paths (mobile networks, congested Wi-Fi) — the transport-level head-of-line blocking from Section 4.4 means a single lost packet now stalls every concurrent stream on that connection, where HTTP/1.1's 6 separate connections would have only stalled the one unlucky connection. Validate with a canary rollout segmented by measured client loss rate (or simulate with `tc netem` loss injection in a pre-prod load test) before a full rollout, and watch tail latency specifically for the high-loss segment, not the aggregate.
9. Redesign: maintain a persistent connection pool (keep-alive, sized per SaaS API) instead of a connection per request — this is the direct fix for both the cost driver (connection count) and the latency driver simultaneously. Per request that reuses a warm pooled connection instead of opening fresh, you save 1 TCP RTT + 1 TLS RTT (TLS 1.3) or 2 TLS RTTs (TLS 1.2) — commonly 2-3 RTTs total, which at even 30ms RTT to a SaaS provider is 60-90ms saved per request, on top of the NAT gateway connection-count cost reduction.
10. There's no universally right answer, but the reasoning a staff engineer is expected to show: building your own anycast requires your own AS number, BGP relationships with multiple transit providers, and genuine 24/7 network operations expertise — realistically a multi-person specialist team, justified when you're operating at a scale and reliability bar where minutes of DNS-failover latency during an incident is unacceptable and where you're already running your own edge PoPs for other reasons (performance, DDoS absorption). At 50,000 req/s globally, the strong recommendation is: buy anycast ingress from a CDN/edge provider that already operates it (Cloudflare, Fastly, AWS Global Accelerator) rather than build it — you get the instant, network-layer failover property from Section 3.4 without hiring a network operations team, and you reserve building your own for the point where the provider's constraints (cost at your scale, feature gaps, or a genuine strategic need to control the network layer) outweigh that specialist hiring cost.

### 18. Further Reading

- [RFC 9293 — Transmission Control Protocol (TCP)](https://datatracker.ietf.org/doc/html/rfc9293) — the current, consolidated TCP specification.
- [RFC 5681 — TCP Congestion Control](https://datatracker.ietf.org/doc/html/rfc5681) — slow start, congestion avoidance, fast retransmit/fast recovery.
- [RFC 8312 — CUBIC for Fast Long-Distance Networks](https://datatracker.ietf.org/doc/html/rfc8312)
- [RFC 896 — Congestion Control in IP/TCP Internetworks](https://datatracker.ietf.org/doc/html/rfc896) — Nagle's original memo.
- [RFC 6298 — Computing TCP's Retransmission Timer](https://datatracker.ietf.org/doc/html/rfc6298)
- [RFC 1035 — Domain Names: Implementation and Specification](https://datatracker.ietf.org/doc/html/rfc1035)
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://datatracker.ietf.org/doc/html/rfc9000)
- [RFC 9113 — HTTP/2](https://datatracker.ietf.org/doc/html/rfc9113)
- [RFC 9114 — HTTP/3](https://datatracker.ietf.org/doc/html/rfc9114)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://datatracker.ietf.org/doc/html/rfc8446)
- [BBR: Congestion-Based Congestion Control, Cardwell et al., Communications of the ACM (2017)](https://research.google/pubs/bbr-congestion-based-congestion-control/)
- [Cloudflare — Announcing 1.1.1.1](https://blog.cloudflare.com/announcing-1111/)
- [Cloudflare — HTTP/3: The Past, Present, and Future](https://blog.cloudflare.com/http3-the-past-present-and-future/)
- [Cloudflare — How Verizon and a BGP Optimizer Knocked Large Parts of the Internet Offline](https://blog.cloudflare.com/how-verizon-and-a-bgp-optimizer-knocked-large-parts-of-the-internet-offline-today/)
- [GitHub — October 21 Post-Incident Analysis](https://github.blog/2018-10-30-oct21-post-incident-analysis/)
- [Google Public DNS — Frequently Asked Questions (architecture, anycast)](https://developers.google.com/speed/public-dns/faq)
- [nginx — ngx_http_upstream_module, keepalive directive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [Fallacies of Distributed Computing — Wikipedia](https://en.wikipedia.org/wiki/Fallacies_of_distributed_computing)

### 19. Summary

- The network drops, delays, duplicates, and reorders packets — this isn't an edge case, it's the baseline you should design against from day one (Deutsch's fallacies, 1994).
- OSI's seven layers lost the deployment war to TCP/IP's four, but its vocabulary (L3/L4/L7) is still how engineers talk about network architecture.
- TCP trades latency (handshake, in-order delivery stalls) for reliability; congestion control has evolved from loss-reactive AIMD (Reno) to RTT-fair CUBIC to model-based BBR because the assumptions behind the original algorithm stopped matching real network hardware.
- Nagle's algorithm plus delayed ACKs can silently add tens of milliseconds to small, latency-sensitive writes — `TCP_NODELAY` is standard practice for RPC clients for exactly this reason.
- TIME_WAIT exists for correctness but becomes a real capacity constraint on high-QPS clients opening short-lived connections — connection pooling is the fix, not a nice-to-have.
- UDP is chosen deliberately when in-order reliable delivery actively hurts (real-time media) or when the overhead of a handshake dominates the cost of a small exchange (DNS).
- DNS resolution is a multi-hop, cacheable lookup; TTLs trade propagation speed for load, and DNS-based failover is a minutes-scale tool — anycast delivers instant, network-layer failover instead, at real infrastructure cost.
- HTTP evolved by attacking head-of-line blocking at each layer: HTTP/1.1 added persistent connections, HTTP/2 added multiplexing but inherited TCP's connection-wide ordering guarantee, and HTTP/3 moved multiplexing into a UDP-based transport (QUIC) specifically to make loss recovery per-stream.
- TLS 1.3 cut the handshake to one round trip (down from two in TLS 1.2) and added 0-RTT resumption — powerful, but 0-RTT data is replayable and must never carry non-idempotent operations.
- Real production incidents (GitHub 2018, Cloudflare/Verizon 2019) show that network failures below the application layer — partitions, BGP leaks — can be brief, invisible to your own monitoring, and still catastrophic.
- Scaling connection handling is fundamentally about moving from O(connections) OS threads to O(1) event-loop threads via `epoll`/`kqueue`-family mechanisms — the pattern underlying Go's runtime, Java's NIO, and every modern async framework.

### 20. Challenge Project

Build a small, benchmarked HTTP load-testing tool from raw sockets — not using an HTTP client library — that reports the four separate latency phases from Section 9 (DNS lookup, TCP connect, TLS handshake, time-to-first-byte) as independent histograms, for a target of your choosing.

Concretely, over a weekend:

1. Implement it in whichever of Python, Go, or Java you're least comfortable with from Section 15 — the goal is to internalize socket-level mechanics, not to write idiomatic high-level HTTP client code.
2. Resolve DNS yourself and time it separately from the `connect()` call.
3. Open a raw TCP socket, time the connect, then perform (or delegate to your language's TLS library for) the TLS handshake and time that separately.
4. Send a minimal, hand-constructed HTTP/1.1 request line and headers, and time first-byte-received separately from full-response-received.
5. Run it against three real, different targets — one nearby, one across an ocean, one behind a CDN with anycast (e.g., `cloudflare.com`) — and compare the four-phase breakdown across all three.
6. Then add a connection-reuse mode (keep the socket open, issue N requests on it) and quantify, with real numbers from your own run, exactly how much of the first request's latency was one-time setup cost that subsequent requests skip — turning Section 11's "connection reuse is the biggest lever" claim from a claim in a textbook into a number you measured yourself.
