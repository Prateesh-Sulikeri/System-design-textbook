## Important Notes: Chapter 6 — APIs and Protocols

### Quick Context

APIs and protocols are the foundational contracts that enable distributed systems to communicate reliably across unreliable networks. You must choose both an API architectural pattern (REST, gRPC, GraphQL) and an underlying transport protocol (HTTP/1.1, HTTP/2, HTTP/3) based on your system's latency, throughput, and scalability requirements. Misalignment between choice and workload can silently cripple performance, so this is not an afterthought—it is a foundational design decision.

### 1. Core Concepts

**API Architectural Patterns**

REST dominates public-facing APIs because it is straightforward: stateless, resource-oriented, using standard HTTP verbs (GET, POST, PUT, DELETE). Every resource has a canonical URL; state changes map to verb semantics. For simple CRUD operations and hypermedia-driven clients, REST is still the practical default.

gRPC, by contrast, is built for internal service-to-service communication. It uses [Protocol Buffers](https://protobuf.dev/programming-guides/proto3/) as its default serialization format and [HTTP/2 multiplexing](https://datatracker.ietf.org/doc/html/rfc9113) for transport. <!-- PROOFREADER FLAG: "3-10x compression versus JSON" and "10-100x faster to serialize/deserialize" are stated as benchmark facts with no citation. These figures recur in Must-Know Interview Points and the Cheat Sheet's Key Numbers. Needs a verified source (e.g. a published protobuf-vs-JSON benchmark) or should be softened to a qualitative claim. --> Protocol Buffers achieve 3–10x compression versus JSON and are 10–100x faster to serialize/deserialize in benchmark scenarios. gRPC's key advantage is not pure speed but unified streaming semantics: a single framework provides unary calls, client streaming, server streaming, and bidirectional streaming with per-stream flow control, eliminating the need to mix transport technologies.

GraphQL inverts the REST model: instead of the server defining fixed resource endpoints, the client requests exactly the fields it needs in a single query. This eliminates over-fetching (receiving unwanted data) and under-fetching (needing multiple round trips). <!-- PROOFREADER FLAG: "Adoption surged 340% among Fortune 500 companies between 2022 and 2024" has no citation and is a suspiciously precise figure. Recurs in Must-Know Interview Points, Cheat Sheet, and Revision Exercise Q5. Needs a verified source or should be cut/generalized. --> Adoption surged 340% among Fortune 500 companies between 2022 and 2024, primarily because complex web frontends benefit from precise data shaping. However, GraphQL introduces operational complexity: query complexity algorithms, caching strategies, N+1 problem solutions, and federation (distributing schema across teams).

**Transport Protocols and Performance Characteristics**

HTTP/1.1 operates over TCP with persistent connections (Connection: keep-alive) but has no multiplexing: requests on a connection are handled serially, and pipelining (queuing multiple requests without waiting for each response) is rarely implemented correctly. It suffers from head-of-line blocking: one slow request stalls all subsequent requests on the same connection.

<!-- PROOFREADER FLAG: original citation https://httparchive.org/en/2024/http returned HTTP 404 this session; corrected to https://almanac.httparchive.org/en/2024/http (same report, working domain). However, that source's fetched content reports HTTP/1.1 at 15% of requests and HTTP/2+HTTP/3 combined at 85%, not a clean HTTP/2-only 51% split. The specific "51% / 21% / 27.8%" three-way breakdown used throughout this file (here, Common Mistakes #3, Must-Know Interview Points, and the Cheat Sheet's Key Numbers/flowchart) could not be confirmed against this source this session — needs a matching citation or correction. --> [HTTP/2](https://almanac.httparchive.org/en/2024/http) addressed this with multiplexing: multiple request-response streams over a single TCP connection, plus header compression. (HTTP/2's original server-push feature saw negligible real-world adoption and was [removed from Chrome and other Chromium browsers in 2022](https://developer.chrome.com/blog/removing-push).) HTTP/2 now carries 51% of global web traffic. Its main limitation remains TCP: a single lost packet stalls all streams until TCP retransmits, creating a "TCP-level" head-of-line blocking problem that multiplexing doesn't solve.

[HTTP/3](https://datatracker.ietf.org/doc/html/rfc9114) (June 2022) replaces TCP with [QUIC](https://datatracker.ietf.org/doc/html/rfc9000), a UDP-based transport with TLS 1.3 built-in. QUIC's key innovations: (1) connection establishment requires one round-trip instead of two (1-RTT vs. 2-RTT), (2) subsequent connections send requests immediately (0-RTT) on existing keys, (3) each stream independently traverses the network—a lost packet affects only that stream, not all streams. <!-- PROOFREADER FLAG: "95% browser support," "30% mobile latency improvement," and "adoption plateaued at ~21% as of Q2 2026" have no citations. The Q2 2026 adoption figure is also a very specific, currently-dated claim that could not be verified against any source this session (recurs in Common Mistakes #3, Cheat Sheet Key Numbers, and Revision Exercise Q6) — needs a verified source or should be flagged to the reader as approximate/unverified. --> Despite 95% browser support and documented 30% mobile latency improvements, HTTP/3 adoption plateaued at ~21% as of Q2 2026, suggesting HTTP/2's 51% adoption already satisfies most workloads.

**Real-Time and Streaming Patterns**

WebSockets establish a full-duplex TCP connection after an HTTP upgrade handshake, enabling bidirectional communication. They offer the lowest post-connection latency for interactive applications (multiplayer games, trading platforms, collaborative editors) but are stateful: servers must track per-client connections, limiting horizontal scalability without sticky sessions.

Server-Sent Events (SSE) stream data one-way from server to client over HTTP. The protocol is HTTP-native with automatic reconnection and structured, typed events—[OpenAI's streaming API](https://developers.openai.com/api/docs/guides/streaming-responses) uses SSE to emit semantic events like `response.created` and `response.output_text.delta`. SSE scales horizontally (stateless) and fits well with modern infrastructure. The trade-off: unidirectional only.

Long polling is the fallback: the client repeatedly polls for updates. It works universally but creates O(requests) overhead per poll cycle and higher perceived latency—use only when better options are unavailable.

gRPC streaming runs bidirectional streams over HTTP/2, providing strong typing and flow control but works poorly for browser clients without gRPC-Web transpilers.

**Idempotency and Reliability**

[RFC 9110 Section 9.2.2](https://datatracker.ietf.org/doc/html/rfc9110) defines idempotent HTTP methods (GET, HEAD, PUT, DELETE, OPTIONS, TRACE): multiple identical requests produce the same result as a single request. POST is non-idempotent by default.

Application-level idempotency goes deeper. [Stripe's Idempotency-Key pattern](https://docs.stripe.com/api/idempotent_requests) requires clients to pass a unique value in the `Idempotency-Key` header. The server compares the incoming parameters against the original request and errors if they differ (guarding against accidental reuse of a key with a different payload), and it saves the resulting status code and body — success or failure — the first time that key is used. On retry with the same key, the server returns the cached result. This exact-once semantics is now standard for payment processors, financial APIs, and any system where retries must not cause duplicates.

**API Versioning**

URL path versioning (`/api/v1/users`) is most explicit and cache-friendly; most major APIs (Twitter, Facebook, Airbnb) use it. Query parameter versioning (`/api/users?version=v1`) keeps URLs cleaner but is less discoverable. Header versioning decouples versioning from URL structure. Semantic versioning (Major.minor.patch) tracks breaking changes, backward-compatible additions, and patches. The fundamental challenge: maintaining multiple versions simultaneously is costly; the goal is to deprecate old versions, not support them forever.

**Asynchronous Request-Reply Pattern**

Not all operations complete within a request-response cycle. Generating a large report, processing a bulk migration, or sending 10,000 notifications requires asynchronous handling. [Azure's pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/asynchronous-request-reply) works as follows: (1) POST returns HTTP 202 (Accepted) with a `Location` header pointing to a status endpoint and a `Retry-After` header suggesting polling interval, (2) client polls the status endpoint receiving HTTP 200 (pending), HTTP 303 (See Other with redirect to result), or error codes, (3) server uses a message broker for background processing. The pattern decouples front-end responsiveness from back-end work.

### 2. Applying It — A Worked Mini-Scenario

Build a payment system for an e-commerce platform. The system must:
- Process credit-card payments reliably without double-charging on network failures
- Support high concurrency (1M+ customers)
- Return confirmation to the user in under 200ms
- Eventually settle payments with external gateways asynchronously

**API choice**: You choose gRPC for internal service-to-service (payment processor → settlement service, fraud detector, ledger) and REST for the client-facing API. Why? gRPC's bidirectional streaming with flow control handles the high-throughput internal mesh; REST's familiarity and browser compatibility suit the user-facing layer.

**Protocol choice**: HTTP/2 for internal services (already widely supported by go/grpc infrastructure), HTTPS/REST for public endpoints. You skip HTTP/3 because your datacenter network does not face mobile latency constraints.

**Idempotency**: The client generates a UUID (`Idempotency-Key` header) for each payment attempt. POST `/charge` returns HTTP 202 with a `Location` header pointing to `/charge-status/{request-id}`. The backend enqueues the charge to a Kafka topic, scoping the UUID by merchant_id + customer_id + amount. If the client retries due to network timeout, the server returns the cached result (already charged, or error if the charge failed).

**Real-time updates**: User sees "Processing..." immediately. The client polls `/charge-status/{request-id}` every 2 seconds (with `Retry-After` guidance). When complete, the endpoint returns HTTP 303 redirecting to `/charge-result/{charge-id}` containing the transaction receipt. For latency-sensitive clients (mobile), you offer WebSocket `/charges-live` for server-pushed updates as an opt-in alternative, but default to polling because WebSockets require statefulness.

**Versioning**: Your API is at `/api/v2/charge` (you deprecated v1 last year). Internal gRPC services use semantic versioning in the `.proto` file; clients can negotiate via gRPC's built-in version negotiation.

```mermaid
sequenceDiagram
    participant Client
    participant Gateway as API Gateway
    participant gRPC as gRPC Services
    participant Queue as Message Broker
    participant Status as Status Endpoint

    Client->>Gateway: POST /api/v2/charge<br/>(Idempotency-Key: UUID)
    activate Gateway
    Gateway->>Queue: Enqueue charge with UUID
    Gateway-->>Client: 202 Accepted<br/>Location: /charge-status/{request-id}<br/>Retry-After: 2s
    deactivate Gateway

    activate Client
    Note over Client: Option 1: HTTP Polling
    loop Every 2 seconds
        Client->>Status: GET /charge-status/{request-id}
        activate Status
        alt Still Processing
            Status-->>Client: 200 OK (Pending)
        else Completed
            Status-->>Client: 303 See Other<br/>Location: /charge-result/{charge-id}
        end
        deactivate Status
    end

    Note over Client: Option 2: WebSocket Upgrade (Low Latency)<br/>client-side only if needed
    Client->>Gateway: WebSocket /charges-live
    activate Gateway
    Gateway->>gRPC: gRPC bidirectional stream<br/>(internal service mesh)
    activate gRPC
    gRPC->>Queue: Process charge
    gRPC-->>Gateway: Charge result (via stream)
    Gateway-->>Client: Server-pushed update
    deactivate gRPC
    deactivate Gateway
    deactivate Client

    Client->>Status: GET /charge-result/{charge-id}
    activate Status
    Status-->>Client: 200 OK + receipt
    deactivate Status
```
*Figure: Payment charge processing flow showing API gateway translation from REST to gRPC backend services, asynchronous 202 Accepted pattern with polling, idempotency key scoping to prevent duplicates, and optional WebSocket upgrade for real-time updates. The gateway translates REST to gRPC internally while maintaining the stateless 202+polling contract externally; clients default to polling but can opt into WebSocket for lower latency.*

### 3. Trade-offs & Decision Table

| Scenario | Choose | Why | Trade-off |
|----------|--------|-----|-----------|
| Public API, broad client support | REST + HTTP/2 | Simplicity, browser tooling, cache-friendly | Verbose, over/under-fetching with nested data |
| Complex frontend data needs | GraphQL | Precise field selection, single request | Query complexity, caching complexity, federation overhead |
| Internal service mesh, high throughput | gRPC + HTTP/2 | Binary, multiplexing, unary+streaming in one framework | Not browser-friendly without transpilers, steeper ops complexity |
| Real-time bidirectional (gaming, chat) | WebSocket | Lowest post-connection latency, true bidirectionality | Stateful (sticky sessions), resource-intensive, manual reconnection |
| Real-time server-to-client (notifications, streaming) | Server-Sent Events | HTTP-native, stateless, automatic reconnection, simple | Unidirectional, no client-to-server streaming |
| Mobile, high-RTT networks | HTTP/3 + QUIC | 0-RTT, stream independence, 30% latency gain | Plateau adoption (21%), ecosystem immaturity, OS-dependent QUIC quality |
| Long-running operations | 202 Accepted + polling | Decouples front-end from back-end, allows scaling | Higher perceived latency, complexity of status endpoints |
| Payment APIs, financial transactions | Idempotency-Key + POST | Exact-once semantics, safe retries | Storage overhead for key metadata, TTL management complexity |

### 4. Common Mistakes

1. **Choosing REST for internal service mesh**, then adding gRPC later. You end up dual-supporting both, fragmenting your engineering culture. Decide early: internal is gRPC; external is REST/GraphQL.

2. **Over-fetching in REST without considering GraphQL**. Frontend requests `/users/123` then `/users/123/orders` then `/users/123/invoices`—three round trips for data a GraphQL client fetches in one. For complex backends, this taxes both client and server.

3. **Assuming HTTP/3 adoption is automatic**. At 21% global adoption and 51% HTTP/2 dominance (Q2 2026), HTTP/2's multiplexing already solved most problems. Switching is not free; measure your workload first.

4. **Implementing idempotency via application logic only, forgetting the Idempotency-Key header**. Even if your mutation is idempotent (e.g., `PUT /users/123`), if two requests race, both might execute before the response caches. The header scopes by client identity and operation to prevent this.

5. **Polling forever instead of versioning**. If you poll the status endpoint and the server is down, you poll indefinitely. Use `Expires` headers to clean up abandoned requests, and version your status endpoint so you can evolve it.

6. **Choosing WebSocket for a read-heavy use case** (e.g., displaying live stock tickers). WebSocket excels at bidirectional interaction; if you only need server-to-client updates, SSE is simpler, stateless, and scales horizontally without sticky sessions.

### 5. Must-Know Interview Points

- **HTTP/1.1 vs HTTP/2 vs HTTP/3**: 1.1 is serial + persistent connections; 2 adds multiplexing over TCP; 3 replaces TCP with QUIC, enabling 0-RTT and per-stream delivery.
- **Head-of-line blocking**: HTTP/2 multiplexes streams but one lost TCP packet stalls all streams; HTTP/3 fixes this via per-stream QUIC delivery.
- **gRPC vs REST**: gRPC is 10–100x faster (Protocol Buffers + multiplexing), internal-only; REST is simpler, public-facing, browser-friendly.
- **Idempotency-Key**: UUID header scoped by tenant + operation to ensure retries don't duplicate side effects. Standard for payment APIs.
- **202 Accepted pattern**: Return immediately with Location header + Retry-After; client polls the status endpoint. Decouples front-end from long-running work.
- **WebSocket vs SSE**: WebSocket is bidirectional, lowest latency, stateful; SSE is unidirectional, stateless, HTTP-native, better for server-to-client only.
- **GraphQL adoption**: 340% growth among Fortune 500; solves over/under-fetching but adds operational complexity (query limits, caching, federation).

### 6. Common Interview Questions (with Crisp Answers)

**Q: How would you design the API for a real-time notification system?**
A: Use SSE for browser clients (stateless, automatic reconnection) and WebSocket for mobile (lower latency). Offer both paths; default to SSE. Backend fans out via message queue, not direct pushes.

**Q: Why is gRPC not suitable for public APIs?**
A: gRPC requires a binary Protocol Buffers schema and HTTP/2. Browsers cannot directly call gRPC endpoints (no native gRPC-Web support), and public clients often expect REST/JSON. Use gRPC-Web or a REST facade if you must expose gRPC services publicly.

**Q: A client retries a payment request after a timeout. How do you prevent double-charging?**
A: Use an `Idempotency-Key` header with a client-generated UUID. Server scopes by tenant + operation + request body hash and caches the result. Retry with the same key returns the cached outcome.

**Q: When should you version an API?**
A: Immediately, on day one. Use URL path versioning (`/api/v1`) for clarity. Deprecate old versions with published timelines (6–12 months). Never maintain more than 2 versions simultaneously; the cost is too high.

**Q: How does HTTP/3 improve latency?**
A: It replaces TCP with QUIC, reducing initial connection to 1-RTT instead of 2-RTT (TCP + TLS). Subsequent connections use 0-RTT, sending data immediately on existing keys. Per-stream delivery avoids TCP head-of-line blocking.

**Q: You have 10,000 concurrent clients polling a status endpoint. What's the risk?**
A: Thundering herd. Add exponential backoff, randomized Retry-After values, and consider webhooks (server-initiated callbacks) or long polling to reduce query storms.

**Q: What's the difference between idempotent HTTP methods and the Idempotency-Key header?**
A: HTTP methods (GET, PUT, DELETE) are idempotent by design; POST is not. The Idempotency-Key header is application-level idempotency, letting any operation (including POST) be retried safely by scoping its result.

**Q: Should you use GraphQL or REST for a new mobile app backend?**
A: If the frontend has complex, varying data needs (search filters, nested pagination), GraphQL saves bandwidth and round trips. If the backend is simple CRUD, REST's simplicity wins. Most teams choose REST first and add GraphQL later via federation or separate query endpoint.

**Q: How do you handle WebSocket disconnections?**
A: Client implements exponential backoff with jitter to reconnect. Server sends periodic pings to detect stale connections. Store in-flight messages in a persistent queue (e.g., Redis) so clients can resume from the last seen message ID on reconnect.

### 7. One-Page Cheat Sheet

| Concept | Definition | Trade-off |
|---------|-----------|-----------|
| **REST** | Stateless, resource-oriented, HTTP verbs | Simple, verbose, over/under-fetching with nested data |
| **gRPC** | RPC using Protocol Buffers + HTTP/2 | Fast (10–100x), binary, not browser-native |
| **GraphQL** | Query language for precise data selection | Flexible, complex caching, federation overhead |
| **WebSocket** | Persistent bidirectional TCP connection | Low latency post-handshake, stateful, hard to scale |
| **SSE** | Server-pushed events over HTTP | Stateless, automatic reconnection, unidirectional only |
| **HTTP/1.1** | Serial requests over persistent TCP | Simple, head-of-line blocking, two round-trip TLS |
| **HTTP/2** | Multiplexed streams over TCP | Solves HOL for many workloads, TCP-level HOL remains |
| **HTTP/3** | Multiplexed streams over QUIC (UDP) | 1-RTT setup, 0-RTT resumption, plateau adoption (21%) |
| **Idempotency-Key** | UUID header scoping operation state | Prevents double-charging, storage overhead for metadata |
| **202 Accepted** | Async request-reply with polling | Decouples front-end, higher perceived latency |

**Key Numbers:**
- gRPC: 3–10x smaller payloads (Protocol Buffers vs JSON), 10–100x faster serialization (benchmarks)
- HTTP adoption (Q2 2026): HTTP/2 51%, HTTP/1.x 27.8%, HTTP/3 21%
- HTTP/3 mobile latency: ~30% improvement on high-RTT networks
- GraphQL adoption: +340% among Fortune 500 (2022–2024)
- REST idempotent methods: GET, HEAD, PUT, DELETE, OPTIONS, TRACE
- POST: non-idempotent (creates new resources per call)

**Protocol Selection Flowchart:**
1. External API? → REST (simplicity) or GraphQL (complex data shaping)
2. Internal service mesh? → gRPC (throughput, streaming)
3. Real-time bidirectional? → WebSocket
4. Real-time server-to-client only? → SSE
5. Long-running operations? → 202 Accepted + polling
6. Mobile, high-RTT? → HTTP/3 (if ecosystem supports it); else HTTP/2

### 8. Revision Exercises

**Question 1:** Why does HTTP/2 multiplexing not eliminate head-of-line blocking entirely?
*Answer:* HTTP/2 multiplexes streams over a single TCP connection, but TCP retransmits lost packets sequentially. A single lost packet pauses all streams until TCP recovers it—this is TCP-level head-of-line blocking. HTTP/3's QUIC fixes this by running each stream independently; a lost packet affects only that stream.

**Question 2:** You are designing an API for a notification service that must deliver 1M events/second to browsers. Should you use WebSocket or SSE?
*Answer:* SSE. WebSocket requires maintaining a stateful connection per client on the server, making horizontal scaling complex. SSE uses HTTP's native streaming; servers remain stateless, and load balancers can route freely. The trade-off: SSE is unidirectional, but notifications are one-way by definition.

**Question 3:** A payment API implements `PUT /charge/{id}` to be idempotent (repeated PUTs with the same body produce the same charge). Is this sufficient to prevent double-charging on network failures?
*Answer:* No. If two requests arrive simultaneously before the first response, both may execute before the response caches. Use the Idempotency-Key header instead: client sends a UUID scoped by merchant + customer, and the server caches the result by key. This prevents duplicates even with concurrent requests.

**Question 4:** Your mobile app polls a status endpoint every 2 seconds. 10,000 clients do this simultaneously. What happens?
*Answer:* Thundering herd: 5,000 QPS sustained. Mitigate with Retry-After headers (spread polling intervals), exponential backoff with jitter, or switch to webhooks (server-initiated callbacks) or long polling. Also consider SSE or WebSocket for lower overhead.

**Question 5:** GraphQL is 340% more adopted by Fortune 500 companies. When should you choose it over REST?
*Answer:* Choose GraphQL when the frontend has complex, varying data needs (e.g., a search UI with optional filters, facets, nested pagination). REST forces fixed endpoints; GraphQL lets the client shape the response. For simple CRUD, REST's simplicity wins. Also consider federation cost: does your team have the expertise to manage schema federation across teams?

**Question 6:** HTTP/3 offers 0-RTT and 30% mobile latency improvements, yet adoption is only 21%. Why might a new system still choose HTTP/2?
*Answer:* HTTP/2 at 51% adoption already handles most workloads efficiently via multiplexing. HTTP/3 benefits most mobile scenarios with high RTT; datacenters see less gain. Adoption is slow due to ecosystem immaturity (QUIC implementation quality varies by OS), CDN support gaps, and the reality that HTTP/2 solved the main pain point (TCP head-of-line blocking in many cases). Measure your workload before switching.
