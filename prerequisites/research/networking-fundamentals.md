---
title: Networking Fundamentals
topic: networking-fundamentals
generated_by: researcher
model: claude-haiku
stage: research
status: complete
created: 2026-07-17
---

# Summary

Networking Fundamentals covers the protocols and architectures that enable computers to communicate over networks. This module provides essential background for understanding why network communication is unreliable and forms the foundation for system design concepts like distributed systems, APIs, and client-server communication patterns. The content includes TCP/IP basics (packets, ports, connection setup), the concept of distributed systems, and client-server architecture fundamentals.

# Key Concepts

- **Packets and Datagrams**: The discrete units of data transmitted across networks, with headers containing metadata (source/destination addresses, ports, sequence numbers)
- **TCP/IP Protocol Stack**: A layered model of protocols from physical layer (Ethernet) through application layer (HTTP, DNS, FTP)
- **Ports**: Numbered endpoints (0-65535) that identify specific services/applications running on a host; well-known ports (0-1023) are reserved for standard services
- **TCP (Transmission Control Protocol)**: Connection-oriented, reliable protocol that ensures ordered, error-free delivery of data through sequence numbers and acknowledgments
- **UDP (User Datagram Protocol)**: Connectionless, unreliable protocol for applications prioritizing speed over delivery guarantees
- **Three-Way Handshake**: The SYN, SYN-ACK, ACK exchange that establishes a TCP connection
- **IP Addressing**: Unique numerical identifiers (IPv4: 32-bit, IPv6: 128-bit) assigned to hosts for routing across networks
- **Distributed System**: Multiple independent components on different machines that communicate via message passing to achieve common goals
- **Client-Server Architecture**: A network design where clients initiate requests to servers, which process and respond; fundamental pattern in networked systems

# Important Facts

- **RFC 793** (September 1981) defines TCP and remains the foundational specification for the protocol. It specifies the three-way handshake as the standard procedure for connection establishment.
- **TCP Three-Way Handshake**: Client sends SYN with initial sequence number (ISN), server responds with SYN-ACK acknowledging the client's sequence number and providing its own ISN, client sends ACK to acknowledge the server's ISN. This three-message exchange ensures both sides have synchronized sequence numbers before data transmission.
- **Port Number Ranges**: Well-known ports (0-1023) are reserved for standard services; registered ports (1024-49151) are assigned by IANA; dynamic/private ports (49152-65535) are automatically assigned by systems.
- **TCP Segments contain**: Source port, destination port, sequence number, acknowledgment number, checksum, flags (SYN, ACK, FIN, RST, PSH), and data payload.
- **UDP preserves message boundaries** defined by the application, sending complete datagrams without fragmentation on the transport layer (though IP layer may fragment).
- **Distributed System Characteristics**: Resource sharing, openness, concurrency, scalability, fault tolerance, and transparency. Key challenge: partial failure—when some components fail while others continue operating.
- **Maximum Segment Size (MSS)**: Optional parameter negotiated during TCP handshake to indicate the maximum TCP segment size the sender can receive (e.g., 1460 bytes is typical).
- **TCP Connection Termination** requires four packets: client sends FIN, server acknowledges with ACK, server sends FIN, client acknowledges with ACK. This graceful close occurs because TCP connections are full-duplex (independent in each direction).

# Interesting Implementation Details

- **RFC 1180** (January 1990) provides a comprehensive TCP/IP tutorial explaining how multiplexing/de-multiplexing works at each layer: ports identify applications within TCP/UDP, protocol type fields identify whether data is TCP/UDP/ICMP, and Ethernet frame type identifies IP among other data-link protocols.
- **Data Encapsulation**: Each protocol layer adds its header (application message → TCP segment header → IP header creating an IP datagram → Ethernet frame header). The receiving host reverses this, stripping headers at each layer for processing.
- **ARP (Address Resolution Protocol)**: Maps Ethernet 48-bit hardware addresses to 32-bit IP addresses at the data link layer, enabling actual delivery of packets to physical network interfaces.
- **ICMP (Internet Control Message Protocol)**: Provides error reporting and diagnostics (used by `ping` and `traceroute`) without guaranteeing delivery itself.
- **TCP Sequence Number Purpose**: RFC 793 specifies that sequence numbers prevent old duplicate connection initiations from causing confusion. Initial Sequence Numbers (ISN) are not tied to a global clock, making the three-way handshake necessary for proper synchronization.
- **Client-Server Two-Tier vs. Three-Tier**: Direct client-server communication has scalability limits under high concurrency; three-tier architecture introduces a middleware/application server layer that queues requests and manages load, improving performance and scalability.
- **Distributed Systems in Practice**: Every Google search, Netflix stream, and bank transfer operates across multiple machines communicating via TCP/IP, each with independent processing and local memory, coordinated through message passing.

# Further Investigation

- **Connection State Transitions**: TCP state machine (LISTEN, SYN_SENT, SYN_RECEIVED, ESTABLISHED, FIN_WAIT_1, FIN_WAIT_2, CLOSE_WAIT, CLOSING, TIME_WAIT, CLOSED) and implications for network debugging deserve deeper exploration.
- **Congestion Control Algorithms**: TCP's response to network congestion (Reno, Cubic, BBR) and window-size management are crucial for real-world performance but not covered in this foundational module.
- **IPv6 Adoption**: IPv4 vs. IPv6 address space implications, dual-stack networking, and transition mechanisms are worth understanding for modern systems.
- **Network Reliability Mechanisms Beyond TCP**: QUIC, SCTP, and application-layer reliability strategies (retries, idempotency) address TCP's limitations in certain scenarios.
- **Failure Detection and Recovery**: Heartbeats, timeouts, and async message queues in distributed systems provide resilience beyond what raw TCP offers.

# Sources

- https://datatracker.ietf.org/doc/html/rfc793
- https://datatracker.ietf.org/doc/html/rfc1180
- https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/three-way-handshake-via-tcpip
- https://docs.oracle.com/cd/E19683-01/806-4075/6jd69oa75/index.html
- https://blog.bytebytego.com/p/the-must-know-fundamentals-of-distributed
- https://www.confluent.io/learn/distributed-systems/
- https://www.liquidweb.com/blog/client-server-architecture/
- https://www.tutorialspoint.com/article/what-is-client-server-architecture-in-computer-network
