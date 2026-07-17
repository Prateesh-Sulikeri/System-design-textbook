---
title: Inside the Machine — Processes, Threads, and Concurrency
topic: concurrency
generated_by: researcher
model: claude-haiku
stage: research
status: complete
created: 2026-07-17
---

# Summary

Concurrency is the ability for multiple tasks to execute in overlapping time periods, managed by the operating system through mechanisms like processes, threads, and scheduling. Understanding concurrency is fundamental to system design because it determines how backend systems handle multiple simultaneous client connections, manage resource utilization under load, and balance throughput against latency—directly affecting application scalability, connection pooling decisions, thread exhaustion risks, and tail latency characteristics.

# Key Concepts

- **Process vs. Thread**: A process is an isolated execution context with its own memory space and resources; a thread is a lightweight unit of execution that shares memory with other threads in the same process, reducing creation overhead but introducing synchronization challenges.

- **Context Switching**: The OS mechanism of pausing one task's execution, saving its state (CPU registers, program counter), and resuming another; introduces measurable overhead due to register saves/loads, cache flushing, TLB invalidation, and pipeline disruptions.

- **OS Scheduler**: The kernel component that decides which thread/process runs on which CPU core and for how long; implementations like Linux's Completely Fair Scheduler (CFS) balance fairness with minimizing context-switching overhead.

- **Concurrency vs. Parallelism**: Concurrency is managing multiple tasks through time-slicing on shared resources (even single-core systems can be concurrent); parallelism is actual simultaneous execution on multiple cores. A system can be concurrent without being parallel, but true parallelism requires concurrency.

- **Race Condition**: Occurs when multiple threads access shared data simultaneously without synchronization, leading to unpredictable results depending on execution timing—requires synchronization primitives to prevent.

- **Critical Section**: A code segment where shared resources are accessed; must ensure only one thread executes it at a time to prevent race conditions and maintain data consistency.

- **Mutex (Mutual Exclusion)**: A synchronization primitive that ensures only one thread can hold the lock and execute a critical section at a time; the locking thread is also the only one that can unlock it (ownership semantics).

- **Semaphore**: A more flexible synchronization primitive based on a counter and two operations (wait/post); supports both binary (0-1) and counting (N resources) variants; lacks ownership semantics, allowing any thread to signal.

- **Deadlock**: A global state where two or more threads wait indefinitely in a circular dependency, each holding resources the other needs, causing complete stasis; requires breaking one of four necessary conditions (mutual exclusion, hold-and-wait, no preemption, circular wait).

- **Livelock**: Threads remain active and repeatedly change state (e.g., backing off and retrying) but make no meaningful progress; threads appear busy but accomplish nothing, distinguishing it from deadlock's frozen state.

- **Thread-per-Request Model**: Traditional server architecture where each client request spawns a new thread; scales poorly beyond thousands of connections due to thread creation overhead, context-switching costs, and per-thread memory consumption.

- **Event Loop Architecture**: Alternative model (Node.js, NGINX, nginx) using a small fixed number of processes/threads, each running a non-blocking event loop that handles thousands of concurrent connections by multiplexing I/O through kernel facilities like epoll/kqueue; eliminates per-connection thread overhead.

- **Thread Pool/Worker Pool**: A managed collection of pre-created threads that reuse work items from a queue rather than creating/destroying threads per task; balances resource consumption against throughput, reduces creation overhead, and enables load management through pool-size tuning.

- **Async/Await**: Language-level abstraction for non-blocking I/O allowing a single thread to manage multiple in-flight operations through coroutines; suspends at `await` points, yielding control to the event loop, but retains all synchronization challenges of multi-threaded code (races, locks, deadlocks).

- **GIL (Global Interpreter Lock)**: A mutex in CPython that ensures only one thread executes Python bytecode at a time, preventing true parallelism on multi-core systems for CPU-bound work but allowing concurrency for I/O-bound tasks (released during blocking I/O).

