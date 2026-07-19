---
title: APIs and Protocols
topic: apis-protocols
generated_by: researcher
model: claude-haiku
stage: research
status: complete
created: 2026-07-19
---

# Summary

APIs and protocols are the foundational mechanisms that enable distributed systems to communicate reliably and efficiently across networks. This topic encompasses both the architectural patterns (REST, RPC, GraphQL) used to structure API contracts and the underlying transport protocols (HTTP/1.1, HTTP/2, HTTP/3 with QUIC, WebSocket, Server-Sent Events) that carry the actual data. Engineers must understand the trade-offs between these choices—synchronous vs. asynchronous communication, request-response vs. streaming, protocol translation, versioning strategies, and idempotency guarantees—to select the right combination for a given system's latency, throughput, reliability, and scalability requirements.

# Key Concepts

**API Architectural Patterns:**
- REST (Representational State Transfer): Stateless, resource-oriented architecture using HTTP verbs (GET, POST, PUT, DELETE)
- RPC (Remote Procedure Call): Function-call semantics for distributed systems; includes gRPC (binary, multiplexed, using Protocol Buffers)
- GraphQL: Query language for APIs enabling clients to request exactly the data they need
- tRPC: TypeScript-focused RPC leveraging type systems for API contracts

**Transport Protocols & Technologies:**
- HTTP/1.1: Persistent connections via Connection: keep-alive; serial request processing with pipelining (unreliable in practice)
- HTTP/2: Multiplexing, server push, header compression (HPACK), built on TCP
- HTTP/3: Uses QUIC (UDP-based), 0-RTT connection resumption, independent stream delivery eliminating head-of-line blocking
- QUIC: Transport protocol with TLS 1.3 built-in, connection migration, per-stream flow control

**Real-Time & Streaming Patterns:**
- WebSocket: Full-duplex, bidirectional persistent connection after HTTP upgrade handshake
- Server-Sent Events (SSE): One-way, HTTP-native server-to-client streaming with automatic reconnection
- Long Polling: Client repeatedly polls for updates; fallback when better options unavailable
- gRPC streaming: Bidirectional and server-initiated streaming over HTTP/2
- Webhooks: Server-initiated HTTP callbacks to registered client URLs

**API Design Concerns:**
- API versioning: URL path, query parameter, header-based, or consumer-based strategies
- Idempotency: Ensuring repeated identical requests produce the same outcome; critical for retries in unreliable networks
- Request-response patterns: Synchronous immediate responses vs. asynchronous patterns (202 Accepted + polling or callbacks)
- API gateways: Layer 7 intermediaries for protocol translation, load balancing, authentication, rate limiting, caching

# Important Facts

**HTTP/3 and QUIC RFCs:**
- RFC 9114 (June 2022) defines HTTP/3 mapping over QUIC version 1 with mandatory TLS 1.3
- RFC 9000, 9001, 9002 (May 2021) define core QUIC specifications
- QUIC combines TCP and TLS handshakes into one round-trip; subsequent connections support 0-RTT request sending

**Connection Setup Improvements:**
- HTTP/1.1 and HTTP/2 require two round-trips for full TLS handshake
- HTTP/3 requires one round-trip (1-RTT) for new connections
- Subsequent HTTP/3 connections can send requests immediately (0-RTT) on existing keys

**Head-of-Line Blocking:**
- HTTP/2 multiplexes streams over a single TCP connection; one lost packet stalls all streams
- HTTP/3 runs each stream independently over QUIC, allowing unaffected streams to continue on separate routes

**gRPC and Protocol Buffers:**
- gRPC uses Protocol Buffers (proto3) as default IDL and serialization format
- Protobuf binary encoding is 3–10x smaller than JSON and faster to serialize/deserialize
- protoc compiler with gRPC plugin generates client/server code across 10+ languages (Java, Go, Python, C++, Rust, Ruby, etc.)

**Idempotency RFC Standards:**
- RFC 9110 Section 9.2.2 defines idempotent methods: GET, HEAD, PUT, DELETE, OPTIONS, TRACE
- POST is non-idempotent by default (creates new resources on each call)
- Stripe and other payment processors implement idempotency via `Idempotency-Key` header (client generates unique ID per operation)

**API Versioning Strategies:**
- URL path versioning (`/api/v1/users`): Most explicit, cache-friendly, widely adopted by major APIs (Twitter, Facebook, Airbnb)
- Query parameter versioning (`/api/users?version=v1`): Cleaner URLs but less discoverable
- Header versioning: Decouples versioning from URL structure
- Semantic versioning: Major.minor.patch format tracking breaking changes, backward-compatible additions, and patches

**Asynchronous Request-Reply Pattern:**
- Client makes POST, receives HTTP 202 (Accepted) with Location header and Retry-After suggestion
- Client polls status endpoint; server returns 200 (pending), 303 (See Other for redirect), or 4xx/5xx (error)
- Recommended over long polling where client controls timing and expects faster responses

