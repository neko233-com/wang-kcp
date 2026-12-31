# wang-kcp

A bounded, message-mode KCP reliable datagram engine implemented in Wang.
The engine is transport-independent: pass UDP payloads (or an in-memory
transport) through `Input`, call `Update` with a monotonic clock and send
the returned datagrams. No socket, background thread, network listener or
third-party native dependency is created by the engine. An explicit optional
nonblocking IPv4 UDP endpoint adapter is also available; only its Bind
call creates a socket.

[中文](README-CN.md) · [Plan/evidence](PLAN.md)

## Usage

Use the exact PascalCase dependency alias `Kcp` in the consumer's `[dependencies]` table (with a reviewed pinned Git dependency or local path). The distribution identity remains `kcp`; the repository and package version are unchanged. Import the compiler-owned `OperatingSystem` name directly.

```wang
import Kcp;
import OperatingSystem;

fn main(){
    const session=Kcp.Default(0x12345678);
    Assert(session.Status().Ok);
    AssertEq(session.Send(b"message"),"");
    const output=session.Update(OperatingSystem.monotonic_ms());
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
message limit131072, congestion window initially one segment. Empty messages are permitted and distinguishable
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
- `Close()`: terminal idempotent release of queued data, flight, receive and
  ACK buffers; pure Session has no OS handle.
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
and honors peer wnd and local send window. From 0.3, `Default` and
`BindLoopback` select congestion-controlled mode. For explicit configuration,
`OpenControlled` and `BindControlled` add canonical-style slow start,
additive-increase credit on advancing cumulative ACK, fast-retransmission
threshold adjustment and timeout collapse to one segment; the effective
admission window is min(peer wnd, local send window, congestion window).
Already-sent segments stay tracked after contraction. `Status` exposes
congestion mode, window and slow-start threshold. Explicit `Open` and
`Bind` retain fixed-window mode for controlled links/diagnostics; do not
deploy this mode uncontrolled on shared Internet links.
Pacing/priority, measured fairness, adaptive MTU, output datagram coalescing
and stream mode are **not implemented**. A congestion window is not a
guarantee of production network fairness or host rate limitation.
The conversation field is not authentication, encryption, peer verification,
handshake, replay protection or anti-amplification. Integrators must supply
appropriate rate limits/authenticated admission and application security.

## Optional native UDP adapter (0.2)

```wang
import Kcp;
import OperatingSystem;