- **Connection Pooling**: Pre-establishing and reusing database connections to amortize expensive handshake costs (TCP 3-way, TLS, authentication); critical for system stability under load to prevent connection/thread exhaustion and maintaining bounded resource usage.

- **Thread Exhaustion**: Occurs when a system runs out of available threads to service new requests, often because slow clients (high tail latency) hold connections open for extended periods; directly causes connection limit exhaustion and cascading failures.

- **Tail Latency and Context Switching**: Excessive threads degrade tail latency (99th percentile response time) through context-switching overhead; optimal performance achieved with thread counts close to CPU core count, minimizing run-queue delays.

# Important Facts

- **Context switching overhead varies by hardware and workload**: Each context switch saves CPU registers, updates memory management structures, and can invalidate CPU caches and TLB entries; excessive switching can cause "thrashing" where the system spends more time context-switching than doing useful work.

- **Linux Completely Fair Scheduler (CFS) uses time-based fairness**: CFS assigns CPU time slices to threads proportionally to their priority weight, attempting to minimize context-switching frequency while maintaining responsiveness; it tracks virtual runtime to ensure fair CPU allocation.

- **NGINX's event loop model** demonstrates massive scalability: A single NGINX worker (process) on a single CPU core can handle 10,000+ concurrent connections with ~2.5 MB memory per 10,000 keep-alive connections, compared to thread-per-request models that struggle beyond thousands of threads on the same hardware.

- **Python's GIL limits CPU-bound multi-threading**: In CPython, the Global Interpreter Lock prevents multiple threads from executing Python bytecode simultaneously; threads can only achieve parallelism for I/O-bound work (when GIL is released for blocking operations) or via separate processes (each with its own GIL).

- **PEP 703 makes the Python GIL optional**: Accepted by the Python Steering Council in October 2023, PEP 703 introduces a `--disable-gil` flag for CPython allowing free-threaded builds with true multi-core parallelism; the trade-off is ~5-8% single-threaded performance overhead in free-threaded builds.

- **Connection pool sizing formula**: Recommended size = (2 × CPU cores) + disk spindles; larger pools do not improve performance—they increase context-switching overhead, lock contention, and shared buffer conflicts in the database; undersizing causes queuing, oversizing wastes resources.

- **Connection exhaustion cascades through slow clients**: A mobile client on high-latency network taking 30 seconds to upload data occupies a backend connection/thread that could process dozens of sub-second requests; Layer 7 load balancers (NGINX, Envoy) mitigate this by buffering slow clients at the edge.

- **Thread count directly impacts tail latency**: Using 100 threads in non-blocking systems produces substantially higher 99th percentile latencies compared to 4-10 threads; excessive threads increase OS run-queue length and scheduler contention, directly worsening tail latency despite stable median latencies.

- **Async/await retains multi-threaded synchronization challenges**: Although async code appears sequential, `await` points can introduce task-switches; developers still encounter race conditions, requiring locks and proper synchronization practices despite single-threaded event loop execution.

- **Node.js event loop delegates blocking operations to thread pool**: Node.js (via libuv) uses a single main thread for JavaScript execution and an internal thread pool (default 4-128 threads) for blocking I/O (file operations, DNS, database queries); if the thread pool saturates, subsequent blocking operations queue, blocking the event loop.

- **Mutex vs. Semaphore tradeoff**: Mutexes enforce ownership (only the locking thread can unlock) and provide simpler semantics; semaphores lack ownership and enable producer-consumer patterns but are more error-prone (threads can over-signal or under-signal); binary semaphores can emulate mutexes but lose ownership guarantees.

- **Deadlock requires all four conditions**: Mutual exclusion (resource cannot be shared), hold-and-wait (thread holds resources while waiting), no preemption (resources cannot be taken), and circular wait (circular dependency of held resources); breaking any one condition prevents deadlock.

