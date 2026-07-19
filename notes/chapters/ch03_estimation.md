## Important Notes: Chapter 3 — The Discipline of Estimation

<!-- Generated via quick-pass mode: no reasoner/educator pass. Recommend a full-mode regeneration pass before this is considered final-quality. -->

### Quick Context

Back-of-the-envelope estimation is the discipline of approximating system requirements using simple arithmetic, justified assumptions, and order-of-magnitude reasoning. Every architectural decision—server count, database shard strategy, cache sizing, CDN placement—traces back to estimates: if you calculate wrong throughput, your infrastructure undersizes into an outage or oversizes into waste. This chapter teaches you to estimate like an engineer: break complex problems into smaller, estimable pieces; use known benchmarks as anchors; and validate results against real systems to catch wildly-wrong answers before they hit production.

### 1. Core Concepts

**Fermi Estimation Fundamentals**

Fermi estimation, named after physicist Enrico Fermi, is the art of approximating complex quantities to within an order of magnitude (factor of 10) using only basic assumptions and arithmetic. The power lies in breaking unfamiliar large problems into familiar smaller ones. Instead of asking "how many piano tuners work in Chicago?" (Fermi's classic example), you ask: "How many households? What fraction own pianos? How often do they tune? How many households can one tuner service per year?" Multiply those smaller, defensible numbers and you get a reasonable approximation without ever measuring anything.

In system design, Fermi estimation works identically. You don't measure your future system's actual throughput—it doesn't exist yet. Instead, you chain together smaller estimates (users → actions per user → requests per second) and validate the chain against known systems (Twitter handles ~50 million DAU, Stripe handles ~8,000 API requests per second globally). If your estimate for a similar system falls within 2–3 orders of magnitude of reality, you're in the right ballpark for architectural decisions.

**Key Vocabulary and Metrics**

- **QPS (Queries Per Second)**: The primary throughput metric. Calculated as: (Daily Active Users × actions per user per day) ÷ 86,400 seconds/day = average QPS. Peak QPS is typically 2–3× average, though extreme events (viral moment, Black Friday) can spike 5–10×. A social platform with 10 million DAU and 10 actions per user per day generates roughly 1,157 average QPS; peaking at 3,000–3,500 QPS.

- **Peak vs. Average Load**: This distinction is non-negotiable. Undersizing for average means your system fails during the predictable daily peak. Oversizing just for averages wastes money. The Pareto principle (80% of daily traffic occurs in 20% of the day) helps predict where peaks concentrate. Google recommends provisioning for peak load while monitoring average utilization.

- **Powers of Two**: Memorize 2^10 ≈ 1,000 (1 KB), 2^20 ≈ 1 million (1 MB), 2^30 ≈ 1 billion (1 GB), 2^40 (1 TB), 2^50 (1 PB). These anchor all storage and memory estimates. Knowing 2^20 means you instantly understand that a 1 million-row table with 1 KB rows occupies ~1 GB—sizing decisions become arithmetic instead of guesswork.

- **Latency Hierarchy**: Relative performance across the stack. The canonical reference (originally [Jeff Dean / Peter Norvig, 2012](https://gist.github.com/jboner/2841832)) remains useful: L1 cache reference ~0.5 ns; L2 cache ~7 ns; main memory ~100 ns; SSD random read ~150 µs; network round-trip within same datacenter ~0.5 ms; cross-continent network latency ~150 ms. The exact nanoseconds shift with hardware, but the hierarchy—CPU cache is 1,000× faster than memory, which is 1,000× faster than disk—holds. This hierarchy directly drives caching decisions: if memory access is fast but SSD is slow, aggressive in-memory caching becomes worthwhile. If network latency dwarfs everything (cross-region), local replicas become mandatory.

- **Read/Write Ratio**: The distribution of reads vs. writes heavily impacts database choice and throughput. A social feed (99% reads, 1% writes) can use aggressive caching and handle read-heavy databases. A messaging app (balanced 3:1 reads to writes) needs write-optimized databases. This ratio determines whether [read replicas](https://cloud.google.com/spanner/docs/performance) can solve your scale or whether you need distributed writes.

- **Storage Decomposition**: Always separate metadata from media. Text data (user profiles, messages: ~300 bytes per record) is cheap and replicatable everywhere. Media (images, videos) dominates cost (MB–GB per item) and lives in object storage + CDN, not your primary database. A 100 GB dataset sounds manageable until you realize media comprises 95 GB and you're replicating it across three regions—suddenly it's 285 GB, and cost balloons.

**Sanity Checking: Why Estimation Matters**

Estimation isn't about precision—it's about catching order-of-magnitude errors before they cost millions. A common mistake: estimating that a service needs 100 servers when it actually needs 10 (or vice versa). One extra order of magnitude in storage and you've picked the wrong database altogether. Sanity checking guards against these catastrophes. Does your estimated server count for 1 million QPS seem reasonable? Compare to [ByteByteGo's capacity planning guide](https://blog.bytebytego.com/p/capacity-planning): a modern server might handle 5,000–10,000 QPS, so 1 million QPS requires 100–200 servers. <!-- PROOFREADER FLAG: this URL resolves, but its actual worked example computes ~160 QPS per instance (32 workers x 5 QPS/worker at a 200ms response time) for a specific workload, not a general "5,000-10,000 QPS per modern server" figure. The 5,000-10,000 range is a plausible independent rule of thumb but is not what this source demonstrates -- verify against a source that actually states it, or reword to drop the citation from this specific number, before treating it as sourced. --> If your estimate says 10 servers, you've missed something. If it says 1,000 servers, you've misunderstood the workload. The goal is to close that gap before design review.

### 2. Applying It — A Worked Mini-Scenario

**Designing a URL Shortener: From Users to Infrastructure**

Let's estimate infrastructure for a URL shortener (like bit.ly). Start with requirements:
- Users: 100 million DAU
- Each user shortens ~5 URLs per day (most are one-time uses; power users are ~1% of traffic)
- Each shortened URL is clicked ~10 times on average before expiration
- URLs are stored for ~5 years

**Estimate Average QPS:**
- Write QPS (new shortened URLs): 100M DAU × 5 URLs/user/day ÷ 86,400 = ~5,787 writes/sec average
- Read QPS (redirects): 5,787 × 10 clicks per URL = ~57,870 reads/sec average
- Peak (3×): ~173,600 read QPS, ~17,400 write QPS

**Estimate Storage:**
- New URLs per day: 100M × 5 = 500M
- Each record (short ID, long URL, metadata): ~500 bytes
- Per day: 500M × 500 bytes = 250 GB
- Over 5 years: 250 GB × 1,825 days = ~456 TB

```mermaid
graph TD
    Client["Client Requests"]
    LB["Load Balancer"]
    Cache["Cache Layer<br/>(Redis/Memcached)"]
    Primary["Write Primary<br/>(Primary DB)"]
    Replica1["Read Replica 1"]
    Replica2["Read Replica 2"]
    Replica3["Read Replica 3"]
    Storage["Storage Tier<br/>(SSD/HDD)"]
    
    Client -->|Route| LB
    LB -->|Read 90%| Cache
    LB -->|Write 10%| Primary
    Cache -->|Cache Miss| Replica1
    Replica1 -->|Replication| Primary
    Replica2 -->|Replication| Primary
    Replica3 -->|Replication| Primary
    Primary -->|Persist| Storage
    Replica1 -->|Local Copy| Storage
    Replica2 -->|Local Copy| Storage
    Replica3 -->|Local Copy| Storage
```

*Figure: System architecture for a read-heavy service. Client requests route through a load balancer; reads hit a cache layer first, then read replicas on miss; writes go directly to the primary database. All replicas replicate changes from the primary asynchronously and persist to storage tiers.*

**Estimate Bandwidth:**
- Peak read QPS × average response size: 173,600 × 300 bytes (redirect response) = ~52 MB/sec. Converting to bits: 52 MB/sec × 8 bits/byte ≈ 0.42 Gbps for the redirect responses themselves—small, because redirects are tiny. The real bandwidth driver is egress (what clients download after following the redirect), which varies wildly with content size; for capacity planning, a conservative estimate is 10 Gbps to cover downstream page loads.

**Decide on Sharding and Replication:**
- Modern databases: ~22,500 read QPS per 1,000 processing units on [Google Spanner regional](https://docs.cloud.google.com/spanner/docs/performance); ~3,500 total writes QPS
- For 57,870 read QPS and 5,787 write QPS: Rough calculation shows you need 2–3 Spanner instances per region. With 3 regions (US, EU, APAC), you're at 6–9 instances total.
- Caching tier: If 90% of reads hit cache, you reduce database load to 5,787 read QPS (only cache misses) + 5,787 write QPS. Redis/Memcached: ~100,000 read QPS per instance, so one cache cluster suffices for peak.

**Cost Reality Check:**
- 3 regions × 3 Spanner instances (3,000 processing units each): ~$3.60/hour per region = ~$34,560/month for compute alone <!-- PROOFREADER FLAG: this line's arithmetic doesn't reconcile -- $3.60/hour x 3 regions x ~730 hours/month is ~$7,884/month, not $34,560/month, and no alternative reading of "per region" closes the gap. The overall $320,000/month total sums correctly against the $34,560 figure as-written, so fixing this requires knowing which number (the $3.60/hour, the "per region" scope, or the $34,560 total) was intended, and no citation is attached to independently verify actual Spanner pricing. Flagging rather than guessing. -->
- 456 TB storage × 3 regions = 1.4 PB × $0.20/GB-month = ~$280,000/month storage
- Caching cluster (1 instance, 256 GB): ~$5,000/month
- **Total: ~$320,000/month** before network, support, and redundancy. Shocked? That's why estimation matters—you catch cost overruns before committing architecture.

### 3. Trade-offs & Decision Table

| Scenario | Best Choice | Why |
|---|---|---|
| **High read:write ratio (100:1, social feeds)** | Aggressive read caching + read replicas | Reads are cheap to serve from cache; writes go to primary. Massive cache hit rate justified. |
| **Balanced read:write (3:1, messaging)** | Distributed write-optimized DB (Spanner/CockroachDB) | Write replication is expensive; cache gives marginal benefit. Need strong consistency anyway. |
| **Extremely high throughput, reads (e.g., metrics) (1000:1)** | Time-series DB (InfluxDB, Prometheus) + local cache | Time-series databases optimize for this exact pattern; general-purpose DBs would collapse. |
| **Storage dominates costs (100+ GB)** | Separate object storage (S3) + metadata DB | Media lives in object stores with CDN; primary DB holds only metadata. Massive cost savings. |
| **Cross-region consistency required** | Spanner (multi-region mode) | Write latency ~50ms cross-region, reads ~100ms. Slower but globally consistent. Accept or switch to eventual consistency. |
| **Geographic latency is killing us** | Local replicas per region + eventual consistency | Accept divergence for speed. Use event sourcing / CDC to sync. Much faster for users. |
| **Estimation uncertainty is high** | Over-provision by 2–3× for peak, then auto-scale down** | Better to waste 30% capacity on average than face outages. Cloud autoscaling absorbs variance. |

### 4. Common Mistakes

1. **Confusing average with peak load.** Estimating for average throughput (5,787 QPS) and then wondering why the system melts at peak (17,400 QPS). Peak is typically 2–3×; you must provision for it or accept failures. Always ask: "How do we handle traffic spikes?"

2. **Forgetting media storage.** Estimating a 100 GB dataset without realizing 95 GB is images and video that you're replicating 3× across regions. Suddenly it's 285 GB and your `"we'll just use a single database"` plan is obsolete. Separate media from metadata early.

3. **Using old latency numbers dogmatically.** The 2012 latency table ([Jeff Dean / Peter Norvig](https://gist.github.com/jboner/2841832)) is useful for hierarchy but exact numbers shift. A 2026 NVMe SSD is orders of magnitude faster than 2012 HDDs. Use the ratios, not the absolute nanoseconds, and validate against your actual hardware.

4. **Forgetting read/write asymmetry in the database.** You estimate 10,000 read QPS and 1,000 write QPS separately, then pick a database that handles 5,000 total throughput evenly. Result: database collapses under writes while reads wait. Always check if your target database publishes read vs. write throughput separately and test your specific ratio.

5. **Ignoring hotspots.** Estimating 100,000 total QPS across 10 shards (10,000 QPS per shard) sounds fine. But if one shard (e.g., users from one country, or celebrity accounts) gets 90,000 QPS, that shard dies while others idle at 1,000 QPS each. Uneven data distribution violates the core assumption of sharding. Real systems need hotspot monitoring and dynamic rebalancing.

6. **Underestimating cache miss rates.** You assume 90% cache hit rate without testing and size the database for 10% miss traffic. Production reveals actual hit rate is 70% due to workload diversity, and database throughput is exhausted within weeks. Validate cache hit rates against realistic access patterns before committing infrastructure.

### 5. Must-Know Interview Points

- **QPS formula**: (DAU × actions per user per day) ÷ 86,400 seconds. Peak typically 2–3× average.
- **Powers of two**: 2^10=1K, 2^20=1M, 2^30=1G, 2^40=1T. You should be able to estimate storage instantly.
- **Latency hierarchy**: CPU cache (ns) → memory (100 ns) → disk (ms) → network (ms–100ms). The hierarchy is more important than exact numbers.
- **Storage decomposition**: Separate metadata (cheap, replicatable everywhere) from media (expensive, lives in object stores + CDN).
- **Read/write ratio matters**: 100:1 suggests aggressive caching; 3:1 suggests write-optimized database. Different ratios drive different architecture.
- **Seconds conversions**: 86,400 seconds/day; ~31.5 million seconds/year. These appear constantly in estimation.
- **Sanity check against real systems**: Twitter ~50M DAU, ~5,000 read QPS peak. Stripe ~8,000 API QPS. Use these anchors to validate your estimates. <!-- PROOFREADER FLAG: these two figures (Twitter DAU/QPS, Stripe API QPS) have no citation anywhere in this file, and the Twitter read-QPS figure in particular looks low against publicly reported historical numbers (Twitter engineering has previously described timeline-serving loads far above 5,000 QPS). Could not independently verify a specific source this session -- flagging rather than inventing a citation or silently changing the number. -->
- **Bandwidth is QPS × response size**: 10,000 QPS × 1 KB response = 10 MB/second = 80 Mbps egress. If that looks too high, check your response size.

### 6. Common Interview Questions (with Crisp Answers)

**Q1: How do you estimate QPS for a new feature?**
A: Break it into components: (number of users) × (actions per user per day) ÷ (86,400 seconds/day) = average QPS. Peak is typically 2–3× average. Validate by comparing similar existing features or systems (e.g., "Instagram Stories are similar to our feature; if Instagram does 1M Stories/minute, we should expect something similar based on our user base").

**Q2: A system needs 1 million QPS. How many servers?**
A: Modern servers handle 5,000–10,000 QPS depending on response complexity. So 1 million QPS requires 100–200 servers. But this assumes no failures; add 33% overhead for redundancy, leaving one shard per replica tier (2–3 total) unaffected by zone failure, so 150–250 servers total. This is order-of-magnitude; benchmark your actual application.

**Q3: Why separate storage from media?**
A: Media (images, videos) dominates cost in bytes but is expensive to store and replicate. Storing a 100 GB dataset sounds manageable until you realize 95 GB is images, and you replicate 3 times across regions—suddenly 285 GB. Object storage (S3) + CDN is cheaper and simpler than forcing it into your primary database.

**Q4: How do you handle peak traffic that's 10× average?**
A: First, validate that the spike is real (viral moment) vs. a modeling error. If real, auto-scaling on cloud absorbs most spikes. For worst-case planning, pre-provision for 3× peak with buffer, then add aggressive caching (removes DB load proportional to hit rate) and circuit breakers (graceful degradation under extreme load). Accept that 10× anomalies require capacity you'll waste 99% of the time—measure the cost against potential outage.

**Q5: My estimate says 10 TB of storage. Should I use PostgreSQL or MongoDB?**
A: At 10 TB, both are viable but need tuning. First: is this metadata or media? If 9 TB is media, move it to S3 and suddenly PostgreSQL is fine for 1 TB metadata. If it's all structured data, PostgreSQL with proper indexing scales to 10 TB easily. If it's semi-structured (JSON documents), MongoDB is a natural fit but needs sharding for write throughput. The estimate alone doesn't decide—access patterns do.

**Q6: How do you estimate bandwidth?**
A: Peak QPS × average response size (in bytes) = bytes/second. Divide by 10^9 for Gbps. Example: 100,000 QPS × 500 bytes = 50 MB/second = 400 Mbps. Cross-check: datacenter uplinks typically 10–100 Gbps, so 400 Mbps is ~5% of a single uplink—reasonable. If your estimate is 50 Gbps, something is very wrong with response size assumptions.

**Q7: Read-to-write ratio is 95:5. Why does this matter?**
A: Because it drives database choice and capacity planning. A 95:5 ratio means reads dominate; aggressive caching (which only helps reads) is valuable. Write throughput is the bottleneck, not read performance. Databases optimized for read-heavy workloads (with read replicas) shine here. A 1:1 ratio flips the priority to write optimization and consistency.

**Q8: How do you estimate latency for a feature?**
A: Chain latencies: network round-trip (0.5 ms datacenter, 100+ ms cross-region) + database query (10–100 ms depending on index), + cache lookup if hit (1 ms), + application processing (10 ms). Sum: local worst-case ~150 ms, cross-region ~200 ms. If SLA requires < 100 ms, you need caching or local replicas. Compare to user-facing latency (browser rendering adds 100+ ms)—network alone often isn't the constraint.

**Q9: Storage grows 50% annually. How do you handle it?**
A: Estimate total storage need over the retention period. If retaining 5 years with 50% annual growth, compound growth: initial size × (1.5)^5 ≈ 7.6× initial. If you start at 100 TB, you'll need 760 TB in 5 years. Plan sharding strategy upfront (how many shards today vs. in 5 years?) or use auto-sharding (e.g., Spanner). Don't hit the limit unexpectedly.

**Q10: How confident should you be in your estimates?**
A: Order-of-magnitude (±10×) is normal for new products. If your estimates say 1,000 QPS and reality is 10,000, you caught a major assumption gap (maybe viral growth, or actions per user were 10× higher than guessed). If reality is 100 QPS, you way over-provisioned. Either way, Fermi estimation should land within a few multiples. If estimates are consistently 100× off, rethink your assumptions, not your math.

### 7. One-Page Cheat Sheet

**Must-Memorize Numbers**

| Quantity | Value |
|---|---|
| Seconds per day | 86,400 |
| Seconds per year | ~31.5M (31,536,000) |
| 2^10 | ~1,000 (1 KB) |
| 2^20 | ~1,000,000 (1 MB) |
| 2^30 | ~1,000,000,000 (1 GB) |
| 2^40 | 1 TB |
| 2^50 | 1 PB |
| L1 cache latency | 0.5 ns |
| Main memory latency | 100 ns |
| SSD random read | 150 µs |
| Datacenter round-trip | 0.5 ms (500 µs) |
| Cross-continent latency | 100–200 ms |
| Throughput per server | 5,000–10,000 QPS |
| Peak QPS multiplier | 2–3× average (5–10× for viral) |
| Cache hit rate target | 90%+ for aggressive caching |

**Estimation Checklist**

- [ ] **Define requirements**: DAU, actions per user per day, retention, geographic scope
- [ ] **Calculate average QPS**: (DAU × actions/day) ÷ 86,400
- [ ] **Estimate peak QPS**: average × 2–3 (or 5–10 for viral products)
- [ ] **Decompose storage**: metadata size vs. media size separately
- [ ] **Estimate bandwidth**: peak QPS × response size
- [ ] **Identify read/write ratio**: informs database and caching strategy
- [ ] **Estimate server count**: peak QPS ÷ throughput per server; add 33% for redundancy
- [ ] **Sanity check**: Compare to similar known systems (Twitter, Stripe, etc.)
- [ ] **Account for growth**: 50% annual growth over retention period compounds quickly

**Quick Formulas**

```
Average QPS = (DAU × actions/user/day) / 86,400

Peak QPS = Average QPS × 2–3

Storage (bytes) = (records/day) × (bytes/record) × (retention days)

Bandwidth (Gbps) = (Peak QPS × response size in bytes) / 10^9

Servers needed = Peak QPS / (throughput per server) × 1.33 (redundancy)

Cache size (GB) = (working set size in GB) / (cache hit rate)
```

### 8. Revision Exercises

**Exercise 1: A social media platform has 500M DAU. Each user posts 1 tweet/day on average. Each tweet generates 10 reads (followers, search, etc.). Estimate average read and write QPS. How many servers needed if each server handles 5,000 QPS?**

*Answer:* Write QPS = 500M × 1 post/day ÷ 86,400 = ~5,787 writes/sec. Read QPS = 5,787 × 10 reads/post = ~57,870 reads/sec average. Peak: 57,870 × 3 = ~173,610 read QPS. Servers: 173,610 ÷ 5,000 = ~35 servers. (Real Twitter has more complex patterns, but this is order-of-magnitude correct.)

**Exercise 2: Your storage estimate is 1 PB. Half is media (images, videos). You replicate everything 3 times across 3 geographic regions. What's your actual storage footprint?**

*Answer:* Metadata: 500 TB × 3 replicas × 3 regions = 4.5 PB. Media: 500 TB × 3 replicas × 3 regions = 4.5 PB. Total: 9 PB. But wait—if you can store media in one region CDN-cached, you might reduce this to 1.5 PB (metadata everywhere) + 3 PB (media in 3 regions without CDN redundancy). Lesson: storage decomposition and replication strategy matter enormously.

**Exercise 3: Peak traffic to your API is 100,000 QPS. You have 4 database nodes, each handling 30,000 reads QPS and 5,000 writes QPS. Your traffic is 95% reads, 5% writes. Can you handle peak?**

*Answer:* Peak reads: 100,000 × 0.95 = 95,000 QPS. Peak writes: 100,000 × 0.05 = 5,000 QPS. Total read capacity: 4 nodes × 30,000 QPS = 120,000 QPS. ✓ Reads fit. Total write capacity: 4 nodes × 5,000 QPS = 20,000 QPS. But you only need 5,000 writes, so writes fit with headroom. Yes, you can handle peak. (But replication may amplify write load; check if those 5,000 writes/sec are primary only or replicated.)

**Exercise 4: Your cache has a 90% hit rate. Without cache, your database needs to handle 100,000 read QPS. With cache, how much read load hits the database?**

*Answer:* 90% hit rate means 10% miss rate. Database load = 100,000 QPS × 0.10 = 10,000 read QPS on the database. Cache absorbs 90,000 QPS. (This is why read-heavy systems with high cache hit rates scale so well—most load stays in-memory.)

**Exercise 5: You estimate a system will store 100 GB after 1 year. Traffic grows 50% annually. After 5 years, how much storage do you need?**

*Answer:* Storage after N years = initial × (1 + growth rate)^N = 100 GB × (1.5)^5 ≈ 100 × 7.59 ≈ 759 GB (~750 GB). Plan sharding or auto-scaling databases upfront, or you'll hit the limit unexpectedly.

**Exercise 6: You need to serve a request in < 100 ms end-to-end. Network round-trip is 50 ms. Database query is 40 ms. How much time is left for application processing and rendering?**

*Answer:* 100 ms total - 50 ms network - 40 ms database = 10 ms. Application + rendering must complete in 10 ms. If it takes 30 ms, you're over budget and need to optimize (cache to avoid DB hits, reduce response size to lower network time, or accept higher latency). This is how estimation constraints drive architecture.