**Real-Time Communication Trade-offs:**
- WebSockets: Lowest latency post-connection, true bidirectional, requires manual reconnection logic; stateful (clients bound to server process)
- SSE: HTTP-native, automatic reconnection, one-way, no client buffering; scales better than WebSockets (stateless)
- Long Polling: Works universally, high overhead (reconnection per poll), higher latency; fallback only
- gRPC streaming: Strong typing, flow control, multiplexing; best for internal service-to-service communication

**API Gateway Functions:**
- Protocol translation: Convert HTTP ↔ gRPC, gRPC ↔ GraphQL, REST ↔ WebSocket
- Load balancing: Distribute requests across backend instances (Round Robin, Least Connections algorithms)
- Security enforcement: OAuth 2.0, JWT validation, rate limiting, DDoS protection
- Caching: Store frequently accessed responses; return 304 Not Modified when appropriate

**Streaming API Patterns:**
- OpenAI uses Server-Sent Events (SSE) for streaming responses with semantic, typed events (`response.created`, `response.output_text.delta`, `response.completed`)
- Cursor-based resumption: Each event has an ID; client re-sends last-seen ID on reconnect for server to resume
- Heartbeats: Periodic pings detect dead connections; SSE uses comment lines, WebSocket uses ping/pong frames, gRPC uses keepalive pings

# Interesting Implementation Details

**Google QUIC → IETF QUIC Evolution:**
Akamai deployed Google QUIC starting in 2016 and by 2018 had nearly as many QUIC endpoints as Google itself. The evolution from Google's proprietary QUIC to IETF standard (RFC 9000–9002, 9114) involved separating application-layer protocols from transport mechanics, creating "application-independent transport primitives." This allowed QUIC deployment beyond HTTP/3 (now used by non-HTTP protocols), and companies like Microsoft contributed to interop efforts like quictls (OpenSSL integration) now supporting Node.js and cURL.

**GraphQL Federation at Scale:**
By 2024, less than 30% of enterprises use GraphQL, but adoption surged 340% among Fortune 500 companies (Postman 2024 report). GitHub's mobile app reduced data usage by 60% via GraphQL. However, federation complexity remains a barrier—GraphQL Federation adoption is projected at ~30% of GraphQL-using enterprises by 2027 (vs. <5% in 2024), indicating large orgs solve API sprawl and multi-team governance with federated schemas.

**gRPC in Microservices:**
gRPC excels for internal service-to-service communication because it provides unary calls, client streaming, server streaming, and bidirectional streaming in a single framework with per-stream flow control, eliminating the need to mix multiple transport technologies. The binary Protocol Buffers format and HTTP/2 multiplexing make gRPC 10–100x faster for serialization than JSON-over-REST in benchmark scenarios, though trade-offs include less browser-friendly APIs and steeper operational complexity.

**HTTP/3 Adoption Reality (2024–2026):**
As of Q2 2026, HTTP/3 accounts for 21.04% of global web requests (up only 0.54% year-over-year from Q2 2025), showing adoption plateau rather than acceleration. However, HTTP/3 is supported by 95%+ of modern browsers and 40% of the top 10M websites. Cloudflare reported HTTP/3 reducing mobile latency by ~30%, yet growth stalled likely due to ecosystem maturity (HTTP/2 already solved TCP congestion well enough for most use cases) and deployment complexity. HTTP/2 remains dominant at 51.16%, with HTTP/1.x (27.80%) persisting mainly in bot traffic, datacenter API calls, and legacy systems.

**Stripe's Idempotency Implementation Pattern:**
Stripe pioneered the `Idempotency-Key` header approach: clients generate a unique UUID per business operation and send it with POST requests. The server scopes the key by tenant + operation name, hashes the request body to prevent key reuse for different payloads, and records operation state (pending, completed, failed). On retry with the same key, the server either returns the cached result or recovers and completes the operation. This exact-once semantics pattern, combined with client-side exponential backoff + jitter, became the de facto standard for payment processors and financial APIs.

**Azure's Asynchronous Request-Reply Pattern:**
Microsoft's architecture pattern recommends: (1) POST returns HTTP 202 with Location header to status endpoint and Retry-After header, (2) client polls status endpoint receiving 200 (pending), 303 (redirect to result when complete) or error codes, (3) server uses separate queue (message broker) for background processing. The pattern emphasizes including Expires header to limit status resource retention and supporting DELETE on the status endpoint for client-initiated cancellation with compensating transactions.

# Prerequisite Concepts Assumed

