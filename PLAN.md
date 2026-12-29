# wang-kcp development plan

- [x] Canonical 24-byte little-endian wire codec, strict compound parse/conv/field bounds before mutation, PUSH/ACK/WASK/WINS.
- [x] Message fragmentation/reassembly/empty payload, ordered bounded receive/duplication suppression, remote/local window, bounded send/flight/ACK queues, explicit backpressure and dead-link.
- [x] Selective/cumulative ACK, RTT/RTO timeout-backoff, conservative fast retransmission, external monotonic tick and advisory scheduling, timestamp uint32 wrap, zero-window probe/tell.
- [x] Strict Wang ownership; focused VM/native5/5 golden, loss/reorder/duplication, timeout/deadlink, timestamp, zero-window and owned payload/malformed chain guards.
- [x] Actual native and VM original C KCP peer, local deterministic tiny payload and fixed clock, upstream exact b1a7a2101dcbb96017681a500d6b82bbe5a88766; ikcp.c SHA256 8654038a70d1bbe605aa94f066554ffb30bf28580a58769970221de3ba5027f0, ikcp.h d67a0e67ba5701f1e882894b4415c4d3ad3d7d9f7231dd2ca68c6037c5217933, LICENSE 6587fd02a924b97dbd6758b0573ddec056fb494a84f3709c5aaa33ce1f7f029c. Each VM/native bidirectional 4+4 messages (empty and binary included), 6 dropped datagrams, 13 duplicates, 6 compound input datagrams, 4 Wang retransmissions/all fast, virtual 280ms spanning u32 timestamp wrap. Native held bidirectional windows 130+130 messages, 1 WASK each, 28 compound datagrams, resumed, virtual 5550ms. This is canonical protocol interoperability for a verified subset, not timing/SLA.
- [ ] Explicit live local UDP adapter, host-owned session/peer lifecycle and actual loopback including binary/loss/reorder; no public bind by default.
- [ ] Congestion-controlled/paced fairness, datagram coalescing, timer and allocation profiling under modest bounded concurrent session workload.
- [ ] Cross-platform actual Windows/Linux x64 native acceptance, hostile protocol fuzz/resource proof, secure application admission/transport guidance; no production claim.

Compiler receipt: Wang 1.0.10 local verified scoped candidate SHA256 7d8ee495d92a086b1e470b6ecd5a0dce64feac81827fb5529788907a0f9fc974 (not a public-source identity claim). No GitHub Actions or large data used.
