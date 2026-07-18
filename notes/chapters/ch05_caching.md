## Important Notes: Chapter 5 — Caching

<!-- Generated via quick-pass mode: no reasoner/educator pass. Recommend a full-mode regeneration pass before this is considered final-quality. -->

### Quick Context

Caching is the art of storing frequently accessed data in a fast, intermediate layer—reducing latency, database load, and cost. It's not optional: every production system uses caching at multiple layers (browser, CDN, application, database). The challenge isn't whether to cache, but *where* to cache, *what* to cache, *how long* to keep it, and *how to keep it consistent*. This chapter focuses on the design decisions that separate working systems from ones that collapse under load or serve stale data.

### 1. Core Concepts

**What caching actually does:** A cache intercepts requests before they hit the expensive origin (a database, an API, or persistent storage) and serves a pre-computed or recently-seen response instead. If the cache *hits* (the data is there), you avoid latency and load. If it *misses*, you fetch from origin and, ideally, store the result for next time. The math is simple: if 80% of requests hit a cache 10× faster than the database, your average latency drops to about 0.28× the no-cache baseline — roughly 3.5× faster overall.

**Why consistency matters:** Unlike compute, which is stateless and reproducible, cached data *can be wrong*. Data in the cache may differ from data in the origin (the source of truth). This inconsistency can range from harmless (showing yesterday's leaderboard) to catastrophic (returning wrong inventory counts). Cache design is really about choosing an acceptable consistency model and sticking to it.

**The cache-aside pattern (lazy loading):** Application reads from cache; if cache misses, fetch from database, then write to cache. The application owns the logic: "check cache, miss, load, store." It's the most common pattern because it's simple and separates cache logic from business logic. Downside: on cache cold start, every miss goes to the database sequentially, which can spike load. Typical flow: Check cache → cache miss → fetch from database (5ms) → write to cache (1ms) → return to client.

**Read-through pattern:** The cache system itself owns the fetch logic. On miss, the cache automatically fetches from database, stores the result, and returns it—transparent to the application. This simplifies application code but tightly couples the cache to the origin schema. Most managed caches (Redis, Memcached with wrapper libraries) support read-through via client libraries, not natively.

**Write-through pattern:** Every write updates both cache and database synchronously before returning to client. Strong consistency (every read sees the latest write), but high latency: roughly database write latency (5ms) plus cache write latency (1ms) = ~6ms combined. Used for critical paths (payments, inventory counts) where correctness outweighs speed. Risk: if cache fails, writes fail.

**Write-behind (write-back) pattern:** Write to cache immediately, return to client, then queue the database write for asynchronous processing (seconds or minutes later). Extremely low latency (<0.5ms), but risks data loss if the cache node crashes before the database write completes. Rarely used at scale without strict durability guarantees (e.g., Kafka-backed write queues).

**Write-around pattern:** Bypass the cache on write; the database is the sole owner. Reads repopulate cache lazily on miss. Prevents cache pollution (rarely-read data won't clutter the cache) but misses the cache immediately after a write, so the next read goes to the database anyway. Useful for bulk writes or one-time data.

**Cache-aside with delete on invalidation:** On write, persist to database first, then delete the cache entry. Reads will repopulate the cache on miss. Separates concerns well but introduces a race condition: if a read sneaks between the database commit and cache delete, it may load stale data. Lease tokens (a mechanism for rejecting updates after a grace period) can mitigate this.

**Eviction policies:** When a cache reaches capacity, it must remove (*evict*) old entries to make room for new ones. Two dominant strategies:

- **LRU (Least Recently Used):** Evicts the entry not accessed for the longest time. Simple (O(1) operation via linked lists), adapts to dynamic access patterns, works well for session or user-profile data. Downside: may evict frequently accessed but slightly older data during a scan of less popular items.
- **LFU (Least Frequently Used):** Evicts the entry with the lowest access count. Better for stable, skewed workloads (e.g., bestselling products stay cached while niche items evict). More complex to implement; [Redis LFU uses probabilistic counters](https://redis.io/blog/lfu-vs-lru-how-to-choose-the-right-cache-eviction-policy/) to reduce overhead. Downsides: slower to adapt if access patterns shift suddenly; old "hot" data can pollute cache even if no longer relevant.

**TTL (Time-To-Live) eviction:** Entries automatically expire after a fixed duration (e.g., 1 hour). Simple but rigid—doesn't adapt to actual usage. Often combined with LRU/LFU: when the cache is full, evict expired entries first, then LRU/LFU.

**Cache stampede (thundering herd):** When a popular cache entry expires, many concurrent requests simultaneously fetch from the database to repopulate it, overwhelming the origin. A single popular key expiring can spike database load 100×. Mitigation strategies: (1) Distributed locking—only one request fetches; others wait or get stale data. (2) Request coalescing—multiple concurrent misses for the same key collapse into one database fetch. (3) [Stale-while-revalidate](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control) headers—serve stale cached data while revalidating in the background. (4) TTL jitter—randomize expiry times (±10-20%) to stagger expirations. (5) Probabilistic early recomputation—refresh the cache before expiry based on a probabilistic model of future requests.

**CDN caching:** Content Delivery Networks cache content at edge locations geographically closer to users. [Cache-Control headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control) govern CDN behavior (e.g., `s-maxage=3600` tells CDNs to cache for 1 hour; `max-age=60` tells browsers to cache for 60 seconds). The `s-maxage` directive applies only to shared caches (CDNs, proxies), overriding `max-age` for those layers. [RFC 9111](https://httpwg.org/specs/rfc9111.html) is the authoritative spec.

**Cache coherence vs. eventual consistency:** Distributed systems often trade strong consistency (all reads always see the latest write) for availability and latency. A cache replica in region A might serve stale data for seconds while region B's replica catches up. Design systems explicitly: critical paths (payments, user credentials) require strong consistency or minimal staleness; non-critical paths (feed, metrics, recommendations) tolerate eventual consistency with longer staleness windows (minutes to hours).

### 2. Applying It — A Worked Mini-Scenario

**Scenario: An e-commerce platform needs to cache product listings and user profiles.**

Your system serves 10,000 RPS. Without caching, the database can only handle 500 RPS for reads, so caching is non-negotiable. You decide to cache product listings (read-heavy, infrequently updated) and user profiles (read-heavy, updated on user actions).

**Product listings (e.g., category pages):** A category's product list rarely changes (maybe once per day). You use cache-aside with a TTL: on read, check cache; if miss, fetch from database and cache for 24 hours. To prevent stampedes when the TTL expires at midnight, you randomize TTL by ±2 hours (jitter). Result: cache hits 95%+ of the time, database sees only ~500 RPS (new products, cold start). At peak load (20,000 RPS), the cache serves 19,000 RPS, and you scale the database horizontally only for the 1,000 legitimate misses.

**User profiles (e.g., account settings, preferences):** Profiles are updated frequently (users change settings) but read more often. You use cache-aside with a shorter TTL (15 minutes). When a user updates their profile, you invalidate their cache entry immediately (delete-on-write), so the next read fetches fresh data. This trades a small number of cache invalidations for strong consistency on critical user data. Misses spike after updates, but the 95% of reads that don't follow writes still hit the cache.

**Handling cache stampede on product listings:** At 11:50 PM, as the 24-hour TTL approaches expiration on the "electronics" category (10,000 requests per minute), you observe database load spike. You implement request coalescing: the first request after expiry fetches from database; concurrent requests wait (100ms timeout) for the cache to populate, then read the cached result. Database load drops to one query instead of thousands. Alternatively, you send `stale-while-revalidate=3600` headers so browsers and CDNs serve slightly stale data while you recompute in the background—the client still gets a fast response, and the database doesn't spike.

**Multi-layer architecture:** Browsers cache category pages for 1 hour (`max-age=3600`). CDNs cache for 24 hours (`s-maxage=86400`). Your application cache (Redis) also holds 24-hour TTL copies. On a product price update, you purge the Redis cache immediately, but CDN copies remain (acceptable, since price changes are rare and the cost of immediate consistency across all edge locations is high). Users who hit a CDN edge see stale prices for up to 24 hours; those who hit the origin see fresh prices. This asymmetry is deliberate—you've decided the risk of stale prices is outweighed by the availability and latency gains.

```mermaid
graph LR
    User["User<br/>(Client)"]
    Browser["Browser Cache<br/>(max-age=3600)"]
    CDN["CDN<br/>(s-maxage=86400)"]
    AppCache["Application Cache<br/>(Redis/Memcached)<br/>TTL: 15m-24h"]
    DB["Database"]
    
    User -->|1. Request| Browser
    Browser -->|Cache Hit<br/>~1ms| User
    Browser -->|Cache Miss| CDN
    CDN -->|CDN Hit<br/>~10ms| Browser
    CDN -->|CDN Miss| AppCache
    AppCache -->|App Cache Hit<br/>~1-2ms| CDN
    AppCache -->|App Cache Miss| DB
    DB -->|Query Result<br/>~5-10ms| AppCache
    AppCache -->|Store & Return| CDN
    CDN -->|Store & Return| Browser
    Browser -->|Store & Return| User
    
    InvalidateWrite["Write Operation"]
    InvalidateWrite -->|Delete on Write| AppCache
    InvalidateWrite -->|Purge CDN| CDN
    
    AppCache -.->|TTL Expiry| DB
    CDN -.->|TTL Expiry| AppCache
    Browser -.->|TTL Expiry| CDN
```

*Figure: Multi-layer caching architecture showing browser, CDN, application, and database cache layers with their respective TTLs (Time-To-Live) and cache invalidation flow. On cache misses, requests traverse from browser down to the database, with results cached at each layer. Write operations trigger cache invalidation (delete-on-write pattern) to maintain consistency.*

### 3. Trade-offs & Decision Table

| Decision | Choose Cache-Aside | Choose Read-Through | Choose Write-Through | Choose Write-Behind |
|---|---|---|---|---|
| **Consistency** | Eventual (after TTL or invalidation) | Eventual | Strong | Weak (high risk of loss) |
| **Latency on hit** | 1-2ms | 1-2ms | ~6ms (combined) | <0.5ms |
| **Latency on miss** | 5-10ms to database | 5-10ms (cache fetches) | ~6ms | <0.5ms (only to cache) |
| **Implementation** | Simple; app owns logic | Requires client library | Extra coordination | Requires durable queue |
| **Best for** | Read-heavy, dynamic data | APIs, microservices | Payments, inventory | Analytics, queues |
| **Failure mode** | Stale data; cache misses | Stale data; slow invalidation | Writes fail if cache fails | Data loss if crash |

**When to choose cache-aside:** Default choice for most systems. Simple, decouples cache from application logic, and lets you adopt caching incrementally.

**When to choose read-through:** Building a highly abstracted caching layer (e.g., as part of an ORM or microservices framework). Hides database schema from cache client, but couples closely to origin.

**When to choose write-through:** Critical consistency requirements (payments, inventory counts, user credentials). Accept the latency cost (~6ms per write vs. <1ms without cache).

**When to choose write-behind:** Extreme latency requirements (sub-millisecond response times) and you can afford data loss or have durability mechanisms (Kafka, write-ahead logs). Rare in practice.

**Eviction policy trade-off:**

| Policy | Best for | Overhead | Adapts to change | Downsides |
|---|---|---|---|---|
| LRU | Dynamic workloads (sessions, dashboards) | Low | Very fast | May evict frequently-used but slightly older data |
| LFU | Stable, skewed patterns (best sellers) | Medium | Slow | Complex tuning; old "hot" data lingers |
| TTL only | Time-sensitive data | Very low | N/A | Rigid; can't adapt to usage patterns |
| Hybrid (LRU + LFU) | Mixed workloads | High | Medium | Requires sophisticated implementation |

### 4. Common Mistakes

**Mistake 1: Caching without understanding your consistency requirement.** You cache a user's subscription status with a 1-hour TTL. User cancels subscription; billing system sees them as still subscribed and charges them. Then, after 1 hour, they're suddenly unsubscribed. You've violated both strong consistency (immediate) and even eventual consistency (should be minutes, not hours). Fix: Audit every cached data type. Ask: "If this is stale by X minutes, does it break the business?" Critical data (subscription status, payment state, inventory) needs TTL ≤5 minutes and aggressive invalidation. Non-critical data (profiles, feeds) can tolerate hours.

**Mistake 2: Forgetting to invalidate on write.** You cache product details with a 24-hour TTL. Admin updates a product description; the cache still serves old description for 24 hours. Worse, the admin checks the live site, sees the old version, and assumes their edit didn't work, so they edit again—now the database has duplicated data. Fix: On every write, invalidate the cache entry (cache-aside delete) or use write-through. Always test: "Write data, clear cache, read; does it get fresh data?"

**Mistake 3: Stampeding on a single hot key.** Your site has a "trending now" widget cached for 5 minutes. At 100,000 RPS, all 100,000 requests in that 5-minute window hit the cache. When it expires, 100,000 requests simultaneously query the database, causing a 1000× spike in database load and cascading failures. Fix: Implement request coalescing (collapse concurrent misses), use stale-while-revalidate (serve stale, recompute async), or add TTL jitter so not everything expires at once.

**Mistake 4: Choosing LFU without understanding your workload.** You hear LFU is better for skewed access and switch from LRU. Now, items that were popular 3 months ago stay in cache forever because the frequency counter decays slowly, and new trending items can't evict them. Your hit ratio drops. Fix: Profile your actual access patterns first. LFU shines for stable workloads (online storefronts, API endpoints). LRU works better for rapidly changing patterns (social media feeds, real-time dashboards). Test both.

**Mistake 5: Sizing the cache incorrectly.** You allocate 4GB for your Redis cache thinking it's "enough." Weeks later, data set grows; evictions spike; hit ratio plummets from 95% to 60%; database load quadruples. You've tuned LRU and TTL perfectly, but the bottleneck is memory. Fix: Monitor cache size and hit ratio in production. Aim for ≥80% hit ratio. When it drops below 80%, increase cache size or drop less-critical data.

**Mistake 6: Assuming a single cache tier will scale.** You run a single Redis instance with 50GB of data, handling 100,000 RPS. Redis is single-threaded (though Redis 6+ supports optional multi-threaded I/O via the `io-threads` setting), so it maxes out around 50,000-100,000 RPS on modern hardware. Beyond that, your cache becomes the bottleneck, not the database. Fix: Use Redis Cluster (automatic sharding across nodes, consistent hash ring) or scale horizontally across multiple cache instances. Understand that cache sharding requires consistent hashing; otherwise, cache misses spike when you add nodes.

### 5. Must-Know Interview Points

- **[RFC 9111](https://httpwg.org/specs/rfc9111.html) is the authoritative HTTP caching standard** (replaced RFC 7234 in June 2022); know `max-age`, `s-maxage`, `no-cache`, `must-revalidate`, `stale-while-revalidate`.
- **Cache-aside is the most common pattern** because it's simple and decouples cache from business logic; the application checks cache, handles misses, and writes results.
- **LRU is the default for most use cases**; LFU is better for stable, skewed access patterns (e.g., e-commerce bestsellers).
- **Cache stampede (thundering herd) kills systems at scale**; mitigate with request coalescing, TTL jitter, or stale-while-revalidate.
- **Write-through guarantees strong consistency but costs 3-6× more latency** (~6ms vs. ~1-2ms); only use for critical paths.
- **Write-behind achieves sub-millisecond latency but risks data loss**; use only with durable queues (Kafka, RabbitMQ).
<!-- PROOFREADER FLAG: "82% market share" and "Meta processes 5 billion Memcached requests/second" are both specific, uncited statistics. I could not find a verifiable source for either figure this session (attempted Redis official blog/docs and the Facebook/Meta engineering blog and the original "Scaling Memcache at Facebook" NSDI 2013 paper; none confirm these exact numbers, and several candidate URLs 404'd). Per house style, every specific factual claim needs a verified source — replace with a cited figure or soften to an unquantified, defensible claim (e.g., "Redis is the most widely deployed in-memory cache" / "Memcached is used at billions-of-requests-per-day scale at companies like Meta"). -->
- **Redis dominates production caching**; supports multiple data structures (strings, hashes, lists, sets, sorted sets), persistence (RDB snapshots, AOF), replication, and clustering.
- **Memcached is simpler than Redis** (key-value strings only, max 1MB value size, no persistence) but scales to extreme throughput at companies running it at massive scale (e.g., Meta).
- **CDN caching differs from application caching**: `max-age` controls browser cache; `s-maxage` controls CDN cache separately; think in layers (browser, CDN, origin).
- **Consistency ≠ correctness**: eventual consistency is acceptable for feeds and recommendations but not for payments or inventory counts.

### 6. Common Interview Questions (with Crisp Answers)

**Q1: Design a cache for a user profile service handling 100,000 RPS.**

A: Use cache-aside with Redis. On read, check cache; if miss, fetch from database (~5ms), store in cache with 15-minute TTL. Expect 90%+ hit ratio. On profile update, invalidate the cache entry immediately (delete-on-write). For 100,000 RPS, a single Redis instance handles ~50,000-100,000 ops/sec; scale to 2-3 instances with consistent hashing. Monitor hit ratio; if it drops below 80%, increase cache size or TTL. For eventual consistency workloads, accept 15-minute staleness; for critical paths (auth), use write-through or shorter TTLs.

**Q2: A product's price is wrong in the cache. How did this happen, and how do you prevent it?**

A: The application cached the price with a long TTL (e.g., 24 hours) and never invalidated on write. When the price changed, the cache wasn't cleared, so all reads served stale data. Prevention: (1) Always invalidate cache on write (cache-aside delete). (2) Use shorter TTLs for mutable data (e.g., product prices: 1-hour TTL, not 24-hour). (3) For critical data, use write-through (pay the 6ms latency cost). (4) Audit cache keys: "Which ones must always be fresh?"

**Q3: Your system is experiencing cache stampede. What do you do?**

A: (1) Immediate: Use request coalescing—multiple concurrent misses for the same key collapse into one database fetch. (2) Short-term: Add TTL jitter (±10-20% randomization) so expirations are staggered. (3) Medium-term: Use stale-while-revalidate headers; serve stale cached data while recomputing in the background. (4) Long-term: Implement probabilistic early recomputation—refresh popular keys before they expire based on predicted access patterns. The goal is to avoid synchronized expirations.

**Q4: Redis or Memcached? Which do you choose and why?**

A: Redis for most applications: it supports rich data structures (hashes, lists, sorted sets for leaderboards/rankings), persistence (RDB, AOF), replication, and clustering. It's the default choice unless you need extreme throughput for simple key-value workloads. Memcached if you're Meta-scale (billions of requests/sec) and only need strings; it's simpler and slightly faster per-operation. In practice, use Redis unless you have a specific reason not to.

**Q5: How do you handle cache warming at startup?**

A: Populate the cache with frequently accessed data before production traffic arrives. Methods: (1) Batch load from database on startup (slow but guaranteed). (2) Use a background job to warm up popular keys (e.g., top 100 products, top 1,000 users) before launch. (3) Accept cold-start misses and gradually warm through normal traffic (simplest, but users see slower response times for a few minutes). Choose based on data set size and SLA requirements.

**Q6: Your cache size is 10GB but your data set is 100GB. What do you do?**

A: The cache is working as intended—not everything can be cached. Prioritize: (1) Hot data (top 10% by access frequency) should be cached; cold data should miss and fetch on demand. (2) Configure eviction policy to prioritize hot data: LRU for dynamic workloads, LFU for stable patterns. (3) Monitor hit ratio; ≥80% is good. (4) If hit ratio drops below 80%, either increase cache size (if budget allows) or reduce TTL to evict cold data faster. Accept that the database will serve ~20% of requests; scale the database horizontally.

### 7. One-Page Cheat Sheet

**Cache Patterns at a Glance:**

```
Cache-Aside (most common)
┌─────────────┐
│ Read request│
└──────┬──────┘
       ├─ Cache HIT? → Return cached value (1-2ms)
       └─ Cache MISS? → Fetch database (5ms) → Store in cache → Return
Consistency: Eventual (after TTL or invalidation)
Risk: Stale data between invalidation and refresh

Write-Through (critical paths)
┌─────────────┐
│Write request│
└──────┬──────┘
       ├─ Update cache
       ├─ Update database (both synchronous)
       └─ Return to client only after both succeed (~6ms)
Consistency: Strong
Risk: High latency; if cache fails, writes fail

Write-Behind (extreme latency needs)
┌─────────────┐
│Write request│
└──────┬──────┘
       ├─ Update cache
       ├─ Queue database write (async)
       └─ Return to client immediately (<0.5ms)
Consistency: Weak (risk of loss on crash)
```

**Eviction Policies:**

| Policy | Trigger | Best For | Overhead | Adaptation |
|---|---|---|---|---|
| LRU | Last access time | Sessions, dynamic workloads | Low | Fast |
| LFU | Access frequency | Skewed patterns, bestsellers | Medium | Slow |
| TTL | Expiration | Time-sensitive data | Very low | None |

**Cache-Control Headers Cheat Sheet:**

```
Browser Cache:
  max-age=3600          # Cache for 1 hour

CDN / Shared Cache:
  s-maxage=86400        # CDN cache for 24 hours (overrides max-age)
  public                # Cacheable in shared caches

Never Cache:
  no-cache              # Can store but must revalidate
  no-store              # Don't cache
  private               # Browser cache only

Revalidation:
  must-revalidate       # Must check origin if stale
  stale-while-revalidate=3600  # Serve stale for 1 hour while recomputing async
```

**Consistency Requirements by Data Type:**

| Data Type | Acceptable Staleness | Pattern | TTL |
|---|---|---|---|
| Payments, inventory | <1 minute | Write-through | N/A |
| User profile | 5-15 minutes | Cache-aside + delete-on-write | 15m |
| Product catalog | 1-24 hours | Cache-aside + jittered TTL | 1-24h |
| Analytics, feeds | Hours | Cache-aside | Hours to days |

**Scaling Cache Horizontally:**

- **Single instance**: Up to ~50,000-100,000 RPS (Redis single-threaded limit)
- **Sharded (consistent hashing)**: N × single-instance capacity
- **Replication**: High availability (primary-replica), not throughput
- **Active-Active**: Multi-region, eventual consistency between regions

### 8. Revision Exercises

**Exercise 1:** A video streaming platform caches the top 100 most-watched videos with a 24-hour TTL. At 2 AM, when all 100 entries expire simultaneously, the database sees a 500× spike in load for 30 seconds, then returns to normal. What went wrong, and how do you fix it?

*Answer:* The platform forgot about cache stampede. All 100 cache expirations synchronized, so all concurrent requests for those videos queried the database at the same time. Fix: Add TTL jitter (e.g., ±4 hours randomization) so expirations stagger across the day. Alternatively, implement request coalescing or use stale-while-revalidate headers to serve stale videos while recomputing in the background.

**Exercise 2:** Your system uses write-through caching for user checkout (payment confirmation). A bug causes the cache to fail (network partition). What happens to new orders, and how do you design for this?

*Answer:* With write-through, *all writes fail* because the cache must update before the database does. New orders hang and eventually time out. Users may retry, creating duplicate orders. Design: (1) Make cache failures non-blocking; degrade to database-only writes if cache is down. (2) Use a circuit breaker to detect cache failures and skip cache writes. (3) For checkout, use write-through only for the final confirmation step; earlier reads (product prices) use cache-aside and tolerate staleness.

**Exercise 3:** You observe that your application cache (Redis) hit ratio is 85%, but the database is still slow. Cache is not the bottleneck. What's likely the issue, and what's your next move?

*Answer:* The 15% cache misses are going to a slow database query (e.g., joins across 3 tables, no index). Or, the 85% hit rate sounds good but represents 150,000 misses per second at 1 million RPS—the cache is large enough, but the origin query is inefficient. Next: (1) Profile database queries (slow-query logs). (2) Add indexes to speed up cache misses. (3) Denormalize data to pre-compute expensive joins. (4) Consider moving hot data that's expensive to query into Redis directly (e.g., pre-compute and cache entire result sets, not individual rows).

**Exercise 4:** Your platform serves user profiles from cache with a 10-minute TTL. During peak hours (millions of users active), you see that cache hit ratio drops from 95% to 60%, and database load triples. What happened, and how do you respond?

*Answer:* As user concurrency grows, cache evictions spike (LRU is kicking out less-recently-used profiles to make room for new requests). Either the cache is undersized, or the working set (profiles accessed within the TTL window) has grown beyond cache capacity. Respond: (1) Increase cache size if budget allows. (2) Reduce TTL to 5 minutes (profiles age out faster, freeing space). (3) Switch to LFU if you have power-law access (a few "VIP" users accessed 100× more often). (4) Accept that not all profiles can be cached; scale the database horizontally.

**Exercise 5:** Your CDN serves product pages with `Cache-Control: max-age=3600, s-maxage=86400`. A product price updates. When do different users see the new price?

*Answer:* (1) Users who hit the origin server directly: immediately (cache-aside miss, fresh from database). (2) Users who hit the CDN edge within 1 hour of last browser visit: after 1 hour (browser cache expires, they refetch from CDN, which has the old price for up to 24 hours). (3) Users who hit the CDN edge and haven't visited in >24 hours: after 24 hours (CDN cache expires, refetch from origin). To speed this up, manually purge the CDN cache on price update via the CDN's API (tag-based purge or URL-specific purge).

**Exercise 6:** You're designing a leaderboard service (top 100 players by score). Users check the leaderboard 10× more often than it updates. What caching strategy do you choose, and why?

*Answer:* Cache-aside with LFU eviction and a moderate TTL (e.g., 5 minutes). Rationale: The leaderboard is read-heavy (10:1 read-write ratio) and has stable access patterns (top 100 scores don't change much). LFU keeps the top-viewed leaderboard entries cached longer than less-popular ones. On write (score update), invalidate the leaderboard cache so the next read fetches fresh data. 5-minute TTL is a fallback; you could use 1-hour TTL if you tolerate ~2-hour eventual consistency. This keeps database load minimal (only on cache miss or invalidation) while serving thousands of concurrent leaderboard reads from cache.

