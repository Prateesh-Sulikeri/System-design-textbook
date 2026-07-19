---
title: Caching
topic: caching
generated_by: researcher
model: claude-haiku
stage: research
status: complete
created: 2026-07-18
---

# Summary

Caching is the practice of storing frequently accessed data in a fast, intermediate layer between applications and slower persistent storage, reducing latency and database load. It is fundamental to system design at scale: nearly every production system uses caching at multiple layers (browser, CDN, application, database) to meet performance SLAs. Cache design involves critical trade-offs between consistency, latency, and complexity that differ across use cases.

# Key Concepts

- **Cache-aside (lazy loading)**: Application checks cache on read miss, fetches from database, and populates cache manually
- **Read-through**: Cache system automatically loads data from database on miss, transparent to application
- **Write-through**: Write updates both cache and database synchronously
- **Write-behind (write-back)**: Write updates cache first, database updated asynchronously
- **Write-around**: Bypass cache on write, populate only on subsequent reads
- **Eviction policies**: Algorithms determining which entries to remove when cache reaches capacity
  - LRU (Least Recently Used): Evicts entries not accessed for longest period
  - LFU (Least Frequently Used): Evicts entries with lowest access frequency
  - TTL (Time-To-Live): Expiration-based removal after fixed duration
- **CDN caching**: Edge caching for geographically distributed content delivery
- **Cache-Control headers**: HTTP directives governing cache behavior (max-age, s-maxage, no-cache, no-store, must-revalidate, public, private, immutable, stale-while-revalidate)
- **Distributed caches**: Multi-server caching systems (Redis, Memcached)
- **Cache invalidation**: Strategies to remove or update stale cached data
- **Cache stampede (thundering herd)**: Problem where multiple requests simultaneously regenerate expired cache entries, overwhelming origin
- **Cache coherence**: Maintaining consistency of shared data across multiple cache copies
- **Staleness and consistency**: Trade-off between serving fresh data and maintaining low latency

# Important Facts

- RFC 9111 (published June 2022) is the current IETF standard for HTTP caching, obsoleting RFC 7234
- Redis supports multiple data structures: strings, hashes, lists, sets, sorted sets, streams, with persistence via RDB snapshots and AOF (Append-Only File)
- Memcached supports only key-value strings with maximum value size of 1MB, no persistence by design
- Redis uses single-threaded event-loop architecture (Redis 7+ adds I/O threading for network operations)
- Memcached uses multi-threaded architecture for better scaling on multi-core machines for simple key-value workloads
- LRU eviction operates in O(1) time, suitable for dynamic workloads; LFU eviction adds complexity but performs better for stable, skewed access patterns
- Write-through delivers strong consistency with approximately 6ms combined latency (doubled write cost); write-behind reduces latency to <0.5ms but risks data loss on crash
- Write-around caching addresses cache pollution by preventing rarely-read writes from consuming cache space
- Cache stampede mitigation strategies include: distributed locking, request coalescing, stale-while-revalidate headers, TTL jitter (±10-20% randomization), and probabilistic early recomputation
- Redis LFU implementation uses probabilistic counters with logarithmic decay to track frequency with minimal overhead
- CDN request coalescing can reduce origin requests by 90%+ during cache stampedes by collapsing concurrent misses for same key
- Cache-Control s-maxage directive overrides max-age for shared caches (proxies, CDNs), enabling separate browser vs. CDN cache lifetimes
- Adaptive Replacement Cache (ARC) is a self-tuning algorithm balancing LRU (recency) and LFU (frequency) dynamically based on workload

# Interesting Implementation Details

