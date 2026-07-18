---
title: The Discipline of Estimation
topic: estimation
generated_by: researcher
model: claude-haiku
stage: research
status: complete
created: 2026-07-18
---

# Summary

Back-of-the-envelope estimation is a fundamental discipline for capacity planning in system design, enabling engineers to quickly approximate system requirements using simple arithmetic, basic assumptions, and order-of-magnitude reasoning. Rooted in Fermi estimation (named after physicist Enrico Fermi), the technique breaks complex problems into smaller, estimable components and validates results against known performance benchmarks. It directly drives architectural decisions: estimates for queries per second determine server count and load balancer needs; storage estimates drive sharding strategies; bandwidth calculations inform CDN placement and caching policies.

# Key Concepts

- **Fermi estimation / order-of-magnitude estimation** — approximating quantities to the nearest power of 10 using justified assumptions rather than exact calculations
- **Back-of-the-envelope calculation** — rough, rapid computations done with minimal data, typically capturing within 2-3 orders of magnitude accuracy
- **QPS (Queries Per Second)** — the primary throughput metric; calculated as (Daily Active Users × actions per user per day) / 86,400
- **Peak vs. average load** — peak traffic typically 2-3× average; critical for infrastructure sizing (undersizing leads to outages; oversizing wastes resources)
- **Storage requirements estimation** — decomposing data into text (cheap, ~300 bytes per record) and media (dominant cost, MB–GB per item)
- **Bandwidth calculation** — QPS × average response size; must account for both ingress and egress traffic
- **Read/write ratio analysis** — understanding system access patterns (read-heavy social feeds ~100:1 vs. messaging apps ~3:1)
- **Powers of two memorization** — 2^10=1KB, 2^20=1MB, 2^30=1GB, 2^40=1TB, 2^50=1PB; fundamental to memory and storage estimation
- **Latency hierarchy** — relative performance magnitudes across CPU cache, memory, disk, and network (orders of magnitude matter, exact numbers less so)
- **Sanity checking** — comparing final estimates against known real-world systems to catch order-of-magnitude errors
- **Problem decomposition** — breaking unfamiliar large estimates into familiar, smaller components

# Important Facts

- **Latency benchmarks (2012 baseline, Jeff Dean / Peter Norvig)**: L1 cache reference ~0.5 nanoseconds; branch mispredict ~5 ns; L2 cache ~7 ns; main memory reference ~100 ns; compress 1KB with Zippy ~10 microseconds; send 1KB over 1Gbps network ~10 microseconds; SSD random read ~150 microseconds; read 1MB sequentially from memory ~250 microseconds; round-trip within same datacenter ~500 microseconds; read 1MB from SSD ~1 millisecond. These numbers remain useful for relative comparisons despite hardware evolution.

- **Powers of two**: Engineers should instantly recall 2^4=16, 2^8=256 (all possible 8-bit values), 2^10=~1,000 (kilobyte), 2^20=~1,000,000 (megabyte), 2^30=~1,000,000,000 (gigabyte), 2^40 (terabyte), 2^50 (petabyte).

- **QPS formula**: Daily Active Users × actions per user per day ÷ 86,400 seconds/day = average QPS. Peak QPS estimated as average × 2-3, or using Pareto principle: 80% of daily traffic occurs within 20% of the day.

- **Storage formula**: (records created per day) × (bytes per record) × (retention days). Text data is comparatively negligible; media dominates (images, videos require MB–GB per item, typically stored in object storage + CDN rather than primary database).

- **Bandwidth formula**: QPS × average response size (bytes). Link capacity benchmark: datacenter uplink typically 10 Gbps = ~1.25 GB/second.

- **Read/write ratio patterns**: Social feeds ~100:1 reads-to-writes; e-commerce catalog ~50:1; messaging apps ~3:1 (more balanced). Distribution heavily impacts database performance; certain databases show 30%+ performance variance depending on read-write ratio.

- **Example (Twitter-like system)**: 50 million DAU × (10 actions/user/day) ÷ 86,400 = ~5,787 average read QPS. Peak ~17,000-18,000 reads/sec. With 10:1 read-to-write ratio: ~579 average write QPS, peak ~1,700-1,800 writes/sec.

- **Google Cloud Spanner capacity**: ~22,500 reads QPS per 1,000 processing units (1 node) on SSD regional; ~3,500 total writes QPS (write-optimized mode). Storage allocation: 1,024 GB per 100 PUs (sub-node instances) or 10 TB per node (1,000+ PUs).

- **Google Cloud Bigtable capacity**: ~17,000 reads/sec or ~14,000 writes/sec per node on SSD (1KB rows). In-memory tier (Preview) supports ~120,000 reads/sec.

- **CPU utilization targets**: Google recommends ≤65% CPU for regional Spanner, ≤45% for multi-region (to maintain latency during failures). Bigtable: <90% for throughput optimization, <60% for latency.

- **Seconds in a day**: 86,400; seconds in a year: ~31.5 million (~31.536M). These conversions appear repeatedly in estimation.

- **Storage size benchmarks**: 1 KB text ≈ 1,000 bytes; 1 MB ≈ 1 million bytes; 1 GB ≈ 1 billion bytes; 1 TB ≈ 1 trillion bytes.

# Interesting Implementation Details

- **Hotspots and load distribution**: Uneven data distribution across shards is a major bottleneck in sharded systems. Proper key design and monitoring for hotspots is critical during estimation validation.

