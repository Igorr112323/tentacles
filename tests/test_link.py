from pathlib import Path
import sys
import threading
import unittest
from queue import Queue
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'desktop'))
from link import decode, listen


class TestUSB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lines = Path('frames.txt').read_bytes().splitlines(keepends=True)

    def test_firmware(self):
        packets = list(map(decode,self.lines))
        self.assertEqual(len(packets),162)
        self.assertTrue(all(packets))
        self.assertEqual(set(p.status for p in packets),set('WER'))
        self.assertEqual(packets[-1].status,'R')
        self.assertEqual(packets[-1].bx,0)
        self.assertTrue(any(p.bx>0 and p.by<0 for p in packets))

    def test_reject(self):
        for line in (b'boot\n',b'\xff\xfe',self.lines[0][:-1],self.lines[0].replace(b'W',b'R')):
            self.assertIsNone(decode(line))

    def test_no_usb(self):
        events=Queue()
        listen(threading.Event(),events,lambda: [])
        self.assertIsNone(events.get_nowait()[1])

    def test_unplug(self):
        lines=iter([b'garbage\n']+self.lines)
        class Mock:
            def __init__(self,**kw):
                assert kw['baudrate']==115200
            def __enter__(self): return self
            def __exit__(self,*exc): pass
            def open(self): pass
            def read_until(self,*args,**kw):
                data=next(lines,None)
                if data is None: raise OSError('removed')
                return data
        events=Queue()
        listen(threading.Event(),events,lambda:['COM4'],Mock)
        self.assertEqual(events.qsize(),len(self.lines)+1)
        for line in self.lines:
            self.assertEqual(events.get_nowait(),('COM4',decode(line)))
        self.assertIn('потеряна',events.get_nowait()[0])


if __name__=='__main__':
    unittest.main()
