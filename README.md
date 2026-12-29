# wang-kcp

A bounded, message-mode KCP reliable datagram engine implemented in Wang.
The engine is transport-independent: pass UDP payloads (or an in-memory
transport) through `Input`, call `Update` with a monotonic clock and send
the returned datagrams. No socket, background thread, network listener or
third-party native dependency is created by the engine.

[中文](README-CN.md) · [Plan/evidence](PLAN.md)

## Usage

```wang
import kcp;
import os;

fn main(){
    const session=kcp.Default(0x12345678);
    Assert(session.Status().Ok);
    AssertEq(session.Send(b"message"),"");
    const output=session.Update(os.monotonic_ms());
    Assert(output.Ok);
    // The caller sends every output.Datagrams[i] with an explicit transport.
    // On receipt call session.Input(now, packet); then drain session.Receive().
}
```

`Open(conversation, mtu, sendWindow, receiveWindow, pendingLimit, messageLimit)`
validates u32 conversation (both peers agree), MTU 64–1400, send window 1–256,
receive window 128–256 (canonical message-mode minimum), pending segments
at least the send window and at most 4096, and message bytes 1 through
127 × (MTU−24). `Default`: MTU1200, send64, receive128, pending512,
message limit131072. Empty messages are permitted and distinguishable
from no message. No input/output buffers are borrowed after the call.

- `Send(bytes)`: empty error string on acceptance; explicit backpressure or
  message limit error, no hidden queue growth. Accepted does **not** mean
  delivered.
- `Input(now,datagram)`: checked little-endian KCP header and full compound
  datagram validation before mutation, independent selective ACK and cumulative
  UNA, in-window duplicate suppression and reorder buffering. Call with exact
  received datagram bytes, **not** a concatenated stream. Empty error on
  valid processing; invalid input/clock errors do not advance the state.
- `Update(now)`: owned datagrams, one wire segment per output (a canonical
  receiver accepts it); ACKs, new sends, retransmissions, remote zero-window
  probes and window updates. No internal transmit. A dropped output behaves
  like network loss; the caller must not pretend it was sent or mark a message
  delivered. Acknowledge application semantics separately if needed.
- `Receive()`: explicit `Ok/Ready/Error/Data` complete ordered message;
  no partial fragment exposure. Drain until not ready. Malformed contiguous
  fragment chains/message overflow fail closed and terminate that session.
- `NextUpdate(now)`: advisory deadline in absolute monotonic ms, at most
  100 ms when idle; invoke earlier on send/input, typically 10 ms scheduling
  for low latency. `Status()` gives bounded queue/reorder/ACK counts, sequence,
  window, retransmit and RTO counters.

The session is **single owner** (no concurrent calls or external mutation of
internal fields). The caller supplies nondecreasing absolute millisecond
ticks in [0,10^12]; wire timestamp is narrowed modulo 2³² with signed modular
comparison. No wall-clock jumps. Sender pending segment bound includes queue
and flight; receiver ready and reorder each ≤ receive window, deduplicated ACK
queue ≤ 2 × receive window. An update emits at most 2 × receive window +
send window + 2 datagrams. At maximum config raw queued sender payload is
≤ 5,636,096 bytes; this is not a bound on total graph/process allocation
or host queues. Retries are bounded to 20 transmissions per flight; a dead
link becomes explicit terminal failure. The implementation performs ordinary
RTT/RTO backoff with 100 ms minimum and ACK-triggered fast retransmission,
and honors both peer wnd and local send window. Congestion control,
pacing/priority, adaptive MTU, output datagram coalescing and stream mode are
**not implemented**; do not deploy uncontrolled traffic to the Internet.
The conversation field is not authentication, encryption, peer verification,
handshake, replay protection or anti-amplification. Integrators must supply
appropriate rate limits/authenticated admission and application security.

## Canonical wire and interoperability

Protocol reference: [skywind3000/kcp MIT, exact
b1a7a2101dcbb96017681a500d6b82bbe5a88766](https://github.com/skywind3000/kcp/tree/b1a7a2101dcbb96017681a500d6b82bbe5a88766).
The implementation is authored Wang code; the original C/h are not vendored
in this repository. Copyright/reference license is retained in LICENSE.

24-byte little-endian KCP segment header: conv:u32, cmd:u8 (81 PUSH,
82 ACK, 83 WASK, 84 WINS), frg:u8, wnd:u16, ts:u32, sn:u32, una:u32,
len:u32 then payload. Compound input is supported; output is single-segment
datagrams. Fragment counts, cumulative ack, receive ordering and zero-window
probe behavior are interoperable with message-mode canonical C for the
verified subset using congestion-disabled settings, not an assertion of exact
KCP timer/congestion algorithm identity.

Actual Wang VM/native tests and independent compiled original C peer
covered bidirectional fragmentation, binary/empty messages, packet
drop/reorder/duplicates, compound input, timestamp wrap, fast retransmission
and held zero-window recovery. See PLAN for exact receipts and limits.

```sh
wang test tests --strict -j 1
wang test tests --strict --native -j 1
wang build tools/Peer.wang -o build/Peer
# Put the exact pinned ikcp.c, ikcp.h, LICENSE in build/KcpReference manually.
# The harness SHA-checks all three before compiling the small C reference.
python3 tools/VerifyCanonical.py --reference build/KcpReference --peer build/Peer/kcp --wang /path/to/wang
```

The C fixture is local deterministic virtual-time only and cleans its owned
scratch; platform performance, live UDP transport and production game-server
acceptance are separate work.
