---
name: wang-kcp
description: Implement and verify bounded reliable message-mode KCP sessions using Wang and explicit datagram transport.
---
Read README.md and src/Kcp.wang for exact API; use a lock-pinned package and
one session owner. Declare exact consumer dependency alias `Kcp`, import `Kcp`, and import `OperatingSystem` for monotonic time; distribution name `kcp` remains unchanged. No legacy aliases or case-folding. Choose matching conversation/MTU and bounded send/receive
windows/message budgets. Send accepts into queue, not remote delivery.
Pass each actual datagram intact to Input with nondecreasing monotonic ms.
Call Update and transmit all returned datagrams; use NextUpdate, drain
Receive until not ready, handle terminal dead-link/fragment errors and
application backpressure. Do not mutate session internals or use wall clock.
KCP is not cryptography or authentication. Default/BindLoopback use bounded
congestion-window policy; prefer explicit OpenControlled/BindControlled for
shared links, fixed-window Open/Bind only on controlled links. No pacing or
fairness guarantee: authenticate admission, rate-limit and secure the host.
Use explicit CWANG=0 tiny deterministic Wang strict checks and only affected VM/native checks and exact original C
reference fixture when modifying wire behavior; no expensive Actions or
unbounded processes, sockets, queues or disk. Keep PLAN evidence scoped.

Optional UDP endpoint: BindLoopback or explicit literal IPv4 Bind, ConnectPeer
once (fixed exact source/port, not auth), Pump with 1..256 reads and monotonic
ms, Wait bounded by NextUpdate and 1000ms, Receive until empty, Close idempotent.
Never accept truncated or foreign datagrams, do not automatically bind public
interfaces or migrate peer address. Use owned bytes/peer descriptors for Wang
UDP host calls; actual local relay test covers dropped/reversed/duplicate packets.

- Independent local-path Kcp consumer: see `qualifications/LinuxConsumer`; strict/native build with CWANG=0, developer-only `RelaySmoke.py` bounded localhost UDP. Linux x86_64 official Wang1.1.0 actually verified 3 ordered messages each way once after loss/dup/reorder, ACK drain and exact port rebind; no Git install, WAN or throughput claim. Do not rerun old C suite for this qualification example.