fn main(){
    // Ephemeral local-only bind; configure an already-known peer explicitly.
    const endpoint=Kcp.BindLoopback(12345);
    Assert(endpoint.Status().Open);
    // Replace this example with your verified local server/relay endpoint.
    AssertEq(endpoint.ConnectPeer("127.0.0.1:8910"),"");
    AssertEq(endpoint.Send(b"hello"),"");
    const result=endpoint.Pump(OperatingSystem.monotonic_ms(),32);
    Assert(result.Ok);
    endpoint.Close();
}
```

`Bind(localAddress, conversation, mtu, sendWindow, receiveWindow, pendingLimit,
messageLimit)` is an explicit recoverable numeric IPv4 bind; pass
`127.0.0.1:0` for ephemeral local-only use. No implicit public listener. Prefer `BindControlled` with the same arguments
for an explicitly configured congestion-controlled endpoint.
`ConnectPeer(numericIPv4Port)` accepts one exact numeric unicast destination
with nonzero port and may only succeed once. No DNS, IPv6, unsolicited peer
discovery or address migration. Only datagrams from the exact configured
source IP and port enter the protocol; this is **not authentication**.

`Pump(now, maxRead)` processes at most 1..256 nonblocking reads, each capped
at the configured MTU. Truncated datagrams are consumed and discarded
individually; foreign-source and malformed packets never enter the session.
The bounded output array is submitted to the exact configured peer. A
would-block send is treated as network loss (KCP retransmits data); a
terminal socket or protocol error closes the handle and preserves partial
I/O counts in its result. `Status` has protocol and cumulative I/O counters,
including truncation, foreign, malformed, protocol ACK backpressure and
send would-block. `Receive` drains complete messages. `Wait(timeoutMs)`
uses native UDP read readiness, accepts 0..1000ms, and returns 1/0/-2 for
ready/timeout/error; use `NextUpdate` to limit sleep to protocol deadlines.
`Close()` is idempotent and releases that socket plus internal queue/buffer
storage. Calls are serialized by the endpoint owner. No other process or
background task is started.

Requires Wang's checked `Net.TryUdpBind`, owned `TryUdpRecvFrom` /
`TryUdpSendTo`, `UdpSetNonblocking` and `UdpPoll` peer-window APIs
(the checked bind in core `6d03c20`). The actual M4 VM/native gate uses
only literal loopback ephemeral endpoints and an owned UDP relay:
`CWANG=0 wang test tests/Udp.test.wang --strict --native -j 1` or
`CWANG=0 wang build tools/UdpProbe.wang -o build/UdpProbe` then the resulting CLI.
The relay deliberately drops first packets, reverses and duplicates
datagrams, rejects wrong-source/oversize/malformed input, closes and
rebinds. No public/WAN/Windows/Linux execution or performance claim.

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
verified subset in both congestion-disabled and congestion-enabled settings,
not an assertion of exact KCP timer/congestion algorithm identity.

Actual Wang VM/native tests and independent compiled original C peer
covered bidirectional fragmentation, binary/empty messages, packet
drop/reorder/duplicates, compound input, timestamp wrap, fast retransmission
and held zero-window recovery. See PLAN for exact receipts and limits.

```sh
CWANG=0 wang test tests --strict -j 1
CWANG=0 wang test tests --strict --native -j 1
CWANG=0 wang build tools/Peer.wang -o build/Peer
# Put the exact pinned ikcp.c, ikcp.h, LICENSE in build/KcpReference manually.
# The harness SHA-checks all three before compiling the small C reference.
python3 tools/VerifyCanonical.py --reference build/KcpReference --peer build/Peer/kcp --wang /path/to/wang
```

The C fixture is local deterministic virtual-time only and cleans its owned
scratch; platform performance, WAN behavior and production game-server acceptance
are separate work. Local UDP VM/native adapter is independently tested above.

## Independent Linux x86_64 local-path consumer (Wang 1.1.0)

The example in [qualifications/LinuxConsumer](qualifications/LinuxConsumer) is a separate package that declares `Kcp = { path = "../.." }` and imports `Kcp` by its public PascalCase alias. No changes to library source or distribution manifest; no Git install qualification.

Official Wang 1.1.0 Linux x86_64 compiler SHA256 `63412b8b59ceaf38681620231b38f37ca93f5346ed38fa10aa49f06042dce6fc`, CWANG=0, empty PATH. Strict ownership 63 functions/3 modules/0 diagnostics, native build 3 modules/plugins off (612292 bytes, SHA256 `4406ecfb6de473addc524095a564b46433290d55a466b073c2fb740cfcc011eb`). Actual independent localhost UDP relay: three distinct tiny messages received in order exactly once in each direction, first PUSH dropped each way, retransmitted PUSH duplicated each way, next two reversed each way, 1/1 retransmissions, 14 relay datagrams, acknowledged flight drained, idempotent close and exact rebind of both ports. Three commands exit 0, empty stderr, owned scratch cleaned.

Run from an isolated checkout of the exact source, using the reviewed released compiler and Python only for the developer fixture:

```sh
cd qualifications/LinuxConsumer
CWANG=0 wang check . --ownership --json
CWANG=0 wang build-bin . --backend native --no-plugins -o build/consumer
python3 -I -B RelaySmoke.py build/consumer/kcp-loopback-consumer
```

Only this affected consumer example was executed; no old C interoperability suite rerun. This proves scoped native Linux local-path consumer/UDP behavior, not independent Git installation, external network/TLS/auth, performance/fairness, Windows or other platform release qualification.
