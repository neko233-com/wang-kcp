"""Deterministic Wang <-> pinned original KCP C interop; no network or large samples."""
from __future__ import annotations
import argparse
import ctypes as C
import hashlib
import heapq
import os
from pathlib import Path
import selectors
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent.parent
CONV=0x12345678
PIN="b1a7a2101dcbb96017681a500d6b82bbe5a88766"
HASHES={"ikcp.c":"8654038a70d1bbe605aa94f066554ffb30bf28580a58769970221de3ba5027f0",
        "ikcp.h":"d67a0e67ba5701f1e882894b4415c4d3ad3d7d9f7231dd2ca68c6037c5217933",
        "LICENSE":"6587fd02a924b97dbd6758b0573ddec056fb494a84f3709c5aaa33ce1f7f029c"}
CB=C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_int,C.c_void_p,C.c_void_p)

def load(ref:Path,folder:Path):
    for file,sha in HASHES.items():
        assert hashlib.sha256((ref/file).read_bytes()).hexdigest()==sha, f"reference mismatch: {file}"
    target=folder/("libikcp.dylib" if sys.platform=="darwin" else "libikcp.so")
    flags=["-dynamiclib"] if sys.platform=="darwin" else ["-shared","-fPIC"]
    subprocess.run(["cc","-O2",*flags,str(ref/"ikcp.c"),"-o",str(target)],check=True,timeout=30)
    lib=C.CDLL(str(target))
    def bind(name,ret,types):f=getattr(lib,name);f.restype=ret;f.argtypes=types
    ptr=C.c_void_p;uint=C.c_uint32;integer=C.c_int
    bind("ikcp_create",ptr,[uint,ptr]);bind("ikcp_release",None,[ptr])
    bind("ikcp_setoutput",None,[ptr,CB]);bind("ikcp_setmtu",integer,[ptr,integer])
    bind("ikcp_nodelay",integer,[ptr,integer,integer,integer,integer])
    bind("ikcp_wndsize",integer,[ptr,integer,integer]);bind("ikcp_update",None,[ptr,uint])
    bind("ikcp_input",integer,[ptr,ptr,C.c_long]);bind("ikcp_send",integer,[ptr,ptr,integer])
    bind("ikcp_recv",integer,[ptr,ptr,integer]);bind("ikcp_peeksize",integer,[ptr]);bind("ikcp_waitsnd",integer,[ptr])
    return lib

class Canonical:
    def __init__(self,lib,controlled=False):
        self.lib=lib;self.handle=lib.ikcp_create(CONV,None);assert self.handle
        self.out=[];self.callback=CB(self.output);lib.ikcp_setoutput(self.handle,self.callback)
        assert lib.ikcp_setmtu(self.handle,256)==0
        assert lib.ikcp_wndsize(self.handle,128,128)==0
        assert lib.ikcp_nodelay(self.handle,1,10,2,0 if controlled else 1)==0
    def output(self,data,n,*_):
        self.out.append(C.string_at(data,n));return 0
    def send(self,data):
        buf=C.create_string_buffer(data or b"\0");assert self.lib.ikcp_send(self.handle,buf,len(data))>=0
    def input(self,t,data):
        buf=C.create_string_buffer(data);assert self.lib.ikcp_input(self.handle,buf,len(data))==0
    def update(self,t):
        self.lib.ikcp_update(self.handle,t&0xffffffff);out=self.out;self.out=[];return out
    def receive(self):
        n=self.lib.ikcp_peeksize(self.handle)
        if n<0:return None
        assert n<=16384
        buf=C.create_string_buffer(max(n,1));assert self.lib.ikcp_recv(self.handle,buf,n)==n
        return bytes(buf.raw[:n])
    def pending(self):return self.lib.ikcp_waitsnd(self.handle)
    def close(self):self.lib.ikcp_release(self.handle)

class Wang:
    def __init__(self,command,folder):
        self.stderr=(folder/"Peer.stderr").open("wb")
        self.p=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.stderr,text=True,bufsize=1)
        self.selector=selectors.DefaultSelector();self.selector.register(self.p.stdout,selectors.EVENT_READ)
    def request(self,line):
        assert self.p.poll() is None
        self.p.stdin.write(line+"\n");self.p.stdin.flush()
        assert self.selector.select(timeout=10), f"peer command timed out: {line[:50]}"
        answer=self.p.stdout.readline().strip()
        assert answer and not answer.startswith("ERR"),(line[:50],answer)
        return answer
    def send(self,data):assert self.request("send "+(data.hex() or "-"))=="OK"
    def input(self,t,data):assert self.request(f"input {t} {data.hex()}")=="OK"
    def update(self,t):
        row=self.request(f"tick {t}").split();assert row[0]=="P";return [bytes.fromhex(x) for x in row[1:]]
    def receive(self):
        row=self.request("recv")
        if row=="NONE":return None
        assert row.startswith("M ");return b"" if row=="M -" else bytes.fromhex(row[2:])
    def stats(self):
        row=self.request("stats").split();assert row[0]=="S";return list(map(int,row[1:]))
    def pending(self):
        s=self.stats();return s[0]+s[1]
    def close(self):
        try:
            if self.p.poll() is None:
                assert self.request("quit")=="BYE"
                assert self.p.wait(timeout=10)==0
        finally:
            if self.p.poll() is None:self.p.kill();self.p.wait(timeout=5)
            self.selector.close();self.p.stdin.close();self.p.stdout.close();self.stderr.close()

