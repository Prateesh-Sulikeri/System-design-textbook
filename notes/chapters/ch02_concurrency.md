## Important Notes: Chapter 2 — Inside the Machine — Processes, Threads, and Concurrency

### Quick Context

Concurrency is how systems handle multiple tasks executing in overlapping time—not necessarily at the same instant (parallelism), but interspersed such that one task can proceed while another waits for I/O. This is foundational to system design: it determines whether your backend can handle 10 simultaneous connections or 10,000, what happens when clients are slow, whether adding threads helps or hurts tail latency, and how to budget connections and CPU resources across services. Every production system—from NGINX to Node.js to Java application servers—makes critical concurrency decisions that ripple through scalability and cost.

### 1. Core Concepts

**The core problem:** A single-threaded, sequential program can process only one request at a time. When it must wait for I/O (network, disk, database query), the CPU sits idle. At internet scale—where your service receives thousands of simultaneous requests—sequential execution is wasteful. Concurrency solves this by allowing the operating system to multiplex many tasks onto fewer physical CPU cores, keeping the CPU productive even when individual tasks are blocked.

**Process vs. Thread.** A process is an isolated execution context with its own memory space, file descriptors, and OS-managed resources. Creating a process is expensive: each one needs a separate page table, separate heap, and separate stack. A thread is a lightweight unit of execution that shares memory and file descriptors with other threads in the same process—cheaper to create and faster to context-switch, but introduces the challenge that shared memory requires synchronization to prevent race conditions. Modern systems use threads, not processes, as the unit of concurrency in most cases.

**Context switching and its cost.** The OS scheduler decides which thread runs on which CPU core and for how long. When a thread's time quantum expires (or it blocks waiting for I/O), the scheduler pauses it, saves its CPU state (registers, program counter), loads the saved state of another thread, and resumes execution. Each switch incurs measurable overhead: register saves/loads, memory management structure updates, CPU cache invalidation, and Translation Lookaside Buffer (TLB) flushing. Excessive context switching causes "thrashing"—the system spends more time context-switching than doing useful work. On modern hardware, cache invalidation is the dominant cost; losing L3 cache locality can waste tens of microseconds.

**Concurrency vs. parallelism.** Concurrency means managing multiple tasks through time-slicing on shared resources. A single-core system can be concurrent (multiplexing tasks onto one core) but never parallel. Parallelism is actual simultaneous execution on multiple cores. The two are orthogonal: a system can be concurrent without being parallel (one core, many tasks), parallel without being concurrent (multiple cores, single long-running task each), or both (multiple cores, multiple tasks per core). System design must reason about both because they have opposite implications for thread pool sizing.

**Race conditions and mutual exclusion.** Multiple threads accessing shared data concurrently without synchronization create race conditions: the outcome depends on the unpredictable order of memory accesses. Example: two threads decrementing a shared counter. Thread A reads the counter (value 5), context switches, Thread B reads the counter (still 5), decrements it to 4, writes 4. Thread A resumes, decrements its value to 4, writes 4. The counter is now 4, but two threads each decremented once—result is wrong. A mutex (mutual exclusion lock) enforces that only one thread can execute a critical section at a time. Mutexes have ownership semantics: only the thread that locked a mutex can unlock it, preventing deadlock from accidental double-unlock. Semaphores are more flexible: they track a count and allow any thread to increment (signal) or wait for decrement; useful for producer-consumer patterns but lack ownership guarantees and are more error-prone.

**Deadlock and livelock.** Deadlock occurs when two or more threads wait indefinitely in a circular dependency: Thread A holds lock X and waits for lock Y, Thread B holds lock Y and waits for lock X. Neither can proceed; the system is frozen. Deadlock requires all four conditions: mutual exclusion, hold-and-wait (a thread holds a resource while waiting for another), no preemption (resources cannot be forcibly taken), and circular wait. Breaking any one condition prevents deadlock. Livelock is subtly different: threads actively change state (are CPU-busy) but make no progress. Example: two threads detect lock contention, both back off and retry on a synchronized schedule, repeating forever. Deadlocked threads appear frozen (low CPU); livelocked threads appear busy (high CPU).

