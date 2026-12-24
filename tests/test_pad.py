"""Exercise the actual event loop against decoded packets without opening a COM port."""
from pathlib import Path
from queue import Queue
from unittest.mock import patch
from dataclasses import replace
import os
import sys
os.environ['SDL_VIDEODRIVER']='dummy'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import main as app
from link import Control, decode, xy_command
import pygame as pg

class Fake:
    events=Queue()
    control=Control()
    def close(self):
        self.control.release()

pkt=decode(Path('frames.txt').read_bytes().splitlines(keepends=True)[0])
assert pkt.status=='W'
tick=-1

def events():
    global tick
    tick+=1
    s=pg.display.get_surface()
    def down(pos):
        return pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=pos)
    (x,y),r=app.joystick(s.get_size())
    def drag():
        return pg.event.Event(pg.MOUSEMOTION,pos=(x+r,y),buttons=(True,False,False),rel=(r,0))
    if tick==0:
        Fake.events.put(('COM5',pkt))
        return [down(app.controls(*s.get_size())[0].center)]
    if tick==1:
        return [down(app.test_button(s.get_size()).center)]
    if tick==2:
        assert Fake.control.pending is None
        return [down((x,y)),drag()]
    if tick==3:
        assert Fake.control.pending[1]==xy_command(.5,0)
        Fake.events.put(('COM5',replace(pkt,status='P',bx=.15708,angles=(120,150,135,135))))
        return []
    if tick==4:
        pg.image.save(s,'control.png')
        return [pg.event.Event(pg.MOUSEBUTTONUP,button=1,pos=(x+r,y))]
    if tick==5:
        assert Fake.control.pending is None
        return [down((x,y)),drag()]
    if tick==6:
        assert Fake.control.pending
        return [pg.event.Event(pg.WINDOWFOCUSLOST)]
    if tick==7:
        assert Fake.control.pending is None
        return [down((x,y)),drag()]
    if tick==8:
        assert Fake.control.pending
        Fake.events.put(('COM5',replace(pkt,status='E')))
        return []
    assert Fake.control.pending is None
    return [pg.event.Event(pg.QUIT)]

with patch.object(app,'Receiver',Fake),patch.object(pg.event,'get',events), \
     patch.object(pg.mouse,'get_pressed',return_value=(True,False,False)), \
     patch.object(pg.key,'get_focused',return_value=True), \
     patch.object(pg.display,'get_desktop_sizes',return_value=[(1200,900)]), \
     patch.object(app.time,'monotonic',return_value=123.0):
    app.main()
print('PASS: test from W, hold and drag, mouse release, focus loss, I2C error')
