## Prerequisite: Networking Fundamentals

Before reading Chapter 1 ("The Network Is Not Reliable"), you should understand how computers talk to each other across networks. This refresher covers five concepts that Chapter 1 assumes you already know: how data is packaged and addressed, how multiple services coexist on a single machine, how connection reliability works, what client-server architecture means, and what a distributed system is. If these sound unfamiliar, spend 10 minutes here — it will make everything that follows clearer.

### Packets and IP Addresses

When you click a button on a website, your request doesn't travel as one giant blob of data. Instead, it gets broken into small units called **packets** (also called datagrams). Each packet is self-contained: it has a structured header containing control information, and a payload containing the actual data you're sending. The header travels alongside the payload so routers along the way know where to send it.

Every machine on a network has a unique identifier: its **IP address**. In IPv4, the current standard, this is a 32-bit number written in dotted-decimal notation, like `192.168.1.1`. Think of an IP address as a street address: it tells the network where a specific machine lives. Routers use this address to forward your packet through intermediate stops until it reaches the destination machine. IPv4 addresses are 32 bits, which allows for approximately 4.3 billion unique addresses — a limitation that led to IPv6, but that's beyond this refresher's scope.

A packet's header can be 20 to 60 bytes, and the entire packet can be at most 65,535 bytes. For large amounts of data, the sending application breaks it into many packets. The receiving end reassembles them into the original message.

### Ports and Sockets

A single machine often runs multiple services simultaneously: a web server, an email service, a DNS resolver, all at once. How does a packet know which service it's meant for? That's where **ports** come in.

A port is a 16-bit numeric identifier (ranging from 0 to 65,535) that allows multiple processes on a single host to communicate independently. Think of an IP address as a building's street address and a port as an apartment number within that building. The postman (the network) delivers to the building first (IP address), then knows which apartment (port) should receive the letter.

Some ports are reserved for well-known services: port 80 is HTTP (unencrypted web traffic), port 443 is HTTPS (encrypted web traffic), and port 22 is SSH (secure shell access). When you visit a website, your browser knows to contact port 80 or 443 on the web server's IP address.

When you combine an IP address and a port, you get a **socket**. A socket uniquely identifies a communication endpoint — it tells the network exactly which program running on which machine should receive the data. Both the client (your browser) and the server (the web server) use sockets to know where to send and receive data.

### TCP and the Three-Way Handshake

IP gets packets to the right machine, and ports get them to the right service. But IP alone doesn't guarantee reliability: packets can get lost, arrive out of order, or be corrupted in transit. This is where **TCP** (Transmission Control Protocol) comes in. TCP sits on top of IP and adds reliability.

TCP ensures that data arrives as a perfect, ordered stream of bytes. Before any actual data is sent, TCP uses a three-way handshake to establish the connection:

1. The **client** sends a packet with a SYN (synchronize) flag and an initial sequence number.
2. The **server** responds with a SYN-ACK packet, acknowledging the client's sequence number and sending its own initial sequence number.
3. The **client** sends an ACK packet, confirming it received the server's sequence number.

After these three messages, both sides have agreed on starting sequence numbers. This matters because sequence numbers prevent old, duplicate packets from causing confusion — if a stray old packet arrives later, both sides can recognize it as stale and discard it.

Once the connection is established, TCP handles retransmission if packets are lost (detected via acknowledgment timeouts) and reorders any packets that arrive out of sequence. From the application's perspective, TCP provides a reliable, ordered stream of bytes — like a guaranteed delivery service compared to dropping mail in a box and hoping it arrives.

### Client-Server Architecture

The internet runs on a simple model: **client-server**. A client sends a request to a server, the server processes it using its resources, and the server sends back a response. This is a strict request-response cycle, and it applies everywhere — from your browser requesting a web page to your phone requesting the current weather.

APIs (Application Programming Interfaces) are formalized sets of rules for how clients should ask servers for information. When you call a REST API, you're participating in client-server architecture: your application sends a structured HTTP request (specifying what you want via a URL, HTTP verb, and optional body), and the API server responds with structured data (usually JSON).

This model is simple and powerful. It scales easily: one server can handle thousands of clients because each request is independent. If one client sends a bad request or crashes, the server doesn't care — the other clients keep working.

### Distributed Systems

Modern websites rarely run on a single machine. Instead, they're built from multiple independent machines (called **nodes**) that communicate over the network. A **distributed system** is a group of these autonomous nodes working together as a single logical system to provide a service.

In a distributed system, different functions often run on different servers. Search might run on one set of machines, payments on another, order processing on a third. These machines coordinate by sending messages to each other using the very concepts we've covered: IP addresses to route to the right machine, ports to reach the right service, TCP to ensure reliable delivery, and client-server patterns for structured requests and responses.

Crucially, a distributed system continues working if individual nodes fail. If one server crashes, the others can detect it, stop sending requests to it, and pick up its work. This resilience is why distributed systems are so common — they're more reliable than single machines because they have no single point of failure. But this resilience comes at a cost: the system is now vulnerable to network problems (packets can be lost, delayed, or reordered between machines) and coordination challenges (how do you keep all the nodes in sync when one might be slow or unreachable?). This is exactly why Chapter 1 teaches that networks are unreliable and why system designers must plan for failure.

### Ready for Chapter 1

You now have the vocabulary to understand how computers send data to each other, why we need IP addresses and ports, how TCP creates reliable connections, and what client-server and distributed system mean. The rest is applying these foundations to real-world problems: designing systems that work when the network is slow, when nodes crash, when packets are lost, and when things go wrong in ways you didn't expect. Chapter 1 starts there.