- **Livelock is distinguishable from deadlock by activity**: Deadlocked threads are frozen (CPU idle); livelocked threads actively change state (CPU busy) without making progress; livelocks often arise from over-reactive conflict-avoidance mechanisms (e.g., threads repeatedly backing off in synchronized patterns).

# Interesting Implementation Details

- **NGINX's master-worker architecture for zero-downtime reload**: NGINX spawns a master process that can fork new worker processes without interrupting existing connections; old workers drain gracefully while the master transitions to the new configuration, enabling deployment without dropped connections.

- **Epoll and kqueue as the foundation of event loops**: NGINX and Node.js rely on OS-level I/O multiplexing (Linux epoll, BSD/macOS kqueue) which efficiently monitors thousands of file descriptors with O(1) or O(log N) notification of ready connections; this is orders of magnitude more efficient than polling or select()/poll() which scale linearly.

- **Cloudflare's hybrid approach offloading to thread pools**: Cloudflare discovered that offloading Web Application Firewall (WAF) processing to thread pools reduced event loop blocking by 30-40% and significantly improved 99th percentile latency; this demonstrates that pure event-loop architectures have limits for CPU-intensive workloads.

- **CPU affinity in NGINX to eliminate inter-core contention**: NGINX workers are pinned to specific CPU cores, avoiding context-switches between cores and cache coherency overhead; this is a deliberate design to ensure cache locality and predictable performance.

- **HikariCP and PgBouncer as connection pooling solutions**: HikariCP (Java/JDBC) manages pools at the application level; PgBouncer (PostgreSQL) runs as an external service pooling thousands of client connections into smaller backend pools—particularly useful in Kubernetes where application instances are ephemeral.

- **Semaphore implementation for producer-consumer patterns**: Binary semaphores initialized to 1 can emulate mutexes; counting semaphores initialized to N track N available resources; producers signal after adding items, consumers wait before taking items—elegant pattern for bounded queues and resource management.

- **Context-switch monitoring with Linux perf and strace**: Tools like `perf stat` show context-switch rate, `perf sched` visualizes scheduling decisions, and `strace -c` breaks down system call overhead; high context-switch rates often indicate thread count is excessive relative to core count.

- **Free-threaded Python (CPython 3.13+) uses biased reference counting**: Rather than a single GIL, free-threaded builds use per-object locks and optimizations like biased reference counting (fast-path for single-threaded access), object immortalization (avoiding updates to long-lived objects), and deferred reference counting (batching updates to frequently-accessed objects).

# Prerequisite Concepts Assumed

This chapter assumes the reader understands fundamental computer architecture concepts: CPU cores and how a single core executes one instruction at a time, memory hierarchy (caches, main memory, virtual memory), and basic operating system concepts like processes, file descriptors, and system calls. Additionally, the chapter assumes familiarity with basic networking concepts—TCP handshakes, socket I/O, and the notion that network operations can block for unpredictable durations (high tail latency). Understanding these concepts is necessary to appreciate why context-switching overhead matters, why thread creation is expensive, and why concurrency patterns like connection pooling and event loops are effective solutions to real system design constraints.

# Modern Relevance / Current Usage (2024+)

Concurrency remains foundational across all production systems. NGINX (handles millions of daily requests across AWS, Netflix, Cloudflare) continues using the event-loop architecture; Node.js dominates real-time applications and APIs requiring non-blocking I/O; Python's GIL remains a core constraint in data science workloads, but Python 3.13's experimental free-threaded build and PEP 703's acceptance signal a long-awaited shift toward true multi-core parallelism for CPU-bound Python code. Connection pooling (HikariCP, PgBouncer, Redis connection management) is standard practice in every production database deployment. Thread pools are ubiquitous in Java (Executors framework), C# (.NET ThreadPool), and Go (goroutine scheduler), and async/await is now the dominant concurrency model in Python (asyncio), JavaScript (Promises/async-await), C# (async/await), and Rust (async runtimes). System designers in 2024-2026 must reason about thread pool saturation (causing request queuing and tail latency), connection pool exhaustion (common in microservices with database scaling), and whether event-loop or thread-based architectures suit their workload characteristics.