- **Redis Cluster**: Automatic sharding across nodes with Redis maintaining consistent hash ring; supports replication for high availability
- **Memcached distributed pooling**: Multiple memcached servers form single virtual memory pool, distributed via consistent hashing; clients retrieve same key from same server, eliminating cache coherence issues
- **CDN cache purging strategies**: Modern CDNs support tag-based invalidation (tag responses, purge by tag for one-update-affecting-multiple-pages), soft purge (mark stale, serve stale while revalidating in background), and URL-specific purge via API
- **Vercel CDN architecture**: Supports tiered cache-control headers (Cache-Control for browser, CDN-Cache-Control for CDN, Vercel-CDN-Cache-Control for Vercel-specific behavior); static files auto-cached for deployment lifetime
- **Memcached at scale**: Meta processes 5 billion Memcached requests per second, using consistent hashing across thousands of servers
- **Cache stampede prevention in practice**: Use lease tokens to reject stale cache updates after invalidation window closes; combine multiple strategies (e.g., locking + TTL jitter) for defense in depth
- **Consistency patterns in practice**: Production systems explicitly separate critical paths (payments, inventory) requiring strong consistency with minimal caching from non-critical paths (feeds, metrics, recommendations) where eventual consistency is acceptable

# Prerequisite Concepts Assumed

This topic assumes readers understand TCP/IP networking fundamentals (HTTP request/response), basic database concepts (primary keys, indexes, query performance), distributed systems basics (eventual consistency, replication), and performance terminology (latency, throughput, SLA). Knowledge of load balancing helps motivate why caching is used downstream of load balancers.

# Modern Relevance / Current Usage (2024+)

Redis dominates production deployments with 82% market share in in-memory data stores as of 2026. A major shift occurred in March 2024 when Redis Labs changed licensing from BSD to dual RSALv2/SSPLv1, prompting the Linux Foundation to fork Valkey (7.2.4 base), now at version 8.1 (March 2026) and adopted by AWS ElastiCache as default engine. Redis Cloud, AWS ElastiCache, and Google Cloud Memorystore are industry-standard managed services. Memcached remains relevant for extreme-scale pure key-value scenarios (Meta, Pinterest), but Redis is recommended for most applications due to rich features and active development. CDN caching is standard across all major platforms (Vercel, Cloudflare, AWS CloudFront, Akamai), with cache-control headers and stale-while-revalidate becoming essential for SPA/API-driven architectures. Session caching, user profile caching, and real-time leaderboards heavily rely on Redis. For 2025-2026, multi-region active-active caching and edge computing patterns (caching closer to users) have become critical for global SaaS platforms.

# Further Investigation

- Detailed analysis of cache coherence protocols (MSI, MESI, MOSI, MOESI) and their applicability to distributed caching beyond traditional multiprocessor systems
- Quantitative comparison of cache stampede mitigation strategies under different failure modes (network partition, cache node crash)
- Deep dive into when weak consistency (eventual) is acceptable versus when strong consistency is required; PACELC theorem implications for cache design
- Implementation details of probabilistic early expiration (randomized TTL) versus deterministic approaches in production
- Performance characteristics of hybrid LRU/LFU strategies as implemented in modern caches (Redis 7+, Memcached with LRU-K)
- Cross-CDN cache invalidation coordination and stale-serving policies during global failures
- Memory efficiency and operational costs of different cache backends (Redis memory overhead vs. Memcached simplicity)

# Sources

- https://datatracker.ietf.org/doc/html/rfc7234
- https://httpwg.org/specs/rfc9111.html
- https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control
- https://redis.io/blog/lfu-vs-lru-how-to-choose-the-right-cache-eviction-policy/
- https://redis.io/docs/latest/operate/rs/databases/memory-performance/eviction-policy/
- https://redis.io/glossary/cache-coherence/
- https://redis.io/docs/latest/develop/
- https://memcached.org/about
- https://www.systemoverflow.com/learn/caching/cache-invalidation/write-path-patterns-write-through-write-behind-and-cache-aside-with-delete-on-write
- https://www.enjoyalgorithms.com/blog/write-around-caching-pattern/
- https://www.kunalganglani.com/learning-paths/backend-developer/be-caching-invalidation
- https://www.enjoyalgorithms.com/blog/read-through-caching-strategy/
- https://bugfree.ai/knowledge-hub/dealing-with-cache-stampede-and-thundering-herd
- https://systemdr.substack.com/p/the-thundering-herd-problem-mitigation
- https://vercel.com/docs/caching/cdn-cache
- https://dev.to/ahsanfarooq210/caching-consistency-and-trade-offs-designing-scalable-distributed-systems-3nlf
- https://designgurus.substack.com/p/redis-vs-memcached-vs-keydb-the-2026
- https://scalegrid.io/blog/redis-vs-memcached/