- **Real workload testing**: Both Google Spanner and Bigtable documentation emphasize that published throughput numbers are estimates only—actual performance depends heavily on workload characteristics, schema design, access patterns, row size, and data volume. Google recommends running representative production workloads against test instances during capacity planning.

- **Peak load multipliers**: The "3×" rule (peak QPS = 3× average) is conservative. Some systems see 5–10× peaks during viral moments or Black Friday-like events. The Pareto Principle (80% of daily traffic in 20% of the day) is more sophisticated but still approximate.

- **Caching and compression trade-offs**: Estimation must account for caching effectiveness. A 100:1 read-to-write ratio suggests aggressive caching can dramatically reduce database load; a 3:1 ratio suggests caching yields less benefit. Similarly, bandwidth estimates should consider compression (typical compression ratios for text are 5–10×).

- **Read/write performance asymmetry**: Database throughput for reads and writes often differs by orders of magnitude (writes are typically more expensive due to durability requirements). Capacity planning must estimate each separately, then validate against the database's actual behavior under the target read-write ratio.

- **Sharding and cache sizing**: Once total QPS and storage are estimated, dividing by per-node capacity determines minimum shard count. Cache sizing follows similarly: total working set size divided by per-cache-node capacity.

- **Geographic scaling**: Latency for cross-continent requests (~150ms USA–Netherlands) dwarfs local datacenter latency (~0.5ms). Estimation must account for geographic distribution: local caches/replicas near users, regional databases, and eventual consistency trade-offs.

- **Storage cost dominance**: Storage costs typically dominate over CPU/network in long-running systems. Estimation should separate metadata (cheap to replicate everywhere) from media (stored in object stores with CDN). A 100GB dataset sounds manageable until you realize media comprises 95GB and replication/redundancy makes it 300GB.

# Prerequisite Concepts Assumed

This chapter assumes readers understand basic computer science units (bytes, kilobytes, megabytes, gigabytes, terabytes), networking fundamentals (latency, bandwidth, packets), fundamental database concepts (reads, writes, indexes, replication), and the motivations for system scalability. Familiarity with load balancing concepts, caching, and distributed systems basics will strengthen understanding, though the chapter should recap these briefly.

# Modern Relevance / Current Usage (2024+)

Back-of-the-envelope estimation remains a cornerstone skill in production system design as of 2024–2026. Every major technology company (Google, Amazon, Netflix, Meta, Uber, etc.) performs these estimates during architectural planning, capacity planning, and infrastructure cost justification. The skill is universally tested in system design interviews and is taught in design courses and reference materials (ByteByteGo, DesignGurus, HelloInterview, and others). While exact hardware latency numbers evolve—NVMe SSDs are orders of magnitude faster than 2012 HDDs, 100Gbps networks exist, and data centers deploy specialized hardware—the methodology and relative magnitudes have remained essentially unchanged for over a decade. Practitioners in 2026 still use the Jeff Dean / Peter Norvig latency table as a starting reference, not because the exact nanoseconds are current, but because the hierarchy (cache < memory < disk < network) and rough scale guide architectural decisions correctly.

# Further Investigation

- Exact current latency numbers for modern NVMe SSDs, DRAM, and 100Gbps+ interconnects (hardware evolves faster than published benchmarks; consider checking vendor datasheets or running your own microbenchmarks).
- Comprehensive treatment of geographic distribution, cross-region replication, and their impact on storage/bandwidth estimates.
- Techniques for estimating cache hit rates and working set size without production data.
- Handling of non-uniform distributions (Zipfian vs. uniform access patterns) in storage and bandwidth estimation.
- Formal probabilistic bounds on estimation error and when order-of-magnitude approximations fail.
- Cost estimation (linking QPS, storage, and bandwidth to cloud provider pricing models).

# Sources

- https://www.designgurus.io/blog/back-of-the-envelope-system-design-interview
- https://gist.github.com/jboner/2841832
- https://colin-scott.github.io/personal_website/research/interactive_latency.html
- https://docs.cloud.google.com/spanner/docs/performance
- https://docs.cloud.google.com/bigtable/docs/performance
- https://en.wikipedia.org/wiki/Fermi_problem
- https://phys.libretexts.org/Bookshelves/Classical_Mechanics/Classical_Mechanics_(Dourmashkin)/02:_Units_Dimensional_Analysis_Problem_Solving_and_Estimation/2.04:_Order_of_Magnitude_Estimates_-_Fermi_Problems
- https://blog.bytebytego.com/p/capacity-planning
- https://www.hellointerview.com/blog/mastering-estimation
- https://syssimulator.com/learn/back-of-envelope-estimation
- https://medium.com/@amoljadhav_48655/the-power-of-2-in-computer-science-fundamentals-79c69d1d950a
- https://benchant.com/blog/workload-read-write-ratio
- https://www.designgurus.io/blog/estimation-in-system-design-interviews
- https://medium.com/fitbit-tech-blog/evaluating-google-cloud-spanner-and-bigtable-engineering-fitness-a4c2135b1c70
- https://www.systemdesignhandbook.com/guides/back-of-the-envelope-calculation/
- https://www.geeksforgeeks.org/system-design/back-of-the-envelope-estimation-in-system-design/
- https://systemdesign.one/back-of-the-envelope/
- https://highscalability.com/more-numbers-every-awesome-programmer-must-know/
- https://designgurus.substack.com/p/the-5-step-capacity-estimation-worksheet
- https://www.freecodecamp.org/news/must-know-numbers-for-every-computer-engineer/