# Further Investigation

- **Specific context-switching latency measurements for modern CPUs**: While the research confirms context-switching incurs overhead, precise nanosecond-scale measurements and how they vary across CPU architectures (x86, ARM) and OS implementations would strengthen quantitative reasoning for sizing decisions.

- **Mathematical models for optimal thread pool sizing across workload mixes**: The formula (2 × cores + spindles) is empirical; a rigorous analysis of how CPU-bound vs. I/O-bound task ratios, task duration distributions, and latency percentile targets should inform pool sizing would be valuable for practitioners.

- **Linux CFS scheduler implementation details and how it interacts with thread pools**: While CFS fairness strategy is well-documented, deeper analysis of how CFS behaves when managing a thread pool's internal queue scheduling and how it accounts for I/O-bound vs. CPU-bound threads would inform latency analysis.

- **Comparative latency costs of different synchronization primitives**: RwLocks, atomic operations, and lockfree data structures are mentioned in many contexts but quantitative tail latency measurements under contention across these alternatives would help practitioners choose synchronization strategies.

- **Formal deadlock detection algorithms in production systems**: While necessary conditions for deadlock are well-known, practical detection mechanisms used by production monitoring systems (what signals indicate incipient deadlock before system failure) remain underexplored.

- **Interaction between garbage collection pauses and context-switching tail latency**: Languages with stop-the-world GC (Java, Go) face compounded tail latency from GC pauses plus context-switching; analysis of how these compound in real systems would be useful for capacity planning.

# Sources

- https://docs.python.org/3/c-api/threads.html
- https://blog.cloudflare.com/the-problem-with-event-loops/
- https://www.netdata.cloud/blog/understanding-context-switching-and-its-impact-on-system-performance/
- https://learn.microsoft.com/en-us/windows/win32/procthread/thread-pools
- https://www.digitalocean.com/community/tutorials/node-js-architecture-single-threaded-event-loop
- https://www.freecodecamp.org/news/concurrency-vs-parallelism-whats-the-difference-and-why-should-you-care/
- https://www.tutorialspoint.com/article/race-condition-critical-section-and-semaphore
- https://cs341.cs.illinois.edu/coursebook/Synchronization
- https://www.designgurus.io/blog/deadlock-vs-livelock
- https://blog.bytemonk.io/p/the-architecture-behind-nginx
- https://peps.python.org/pep-0703/
- https://medium.com/@malith.jayasinghe/performance-characteristics-of-non-blocking-systems-how-does-the-number-of-threads-impact-the-9926752595d1
- https://howtodoinjava.com/java/multi-threading/concurrency-vs-parallelism/
- https://en.wikipedia.org/wiki/Global_interpreter_lock
- https://medium.com/@gsaidheeraj/how-nginx-handles-millions-of-requests-with-just-1-process-0aa4a504663c
- https://systemdr.systemdrd.com/p/connection-exhaustion-in-high-traffic
- https://www.techinterview.org/post/3233474194/system-design-database-connection-pooling-pgbouncer-hikaricp-pool-sizing-connection-limits-idle-timeout-performance/
- https://medium.com/@remisharoon/deadlock-and-livelock-a-tale-of-two-concurrency-woes-72a7060ef0a7
- https://en.wikipedia.org/wiki/Thread_pool
- https://medium.com/codetodeploy/blocking-vs-non-blocking-vs-asynchronous-i-o-e1c3750a1b81
- https://www.geeksforgeeks.org/operating-systems/context-switch-in-operating-system/
- https://medium.com/@mubashir_ejaz/nginx-the-silent-powerhouse-behind-the-web-50e13b9a56e9
- https://en.wikipedia.org/wiki/Semaphore_(programming)
