"""Run after building remote.exe and bench.exe from remote.cpp."""
import sys
import subprocess
from pathlib import Path
from unittest.mock import patch
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from link import Control, decode, xy_command

wire=xy_command(.5,-.25)
for binary, idle in [('remote','R'),('bench','B')]:
    data=subprocess.check_output([str(Path(binary+'.exe').resolve()),wire.strip().decode()])
    packets=list(map(decode,data.splitlines(keepends=True)))
    assert all(p and p.protocol=='T2' for p in packets)
    assert packets[10].status=='P' and packets[10].bx>0 and packets[10].by<0
    assert packets[-1].status==idle and packets[-1].angles==(135,)*4
    assert any(p.status==('W' if idle=='R' else 'B') for p in packets)
    print(binary, len(packets),'valid frames, return to',idle)

class Port:
    def __init__(self):
        self.output=[]
    def write(self,data):
        self.output.append(data)

control=Control()
port=Port()
p=packets[-1]
with patch('link.time.monotonic',return_value=1) as clock:
    control.service(port,p)
    control.aim(.5,-.25)
    control.service(port,replace(p,protocol='T1',status='R'))
    control.aim(.5,-.25)
    control.service(port,replace(p,status='E'))
    assert not port.output
    control.aim(.5,-.25)
    control.service(port,p)
    clock.return_value=1.18
    control.service(port,p)
    control.aim(.5,-.25)
    control.service(port,p)
    control.release()
    control.service(port,p)
    assert port.output==[wire,b'STOP\n',wire,b'STOP\n']
print('PASS: app to both sketches, CRC, watchdog, STOP, rollover, stale UI and protocol gating')
