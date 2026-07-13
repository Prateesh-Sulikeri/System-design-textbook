---
title: Networking Fundamentals
topic: networking-fundamentals
generated_by: researcher
model: claude-haiku
stage: research
status: complete
created: 2026-07-13
---

# Summary

Networking Fundamentals covers the foundational concepts required to understand how computers communicate over networks: the basic structure of packets and IP addresses, the role of ports in multiplexing, how TCP establishes and maintains connections, the concept of distributed systems as multiple autonomous machines working together, and the client-server model that underlies all modern APIs. These concepts form the prerequisite knowledge for Chapter 1's discussion of why network reliability cannot be assumed.

# Key Concepts

- **Packets and Datagrams**: Units of data transmitted across networks; each includes a header (containing control information) and a payload (the actual data).
- **IP Addresses**: 32-bit numeric identifiers (in IPv4) that uniquely identify a machine on a network; written in dotted-decimal notation (e.g., 192.168.1.1).
- **Ports**: 16-bit numeric identifiers that allow multiple processes on a single host to communicate independently over TCP or UDP; combined with an IP address, they form a "socket."
- **TCP Connection Establishment**: The three-way handshake (SYN, SYN-ACK, ACK) that synchronizes sequence numbers and establishes a reliable, ordered byte-stream connection between two endpoints.
- **Distributed System**: A group of independent computers (nodes) that communicate over a network to work together as a single logical system.
- **Client-Server Architecture**: A communication model where clients send requests to a server, which processes them and returns responses; the foundation of HTTP APIs.
- **Protocol Layers**: Networks operate in layers; IP handles routing (Layer 3, Network), TCP handles reliability and ports (Layer 4, Transport).

# Important Facts

- TCP (Transmission Control Protocol) is defined in RFC 793 (original, 1981) and RFC 9293 (modern standard, 2022). It provides "a reliable, in-order, byte-stream service to applications."
- IPv4 (Internet Protocol Version 4) is defined in RFC 791 (1981). It uses 32-bit addresses, allowing approximately 4.3 billion unique addresses.
- The TCP three-way handshake involves: (1) Client sends SYN with initial sequence number (ISN), (2) Server responds with SYN-ACK acknowledging the client's ISN and sending its own, (3) Client sends ACK confirming receipt of server's ISN.
- Ports are 16-bit values (0–65,535); well-known ports include 80 (HTTP), 443 (HTTPS), and 22 (SSH).
- IP packets (datagrams) have a header of 20–60 bytes and a maximum total size of 65,535 bytes.
- A distributed system is "a group of independent computers, called nodes, that work together as a single system" by exchanging messages over a network; nodes operate autonomously and the system continues functioning if individual nodes fail.
- Client-server communication follows a request-response cycle: client sends a request (typically via HTTP/HTTPS), server processes it, and sends back a response.

# Interesting Implementation Details

- TCP's sequence numbers prevent old duplicate segments from causing confusion—the three-way handshake ensures both sides agree on starting sequence numbers before data transfer.
- IPv4 uses a Time-to-Live (TTL) field (initially 255 by convention) that decrements at each router hop, preventing packets from circulating infinitely if there is a routing loop.
- Ports allow a single host to run multiple services (web server, email, DNS) simultaneously, each listening on its own port, multiplexing distinct flows between hosts.
- TCP checksums detect errors in transmission; the protocol uses retransmission to recover from packet loss detected via acknowledgment timeouts.
- In distributed systems like Amazon's platform, different functions (search, payments, order processing) run on separate servers that coordinate via message passing and network protocols.

# Further Investigation

- How does TCP handle packet loss and reordering in detail (beyond the basic three-way handshake)?
- What are the differences between TCP and UDP, and when is UDP preferred?
- How do DNS servers translate hostnames (e.g., "example.com") to IP addresses, and what role does this play in distributed systems?
- What are common port numbers and their meanings (HTTP/HTTPS/FTP/SSH ranges)?
- How do firewalls and NAT (Network Address Translation) affect port visibility and routing?

# Sources

- [RFC 793: Transmission Control Protocol (IETF official)](https://www.ietf.org/rfc/rfc793.txt)
- [RFC 9293: Transmission Control Protocol (IETF modern standard)](https://www.rfc-editor.org/rfc/rfc9293.html)
- [TCP and the Three-Way Handshake - RFC 793 Official Specification](https://www.ietf.org/rfc/rfc793.txt)
- [Client-Server Architecture - GeeksforGeeks](https://www.geeksforgeeks.org/system-design/client-server-architecture-system-design/)
- [Client-Server Architecture in API Testing - Educative](https://www.educative.io/courses/learn-rest-soap-api-test-automation-java/what-is-a-client-server-architecture)
- [Distributed Systems - GeeksforGeeks](https://www.geeksforgeeks.org/computer-networks/what-is-a-distributed-system/)
- [IPv4 Datagram Header - GeeksforGeeks](https://www.geeksforgeeks.org/computer-networks/introduction-and-ipv4-datagram-header/)
