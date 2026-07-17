## Prerequisite: Networking Fundamentals

Before we dive into system design, you need to understand one fundamental truth: **networks are chaotic**. Data gets lost, arrives out of order, gets duplicated, or corrupts silently. If you don't understand how networking protocols impose order on this chaos, you'll design systems that fail unpredictably under load.

This module gives you the intuition you need. We won't memorize port numbers or protocol headers—we'll build a mental model of how computers reliably send data across wires they don't control.

### Why This Matters

Imagine you're building a system to transfer bank transaction records between data centers. A simple network—wires and routers—just moves electrical signals. The problem: those signals might arrive in reverse order, duplicate themselves, or vanish entirely. If your system naively assumes "the data I receive is correct and in order," you'll see transactions reversed, amounts doubled, or accounts credited from the wrong sources.

We can't build trustworthy systems by hoping networks work. We need protocols that enforce reliability, order, and error-checking. That's what TCP/IP gives us.

### Three Ingredients: Addresses, Ports, and Trust

To reliably deliver data, you need three things:

**1. Addressing (IP Addresses)**

Every computer on a network needs a globally unique address so routers know where to send it. [IPv4 uses 32-bit addresses](https://datatracker.ietf.org/doc/html/rfc793), and [IPv6 uses 128-bit addresses](https://datatracker.ietf.org/doc/html/rfc793). Think of this like a mailing address: it tells the network "which building" to deliver to.

**2. Service Identification (Ports)**

Inside that computer, multiple applications might be listening for data. [Ports are numbered endpoints from 0 to 65,535](https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/three-way-handshake-via-tcpip) that identify which application gets your message. [Well-known ports (0–1023) are reserved for standard services](https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/three-way-handshake-via-tcpip)—HTTP is 80, HTTPS is 443, DNS is 53. Think of this like an apartment number: the address gets you to the building, the port gets you to the right apartment.

**3. Reliability (TCP)**

Once you know *where* and *which service*, you need guarantees that data arrives complete, in order, and uncorrupted. [TCP (Transmission Control Protocol) is connection-oriented, meaning it establishes a stateful connection before any data flows.](https://datatracker.ietf.org/doc/html/rfc793) It uses sequence numbers to detect missing packets and acknowledgments to ensure nothing gets lost.

UDP exists too—it's faster because it skips these guarantees. But UDP loses packets silently. You use UDP for video streaming (where losing one frame is fine) and TCP for anything that needs correctness (file transfers, API calls, database queries).

### Establishing Trust: The Three-Way Handshake

Before TCP sends data, both sides must agree on starting sequence numbers. This happens through the [three-way handshake](https://datatracker.ietf.org/doc/html/rfc793):

1. **Client sends SYN:** "I want to talk. I'll start counting my packets from number X."
2. **Server responds with SYN-ACK:** "Got it. I'm acknowledging your number. I'll start counting from Y."
3. **Client sends ACK:** "Got your number. We're synchronized. Let's exchange data."

Why three messages instead of two? Because [if the server just replied with "yes," the client wouldn't know if that reply got through](https://datatracker.ietf.org/doc/html/rfc793). The server needs confirmation that the client received its message. This handshake ensures both endpoints have synchronized sequence numbers, so they can detect if packets are missing or out of order.

Once this exchange completes, real data flows. If a packet gets lost (the receiver expects sequence 50 but gets 52), the receiver knows 51 was dropped and requests retransmission.

### Why Sequence Numbers Matter

Without sequence numbers, a lost packet becomes invisible. Your application silently processes corrupt data. Imagine downloading source code with UDP:

- If packet 30 gets corrupted, your client just skips it and processes packet 31. Your code is incomplete and won't compile. Fast, but broken.
- With TCP, the receiver notices the gap in sequence numbers, waits for packet 30 to be retransmitted, and only delivers the complete data to your application. Slower overhead (the handshake, acknowledgments), but correct.

### Multiple Machines, One Goal: Distributed Systems

A system becomes *distributed* when you move beyond a single machine. [A distributed system is a collection of independent components on different machines that communicate via message passing to achieve common goals.](https://www.confluent.io/learn/distributed-systems/)

Why go distributed? Single machines have limits:
- **Throughput:** One machine can only handle so many requests.
- **Fault tolerance:** If that machine fails, everything stops.
- **Geography:** You can't serve users worldwide from one location.

But distribution introduces challenges. What happens when the network between machines fails? Does the system think a machine crashed, or is it just unreachable? When machine A sends a message to machine B, how does it know if B received it? These questions have no perfect answers—you'll spend your career managing these trade-offs.

### Clients and Servers: The Simplest Architecture

The simplest distributed pattern is [client-server architecture: clients initiate requests to servers, which process and respond.](https://www.liquidweb.com/blog/client-server-architecture/) A client is a program that sends requests (your web browser). A server is a program that listens on a port, receives requests, processes them, and sends responses.

This is everywhere: your browser (client) connects to a web server on 0.0.0.0:80, sends "GET /index.html", and receives an HTML page back. The server might internally connect to a database server, making the browser an indirect client of the database too.

The pattern scales simply: add more servers behind a load balancer, and you can handle more clients. But it also has weak points: if the network between client and server drops, the client gets no response—was the request processed? Did it arrive? TCP will retry, but the semantics get messy. This is the unreliability that Chapter 1 warns you about.

### What You've Learned

You now understand:
- **Addresses and ports** identify *where* data goes and *which service* receives it.
- **TCP's three-way handshake** synchronizes both sides before data flows.
- **Sequence numbers** let receivers detect missing or out-of-order packets.
- **Distributed systems** sacrifice simplicity for scale and resilience.
- **Client-server** is the foundational pattern, but network splits create ambiguity.

These concepts are the bedrock of everything in system design. When we discuss topics like consistency, availability, and partition tolerance—or when we design retry logic, timeouts, and circuit breakers—we're building on this foundation. Networks are chaos. Protocols impose order. Distributed systems multiply the chaos. Design with that tension in mind.