def commands(packet):
    at=0;out=[]
    while at<len(packet):
        assert at+24<=len(packet)
        cmd=packet[at+4];n=int.from_bytes(packet[at+20:at+24],"little")
        out.append(cmd);at+=24+n
    assert at==len(packet);return out

def drain(peer,result):
    for _ in range(512):
        msg=peer.receive()
        if msg is None:return
        result.append(msg)
    raise AssertionError("unexpected receive volume")

def scenario(wang,cpp,flow=False,controlled=False):
    peers=[wang,cpp];received=[[],[]]
    messages=([[bytes([i]) for i in range(130)],[bytes([255-i]) for i in range(130)]] if flow else
              [[b"",bytes((i*17+3)%256 for i in range(1600)),b"\x00\xffA",b"tail-a"],
               [b"start-b",bytes((i*19+7)%256 for i in range(2048)),b"",b"\xff\x00tail-b"]])
    for i in range(2):
        for data in messages[i]:peers[i].send(data)
    base=4294967200 if not flow else 0
    queue=[];counter=0;dropped=0;dupes=0;first=[True,True];probes=[0,0];compound=0
    # Everything is synthetic and deterministic: no packet loss or clock
    # scheduling depends on real wall time, random seeds or external sockets.
    def emit(source,t,packets):
        nonlocal counter,dropped,dupes,compound
        for packet in packets:
            assert 24<=len(packet)<=256
            cmds=commands(packet);compound+=len(cmds)>1
            probes[source]+=cmds.count(83);counter+=1
            if not flow and ((first[source] and 81 in cmds) or counter%13==0):
                first[source]=False;dropped+=1;continue
            delay=10 if flow else [20,60,10,30][counter%4]
            heapq.heappush(queue,(t+delay,counter,1-source,packet))
            if not flow and counter%5==0:
                counter+=1;dupes+=1;heapq.heappush(queue,(t+delay+10,counter,1-source,packet))
    done=False;zero=False;maximum_cwnd=0
    for offset in range(0,10001,10):
        t=base+offset
        # Original peer's clock is initialized before the first packet input.
        emit(1,t,cpp.update(t))
        while queue and queue[0][0]<=t:
            _,_,destination,packet=heapq.heappop(queue);peers[destination].input(t,packet)
        emit(0,t,wang.update(t))
        if controlled:maximum_cwnd=max(maximum_cwnd,wang.stats()[8])
        if flow and offset<5500:
            if offset%100==0:
                stats=wang.stats()
                zero |= stats[4]==0 and stats[2]==128
        else:
            for i in range(2):drain(peers[i],received[i])
        if (not flow or offset>=5500) and received==[messages[1],messages[0]] and wang.pending()==0 and cpp.pending()==0:
            done=True;break
    assert done,(flow,len(received[0]),len(received[1]),wang.stats(),cpp.pending())
    assert received==[messages[1],messages[0]]
    stats=wang.stats()
    assert stats[0:4]==[0,0,0,0],stats
    if flow:assert zero and probes[0]>0 and probes[1]>0,(zero,probes)
    else:assert dropped>0 and dupes>0 and compound>0 and stats[6]>0
    if controlled:assert maximum_cwnd>1 and maximum_cwnd<=128 and stats[6]>stats[7],(maximum_cwnd,stats)
    print(f"canonical {PIN}: {'zero-window' if flow else 'controlled loss' if controlled else 'loss/reorder/wrap'}; delivered {len(received[0])}+{len(received[1])}; drops={dropped}, duplicates={dupes}, compound={compound}, probes={probes}, Wang retransmits={stats[6]}, fast={stats[7]}, virtual ms={offset}, maximum observed controlled cwnd={maximum_cwnd}")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference",type=Path,required=True,help="pinned ikcp.c/h/LICENSE files")
    p.add_argument("--peer",type=Path,required=True,help="actual native Wang peer executable")
    p.add_argument("--wang",type=Path,help="also run actual VM peer")
    a=p.parse_args();reference=a.reference.resolve(strict=True);native=a.peer.resolve(strict=True)
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="canonical-kcp-",dir=ROOT/"build") as temp:
        folder=Path(temp);lib=load(reference,folder)
        for command,flow,controlled in [([str(native)],False,False),([str(native)],True,False),([str(native),"controlled"],False,True)]+([([str(a.wang.resolve(strict=True)),"run","tools/Peer.wang"],False,False),([str(a.wang.resolve(strict=True)),"run","tools/Peer.wang","--","controlled"],False,True)] if a.wang else []):
            w=Wang(command,folder);c=Canonical(lib,controlled)
            try:scenario(w,c,flow,controlled)
            finally:
                try:w.close()
                finally:c.close()

if __name__=="__main__":main()
