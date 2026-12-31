"""Tiny local-only independent UDP relay for the Kcp dependency consumer."""
import select
import socket
import subprocess
import sys
import time
from pathlib import Path

def parse_address(text):
    host,port=text.rsplit(':',1)
    assert host=='127.0.0.1' and 0<int(port)<=65535
    return host,int(port)

def main():
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as relay:
        relay.bind(('127.0.0.1',0))
        host,port=relay.getsockname()
        relay.setblocking(False)
        child=subprocess.Popen([str(Path(sys.argv[1]).resolve()),f'{host}:{port}'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            assert select.select([child.stdout],[],[],5)[0]
            ready=child.stdout.readline().strip().split()
            assert len(ready)==3 and ready[0]=='ready',ready
            a,b=map(parse_address,ready[1:])
            assert a!=b
            target={a:b,b:a}
            drops={a:0,b:0}
            duplicates={a:0,b:0}
            held={}
            reordered={a:0,b:0}
            count=0
            deadline=time.monotonic()+8
            while child.poll() is None and time.monotonic()<deadline:
                if not select.select([relay],[],[],0.05)[0]:
                    continue
                datagram,peer=relay.recvfrom(1500)
                assert peer in target and 24<=len(datagram)<=1200
                assert datagram[:4]==bytes.fromhex('78563412')
                count+=1
                assert count<=128
                if datagram[4]==81 and drops[peer]==0:
                    drops[peer]+=1
                    continue
                if datagram[4]==81:
                    sequence=int.from_bytes(datagram[12:16],'little')
                    if sequence==1 and not reordered[peer]:
                        held.setdefault(peer,datagram)
                        continue
                    if sequence==2 and not reordered[peer]:
                        assert peer in held
                        relay.sendto(datagram,target[peer])
                        relay.sendto(held.pop(peer),target[peer])
                        reordered[peer]+=1
                        continue
                relay.sendto(datagram,target[peer])
                if datagram[4]==81 and not duplicates[peer]:
                    relay.sendto(datagram,target[peer])
                    duplicates[peer]+=1
            out,err=child.communicate(timeout=2)
            assert child.returncode==0 and not err,(child.returncode,err)
            fields=out.strip().split()
            assert len(fields)==3 and fields[0]=='complete' and min(map(int,fields[1:]))>=1,out
            assert sum(drops.values())==2 and sum(duplicates.values())==2 and sum(reordered.values())==2 and not held
            print(f'Kcp Linux local-path consumer: 3 tiny messages exact ordered once each direction; dropped first PUSH each way, duplicated retried PUSH each way, reordered next two each way, actual retransmissions {fields[1]}/{fields[2]}, {count} relay datagrams, closed and rebound both ports')
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate(timeout=2)
if __name__=='__main__':main()