**Event loop architecture.** Rather than spawning a thread per incoming connection, an event-loop system uses a small, fixed pool of worker threads (often one per CPU core). Each worker runs a non-blocking event loop that registers its I/O operations (e.g., "read from socket X") with the OS kernel using efficient facilities like epoll (Linux) or kqueue (BSD/macOS). When I/O completes, the kernel notifies the event loop with an event. The worker processes the event and immediately registers the next operation—no threads block, no context switches are wasted on sleeping threads. These facilities provide O(1) or O(log N) notification efficiency for thousands of concurrent file descriptors, compared to older select()/poll() which scale linearly with file descriptor count. NGINX uses this model and routinely handles 10,000+ concurrent connections per worker process on a single core, using roughly 2.5 MB memory per 10,000 keep-alive connections—orders of magnitude more efficient than thread-per-request.

**Thread pools and connection pools.** A thread pool is a managed collection of pre-created threads that reuse work items from a queue. Rather than spawning and destroying a thread per task (expensive), a pool amortizes creation overhead by reusing threads. This reduces memory overhead and context-switching frequency. Connection pooling applies the same principle to database connections: instead of opening a new TCP connection for every query (requires TCP handshake + TLS + authentication, 50-200ms overhead), a pool maintains persistent connections and reuses them. The empirically-derived formula for connection pool sizing is (2 × CPU cores) + disk spindles, based on the observation that larger pools don't improve throughput—they increase context-switching contention and lock conflicts in the database itself, degrading performance.

**Async/await and single-threaded concurrency.** Async/await is a language-level abstraction allowing a single thread to manage multiple in-flight I/O operations through coroutines. When an async function encounters an `await` point, it suspends and yields control back to the event loop, which then runs other suspended tasks. From the programmer's perspective, the code reads sequentially, but it's actually interleaved. Critically, async/await does not eliminate synchronization challenges: `await` points are task-switch points where race conditions can occur. Developers must still use locks and atomic operations to protect shared state, despite living in a single-threaded event loop. The benefit is that context-switching overhead is lower (no kernel involvement, just user-space task switching) and scheduling is predictable (no preemption), but correctness requires the same discipline as multi-threaded code.

**Python's Global Interpreter Lock (GIL).** CPython's GIL is a mutex ensuring only one thread executes Python bytecode at any instant, preventing true parallelism on multi-core systems for CPU-bound work. Threads can achieve concurrency for I/O-bound tasks (the GIL is released during blocking I/O), but adding threads to a CPU-bound workload doesn't improve throughput—it degrades tail latency due to context-switching overhead. [PEP 703, accepted by the Python Steering Council in October 2023](https://peps.python.org/pep-0703/), introduces a `--disable-gil` flag for CPython enabling free-threaded builds with true parallelism; the trade-off is ~5-6% single-threaded performance overhead (and ~7-8% under multi-threaded workloads), per the PEP's own benchmarks. Free-threaded Python uses per-object locks and optimizations like biased reference counting and object immortalization to reduce lock contention.

### 2. Applying It — A Worked Mini-Scenario

Imagine designing a web API backend that must handle payment transactions. Clients POST to `/pay`, triggering: fetch the user's account from a database (10 ms), check fraud rules (50 ms), charge the payment processor (200 ms), log the transaction (5 ms). Each request is I/O-bound: CPU does negligible work between waits.

**Thread-per-request approach:** Spawn a new thread for each request. With peak load of 5,000 simultaneous requests, you'd need 5,000 threads. Each thread uses ~1 MB stack, so 5,000 threads = 5 GB of RAM just for stacks. The CPU core count is 16. The OS scheduler must manage 5,000 threads on 16 cores—312 threads per core. Context switching between 312 threads on a single core wastes cycles: cache misses, TLB misses, register save/load overhead. A request that should take 265 ms (just waiting) might take 350 ms due to context-switching delays. And if clients are slow (mobile on 4G), their threads remain allocated, blocking new requests—cascading failure.

