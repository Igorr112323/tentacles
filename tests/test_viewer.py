"""Run from the directory containing the host sketch's frames.txt."""
import sys
from pathlib import Path
import os
from queue import Queue
from unittest.mock import patch

os.environ['SDL_VIDEODRIVER']='dummy'
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'desktop'))
import main as viewer
from link import decode
from pygame import event, display, MOUSEBUTTONDOWN, QUIT

frames = [decode(line) for line in Path('frames.txt').read_bytes().splitlines(keepends=True)]
queue = Queue()
seen = []
closed = []
class Receiver:
    events = queue
    def close(self):
        closed.append(True)

def events():
    i = len(seen)
    screen = display.get_surface()
    if i == 0:
        seen.append('start')
        queue.put(('COM4',frames[0]))
        return [event.Event(MOUSEBUTTONDOWN,button=1,pos=viewer.controls(*screen.get_size())[0].center)]
    seen.append(hash(viewer.pg.image.tobytes(screen,'RGB')))
    if i==1:
        queue.put(('COM4',frames[34]))
    if i==2:
        queue.put(('COM4',frames[64]))
    if i==3:
        queue.put(('Связь потеряна.',None))
    return [event.Event(QUIT)] if i==4 else []

with patch.object(viewer,'Receiver',Receiver),patch.object(event,'get',events):
    viewer.main()
assert len(set(seen))==5 and closed==[True]
print('PASS: connect, waiting, two distinct live poses, disconnect and back to menu')