Readers should understand TCP/IP networking fundamentals (ports, sockets, TCP three-way handshake), HTTP basics (request/response, verbs, status codes), synchronous vs. asynchronous execution models, and the notion of stateless service design. Familiarity with network latency concepts (RTT, bandwidth, jitter) and basic database transactions (ACID properties, idempotency in state changes) will help contextualize why certain protocol choices matter for distributed systems. Understanding JSON serialization and the concept of schema evolution (adding/removing fields) is also helpful for discussing API versioning strategies.

# Modern Relevance / Current Usage (2024+)

REST remains the dominant public API paradigm due to broad developer familiarity and HTTP tooling maturity; however, GraphQL adoption has surged 340% among Fortune 500 companies as of 2024, with enterprises using it to solve API sprawl and multi-team coordination challenges (projected 30% of GraphQL users adopting federation by 2027). gRPC is the near-universal standard for internal service-to-service communication in microservices architectures (Netflix, Uber, Google Cloud Platform all rely on it). HTTP/2 remains the practical consensus at 51% of web requests as of Q2 2026, while HTTP/3 adoption plateaued at ~21% (despite browser support and 30% mobile latency gains) likely because HTTP/2 already solved most performance pain points. WebSockets power real-time interactive applications (collaborative editors, multiplayer games, trading platforms), while SSE has seen renewed interest for AI streaming responses (OpenAI's API uses SSE-based streaming). API gateways (Kong, AWS API Gateway, Cloudflare Workers) are now essential infrastructure in cloud-native stacks for protocol translation, rate limiting, and authentication. Idempotency—via `Idempotency-Key` headers or resource-based PUT design—is standard practice for payment, financial, and high-reliability APIs (Stripe, Square, AWS payment services all mandate it).

# Further Investigation

1. **HTTP/3 Adoption Plateau:** The research shows HTTP/3 stalled at 21% global adoption despite 95% browser support and 30% mobile latency improvements. Further investigation should explore whether this plateau reflects ecosystem inertia, CDN vendor support gaps, OS kernel limitations on QUIC implementation, or simply that HTTP/2's 50% adoption already satisfies most use cases. Enterprise adoption rates by industry vertical (financial vs. SaaS vs. streaming) may differ significantly from aggregate web statistics.

2. **GraphQL vs. REST Trade-offs in Production:** While adoption is growing, the research shows GraphQL is less than 30% of enterprises but not yet established as the default for new systems. A deeper investigation of cost-benefit analyses in real organizations (query complexity algorithms, caching strategies, N+1 problem solutions) would clarify when GraphQL's flexibility justifies its operational overhead vs. REST's simplicity.

3. **gRPC Interoperability & Web Browser Access:** gRPC works well for backend-to-backend communication but is not directly callable from web browsers without protocol bridges (grpc-web). Further study on how enterprises handle web clients (gRPC-Web transpilers, separate REST facades, or hybrid gateway patterns) would clarify best practices for mixed-client architectures.

4. **Idempotency Key Expiration and Drift:** Stripe's idempotency implementation and similar systems use TTLs for stored idempotency keys. The research did not detail guidelines for choosing retention windows (hours vs. days) or failure modes when keys expire mid-operation. This affects retry logic design and failure recovery in long-running operations.

5. **API Gateway Selection Criteria:** The research identifies that gateways perform protocol translation and load balancing, but concrete comparison matrices (Kong vs. AWS vs. Cloudflare vs. Nginx) on feature coverage, performance, and operational complexity are needed to guide system designers.

6. **Streaming Protocol Selection at Scale:** The research outlines SSE, WebSocket, gRPC, and webhook patterns but lacks empirical data on how operators handle backpressure, connection limits, and recovery at hyperscale (millions of concurrent streams). This is particularly relevant for IoT, real-time analytics, and live video scenarios.

# Sources

- https://datatracker.ietf.org/doc/html/rfc9114
- https://grpc.io/docs/what-is-grpc/introduction/
- https://protobuf.dev/programming-guides/proto3/
- https://cloud.google.com/discover/idempotency
- https://wundergraph.com/blog/graphql-vs-federation-vs-trpc-vs-rest-vs-grpc-vs-asyncapi-vs-webhooks
- https://www.debugbear.com/blog/http3-quic-protocol-guide
- https://stripe.com/blog/idempotency
- https://konghq.com/blog/learning-center/what-is-an-api-gateway
- https://learn.microsoft.com/en-us/azure/architecture/patterns/asynchronous-request-reply
- https://www.postman.com/api-platform/api-versioning/
- https://developers.openai.com/api/docs/guides/streaming-responses
- https://streamkap.com/resources-and-guides/streaming-api-design-patterns
- https://www.akamai.com/blog/performance/http3-and-quic-past-present-and-future
- https://datatracker.ietf.org/doc/html/rfc9110
- https://blog.openreplay.com/websockets-sse-long-polling/
- https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-design
- https://technologychecker.io/blog/http-protocol-adoption
- https://almanac.httparchive.org/en/2024/http