**Event-loop approach:** Run 4 worker processes (one per 4 physical cores). Each worker runs an event loop using epoll. When a request arrives, the event loop registers a non-blocking read from the socket. No thread is blocked. The event loop fires an event when the full request is received. The handler initiates a non-blocking database query and a non-blocking HTTP request to the payment processor, registering both with epoll. The event loop continues serving other requests. When database data arrives, another event fires, the handler continues, etc. Across the 4 workers, you're managing 5,000 concurrent connections in ~4 threads with minimal memory overhead and near-zero wasted context switches.

**The catch:** Event loops require the entire application to be non-blocking—no synchronous I/O, no long CPU computations without yielding. If fraud-rules checking takes 50 ms and is CPU-bound (not I/O), it blocks the event loop, starving other requests. [Cloudflare discovered this with their Web Application Firewall (WAF)](https://blog.cloudflare.com/the-problem-with-event-loops/): WAF is CPU-intensive. They offload WAF processing to a thread pool, allowing the event loop to remain responsive. The thread pool workers compute fraud rules in parallel while the event loop multiplexes I/O. This hybrid model reduced the 99th-percentile event-loop blocking time per request by 30-40% compared to pure event-loop processing.

```mermaid
graph TB
    subgraph ThreadPerRequest["Thread-per-Request Model"]
        direction TB
        ClientReqs1["5000 Concurrent Requests"]
        ThreadPool1["5000 Threads Created"]
        MemPer1["~1 MB per thread stack<br/>= 5 GB total RAM"]
        CPUCores1["16 CPU Cores"]
        CSwitches1["312 threads per core<br/>= massive context switching<br/>Loss of CPU cache (50+ μs per switch)"]
        CPUBound1["250 ms request time<br/>+ 85 ms switching overhead<br/>= 335 ms actual latency"]
        Bottleneck1["Threads block on I/O<br/>Slow clients exhaust thread pool<br/>New connections rejected"]
    end
    
    subgraph EventLoopModel["Event-Loop Model (NGINX/Node.js)"]
        direction TB
        ClientReqs2["5000 Concurrent Connections"]
        Workers2["4 Worker Processes<br/>(1 per 4 CPU cores)"]
        EventLoop2["epoll/kqueue event loop<br/>O(1) notification efficiency"]
        MemPer2["2.5 MB per 10K connections<br/>~1.2 MB total for 5000"]
        NoCSwitch2["No blocked threads<br/>No context switches per connection<br/>CPU stays productive"]
        LoopBound2["Events trigger immediately<br/>Handler initiates non-blocking I/O<br/>Loop continues to next request"]
        NoBottleneck2["Slow clients buffered elsewhere<br/>Loop never blocked<br/>Scales to 10,000+ per worker"]
    end
    
    ThreadPerRequest -->|"Memory"| MemPer1
    ThreadPerRequest -->|"CPU Impact"| CSwitches1
    ThreadPerRequest -->|"Actual Performance"| CPUBound1
    ThreadPerRequest -->|"Scalability Limit"| Bottleneck1
    
    EventLoopModel -->|"Memory"| MemPer2
    EventLoopModel -->|"CPU Impact"| NoCSwitch2
    EventLoopModel -->|"Request Handling"| LoopBound2
    EventLoopModel -->|"Scalability"| NoBottleneck2
```

*Figure: Architectural comparison between thread-per-request and event-loop concurrency models, showing memory footprint, context-switching overhead, and scalability characteristics. Thread-per-request requires gigabytes of memory and suffers severe context-switching thrashing under high concurrency; event-loop with epoll/kqueue uses minimal memory and CPU, multiplexing thousands of connections efficiently.*

### 3. Trade-offs & Decision Table

| Scenario | Recommended Approach | Why | Tradeoff |
|---|---|---|---|
| **I/O-bound, high concurrency (web API, reverse proxy)** | Event loop (NGINX, Node.js) | Each connection uses minimal memory and CPU. Epoll/kqueue efficiently multiplex thousands of connections. No context-switching overhead per connection. | Requires non-blocking I/O discipline. Long CPU tasks block the loop. More complex error handling. |
| **Mixed I/O + CPU workload** | Hybrid: Event loop + thread pool for CPU tasks | Event loop stays responsive; thread pool isolates CPU work, allowing parallel execution on multiple cores. | Additional complexity. Thread pool saturation causes queueing (latency spike). Must tune pool size. |
| **CPU-bound parallelism (batch processing, machine learning)** | Thread pool or process pool (multiple cores) | True parallelism for CPU work. Each thread runs independently. | High context-switching overhead relative to work time. Requires synchronization for shared state. GIL in CPython prevents parallelism—use multiprocessing instead. |
| **Low concurrency, simple application** | Thread-per-request (Java/Spring, Ruby/Rails default) | Simplest to reason about. Synchronous code is easier to read and debug. Adequate for <1000 concurrent users. | Poor scalability beyond few thousand connections. High memory footprint. Vulnerable to slow-client cascades. |
| **Database connection management** | Connection pool sized at (2 × cores) + spindles | Empirically balances throughput and resource efficiency. Oversizing increases lock contention; undersizing causes queueing. | Formula is heuristic, not universal. Must monitor tail latency and adjust. Workload-specific tuning needed. |
| **Preventing thread exhaustion in microservices** | Bounded thread pool + async fallback; external pooling layer (PgBouncer, HAProxy) | Limits context-switching damage. External pooler (e.g., PgBouncer for PostgreSQL) decouples application thread count from database connection pressure. | External pooler adds latency hop (usually <1ms). Requires operational overhead. |

### 4. Common Mistakes

1. **Over-provisioning thread counts chasing throughput.** Engineers see that adding threads increases throughput under light load and assume more threads always help. Beyond the point where thread count exceeds CPU core count significantly, extra threads degrade tail latency due to context-switching overhead. A system with 100 threads running 4-core CPU typically has worse 99th percentile latency than 16 threads on the same CPU. Lesson: size thread pools around core count or empirically measure tail latency impact; don't assume "more is better."

2. **Blocking calls inside event loops.** A synchronous database query or CPU-heavy computation called inside a Node.js/NGINX event loop blocks all other connections from making progress. One slow request starves thousands. Developers new to event loops often accidentally call blocking libraries and wonder why performance collapses. Lesson: audit every I/O operation for non-blocking alternatives; use async/await or callbacks; offload CPU work to thread pools.

3. **Undersizing connection pools in microservices.** A pool sized too small (e.g., 5 connections for a database) causes queueing: requests wait for available connections, increasing tail latency. But oversizing (e.g., 500 connections when only 16 cores exist) wastes memory and increases database-side lock contention. Each microservice instance makes this mistake independently, and in a cluster of 20 instances, the database sees 10,000 connections—thrashing. Lesson: start with (2 × cores) + spindles, monitor tail latency and database queue depth, adjust conservatively.

4. **Ignoring slow clients and connection hold times.** A mobile client on 4G uploading a large file slowly holds an HTTP connection open for 30+ seconds. In a thread-per-request model, that thread is stuck, unavailable for 30 seconds. With 10,000 concurrent users and threads holding connections, the server exhausts threads and rejects new connections. Layer 7 load balancers (NGINX, HAProxy, Envoy) buffer slow clients at the edge, decoupling upstream from downstream. But many applications don't use them. Lesson: if using thread-per-request, always front with a buffering reverse proxy; or migrate to event loops.

5. **Deadlocks from over-locking and lock ordering violations.** Complex applications with many shared resources often lock them in different orders in different code paths. Thread A locks X then Y; Thread B locks Y then X. Under unlucky timing, circular wait. Deadlocks manifest rarely (under heavy load, specific race windows), making them nightmare bugs. Lesson: minimize shared mutable state; when you must lock, establish a strict global lock ordering and enforce it; use lock-free data structures where possible (though harder to get right).

6. **Assuming async/await eliminates synchronization bugs.** Many teams migrate to async/await thinking it's "single-threaded, so no race conditions." False. Await points are task-switch points. Two async functions reading and modifying the same global variable without locks produce the same race conditions as threads. The benefit of async is reduced context-switching overhead and predictable scheduling, not elimination of concurrency hazards. Lesson: protect shared mutable state even in async code; use locks, queues, or immutable data structures.

### 5. Must-Know Interview Points

- **Concurrency vs. parallelism:** Concurrency is time-multiplexing tasks on shared resources; parallelism is simultaneous execution. One doesn't imply the other.
- **Context-switching cost:** Each switch invalidates CPU caches and TLB, losing performance for 50+ microseconds. Excessive threads (>>core count) degrade tail latency.
- **Thread-per-request scalability limit:** Breaks down beyond ~1000-5000 concurrent connections due to memory overhead and context-switching thrashing.
- **Event-loop efficiency:** O(1) multiplexing of thousands of connections using epoll/kqueue. NGINX handles 10,000+ connections per worker with 2.5 MB overhead.
- **Connection pool formula:** (2 × CPU cores) + disk spindles. Oversizing increases contention; undersizing causes queueing delays.
- **Mutex vs. semaphore:** Mutexes enforce ownership (lock holder is the only one who can unlock); semaphores track a count and lack ownership, useful for producer-consumer but error-prone.
- **Deadlock requirements:** Mutual exclusion, hold-and-wait, no preemption, circular wait. Breaking any one condition prevents deadlock.
- **Python GIL:** Prevents true parallelism for CPU-bound Python threads. I/O releases the GIL. PEP 703 adds free-threaded mode (~5-6% single-threaded overhead, ~7-8% multi-threaded).
- **Async/await misconception:** Does not eliminate race conditions; await points are task-switch points. Developers must still synchronize shared state.
- **Slow-client cascading failure:** One slow client occupying a thread for 30+ seconds exhausts the thread pool; Layer 7 buffering (reverse proxy) is the mitigation.

### 6. Common Interview Questions (with Crisp Answers)

**Q: Why does your backend API support only 1000 concurrent connections when it has 16 CPU cores?**

A: Likely using thread-per-request: 1000 threads on 16 cores means 62 threads competing per core. Context-switching overhead (cache misses, TLB flushes) dominates. Each context switch wastes ~50 microseconds, and you're switching hundreds of times per second. Migrate to an event-loop architecture (or thread pool sized to core count) to support 10,000+ connections.

**Q: We're seeing tail latency spike from 50 ms to 500 ms under peak load. The database is fine. What's happening?**

A: Context-switching thrashing. You've likely over-provisioned threads. Run `ps` or a profiler to check thread count; if it's 2-3x CPU core count, you're thrashing. Tail latency is the 99th percentile—the unlucky requests that get preempted repeatedly and sit in the kernel run queue. Reduce thread count to 2-4x core count maximum, or migrate to event loops.

**Q: We have 10 microservices, each opening 50 database connections. Why does the database start rejecting connections under load?**

A: 10 services × 50 connections = 500 connections to the database. Each connection uses kernel resources (memory, file descriptor, TCP state). The database or kernel hits a limit. Use an external connection pooler like PgBouncer, which maintains a large client-side pool (500 connections from apps) but opens fewer connections to the database (e.g., 100), reusing them. Or size pools conservatively: (2 × database cores) + spindles ≈ 32-64 connections total, distributed across clients.

**Q: Our Node.js app is slow. Adding more worker threads didn't help—it got worse. Why?**

A: Node.js runs on a single event loop per process. Adding threads doesn't speed up the event loop; it only offloads CPU-heavy tasks to a thread pool (which your app might not be using). If the event loop itself is slow, the problem is a blocking call: synchronous I/O, heavy CPU work, or a tight loop without yielding. Profile with `node --prof` to find it.

**Q: What's the difference between a mutex and a semaphore, and when would you use each?**

A: Mutexes ensure only one thread holds the lock and require the lock holder to unlock it (ownership semantics), preventing accidental unlock-by-other-thread. Semaphores count resources and allow any thread to signal or wait; useful for producer-consumer patterns (e.g., bounded queue with N slots). Use mutexes for critical sections protecting shared objects; use semaphores for counting resources or signaling between threads.

**Q: Python's GIL prevents multi-threaded CPU work. How do you work around it?**

A: Use multiprocessing (separate processes, each with its own GIL) for CPU-bound parallelism, or use an extension library (NumPy, Cython) that releases the GIL during computation. Starting Python 3.13, the free-threaded build (`--disable-gil`) allows true parallelism with ~5-6% single-threaded overhead (~7-8% multi-threaded). For now, multiprocessing is standard.

**Q: A single slow client uploading a large file holds a connection for 30 seconds and blocks other requests. How do you prevent this?**

A: A buffering reverse proxy (NGINX, HAProxy, Envoy) at the edge accepts the slow client, buffers the upload, then makes a fast connection to your backend. Backend threads/workers never wait on slow clients. This decouples downstream I/O latency from upstream, a critical practice for scalability.

**Q: What's the difference between deadlock and livelock? How do you detect each?**

A: Deadlock: threads are frozen, waiting in a circular dependency, consuming no CPU. Livelock: threads actively run but make no progress (e.g., repeatedly backing off in synchronized patterns), consuming high CPU. Detect deadlock with a timeout or dedicated monitoring for stuck threads. Detect livelock by checking if threads are making progress (e.g., transaction commit rate stalled) despite high CPU.

**Q: We're migrating from thread-per-request to async/await. Are race conditions gone?**

A: No. Async/await is single-threaded at the JS/Python level, but `await` points are task-switch points where other async tasks run. If two tasks read/modify shared state without locks, you get race conditions. Use locks, queues, or immutable data structures. The benefit is lower context-switching overhead and simpler debugging, not elimination of concurrency hazards.

**Q: How do you choose between an event loop and a thread pool for a new service?**

A: Event loop if the workload is I/O-bound and you can enforce non-blocking discipline (no synchronous I/O, no long CPU tasks). Thread pool if workload is mixed or CPU-heavy, or if your team is unfamiliar with async patterns. Hybrid is safest: event loop for I/O, thread pool for CPU work. Start with whichever your framework defaults to (Node.js = event loop; Java = threads); profile and migrate if needed.

### 7. One-Page Cheat Sheet

**Concurrency Models at a Glance**

| Model | Best For | Limits | Typical Scale |
|---|---|---|---|
| **Thread-per-Request** | Simple, low concurrency | Memory, context-switching, thrashing | 100-5,000 connections |
| **Event Loop** | High concurrency, I/O-bound | Requires non-blocking discipline | 10,000+ connections/worker |
| **Thread Pool (fixed size)** | Mixed workload, or CPU tasks | Pool saturation, lock contention | 2-4× core count threads |
| **Async/Await** | I/O-bound, modern languages | Requires mindset shift, still needs locks | 10,000+ concurrent ops |
| **Hybrid** | Mixed I/O + CPU | Operational complexity | 10,000+ I/O, parallelized CPU |

**Key Numbers**

- Context-switch cost: ~50 microseconds (cache invalidation, TLB flush)
- NGINX per-connection memory: 2.5 MB per 10,000 keep-alive connections
- Thread stack overhead: ~1-8 MB per thread (OS-dependent)
- Connection pool size: (2 × CPU cores) + disk spindles
- Optimal thread count (general): 2-4× CPU core count (avoid excessive context-switching)
- Mutex lock acquisition (uncontended): ~25 nanoseconds
- Mutex lock acquisition (contended): 1-10 microseconds per waiter
- Python GIL free-threaded overhead: 5-6% single-threaded, 7-8% multi-threaded performance loss

**Deadlock Checklist (prevent by breaking one condition)**

- [ ] Mutual exclusion required? (Yes—can't avoid)
- [ ] Hold-and-wait? → Acquire all locks upfront, or use lock-free structures
- [ ] No preemption? → Use timeout-based lock acquisition
- [ ] Circular wait? → Establish global lock ordering, audit all code paths

**Sync Primitives Quick Reference**

| Primitive | Use Case | Ownership | Downside |
|---|---|---|---|
| **Mutex** | Single critical section | Yes (lock holder) | Simple but vulnerable to over-locking |
| **Semaphore** | Resource counting, producer-consumer | No (any thread can signal) | Error-prone (over/under signal) |
| **RwLock** | Read-heavy shared data | Per-thread reader/writer | Complex, slower than mutex under high contention |
| **Atomic ops** | Single int/pointer updates | N/A | Limited to single-word operations |
| **Channel/Queue** | Thread communication | Implicit (queue enforces order) | Overhead for every message, but cleaner than locks |

**Red Flags**

- Thread count significantly exceeds 4× CPU core count → tail latency degradation
- Database connection pool > 100 connections for < 16 CPU cores → wasted memory and lock contention
- Synchronous I/O inside event loop → loop blocks, starves other requests
- Multiple lock orderings in different code paths → deadlock risk
- Slow client connections holding threads/event-loop tasks → cascading failure risk
- Shared mutable global state in async code without locks → race conditions

### 8. Revision Exercises

**Exercise 1:** A web API handles 5,000 concurrent requests. Hardware has 8 CPU cores. Current model spawns one thread per request. The database supports 50 concurrent connections. Why does the API fail, and what's the minimum fix?

*Answer:* 5,000 threads on 8 cores causes thrashing (625 threads per core), wasting cycles on context switches and degrading tail latency. The database connection pool (50) is undersized relative to request threads (5,000), causing most requests to queue waiting for a connection. Minimum fix: migrate to event-loop (or thread pool capped at 16-32 threads), and use connection pooling/external pooler (PgBouncer) to limit database connections to ~(2 × database cores) + spindles ≈ 20-30. Reverse proxy (NGINX) at the edge buffers slow clients.

**Exercise 2:** You're implementing a rate limiter: a shared counter incremented per request. You have 100 threads. What race condition can occur, and how do you prevent it?

*Answer:* Two threads read the counter (value 1000), both increment to 1001, both write back. Counter is 1001, but 2 requests were counted as 1. This is a classic read-modify-write race. Prevent it by: (a) protecting the counter with a mutex (lock around the whole increment), (b) using an atomic increment operation (atomic_increment(&counter)), or (c) using a queue: each thread posts to a queue, and a single consumer thread drains the queue and updates the counter (no synchronization needed).

**Exercise 3:** Your Node.js server handles 10,000 concurrent WebSocket connections. Suddenly, 99th percentile latency jumps from 20 ms to 500 ms, and CPU spikes. Other metrics (request rate, error rate) are stable. What's the likely cause?

*Answer:* A CPU-intensive operation (e.g., password hashing, regex, compression) is running in the event loop, blocking all other connections. Node.js is single-threaded for JavaScript execution; a 100 ms CPU task blocks 10,000 connections from progressing for 100 ms. The 99th percentile latency is the unlucky requests at the back of the queue. Fix: offload CPU work to a thread pool using a library (piscina, worker_threads), or split the operation into smaller chunks and yield control back to the event loop (setImmediate, process.nextTick).

**Exercise 4:** You're designing a connection pool for a microservice. Your database has 4 CPU cores. What's the recommended pool size, and why would oversizing it hurt?

*Answer:* Recommended size: (2 × 4) + 1 spindle = 9 connections (assume 1 disk). If you use 50 connections: (a) 50 concurrent queries compete on database's 4 cores → more context switching → lock contention on database locks → higher query latency, (b) each extra connection uses kernel memory and a TCP socket file descriptor → resource waste, (c) if the database has a 4-core CPU, more than ~8-12 connections causes scheduler thrashing similar to the app-side problem. Lesson: oversizing pools degrades database-side performance, not just app-side.

**Exercise 5:** A synchronous library function (`db.query()`) is called inside an async event loop. What happens, and how do you fix it?

*Answer:* The function blocks the event loop. All other async tasks waiting for I/O events (socket reads, database responses) are stalled because the event loop is frozen in the blocking call. Every active connection waits, tail latency spikes. Fix: (a) switch to async version of the library (`await db.queryAsync()`), (b) if no async version exists, offload to a thread pool (worker threads in Node.js, or use a wrapper library like `node-fibers` or `sync-request`), or (c) use callbacks and refactor to non-blocking. Best: audit your dependencies and use async libraries.

**Exercise 6:** In Python, you have a CPU-bound task (processing 1 million numbers). You spawn 4 threads to parallelize it. Performance is worse than single-threaded. Why?

*Answer:* Python's GIL (Global Interpreter Lock) prevents multiple threads from executing Python bytecode simultaneously. Only one thread runs at a time; the other three threads context-switch waiting for the GIL, wasting CPU cycles. For CPU-bound tasks, spawning threads in CPython doesn't parallelize—it serializes with overhead. Fix: use `multiprocessing.Pool` (separate processes, each with its own GIL) or NumPy/Cython functions (which release the GIL), or wait for Python 3.13+ with `--disable-gil` free-threaded mode.
