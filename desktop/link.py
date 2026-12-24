"""USB UART telemetry and opt-in, momentary control for T2 firmware."""
from dataclasses import dataclass
from functools import reduce
import math
from operator import xor
import os
from queue import Queue
import threading
import time

import serial
from serial.tools import list_ports


@dataclass(frozen=True)
class Packet:
    status: str
    x: float
    y: float
    angles: tuple
    bx: float
    by: float
    radius: float
    protocol: str


def xy_command(x, y):
    """Send signed thousandths and CRC-8/ATM. No arbitrary PWM writes."""
    if not all(math.isfinite(v) and abs(v)<=1 for v in (x,y)):
        raise ValueError('XY out of range')
    body = b'XY,%+05d,%+05d' % (round(x*1000),round(y*1000))
    crc = 0
    for value in body:
        crc ^= value
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 128 else 0)) & 255
    return body + b'*%02X\n' % crc


class Control:
    """Latest target only. A blocked UI cannot renew a movement indefinitely."""
    def __init__(self):
        self.pending = None
        self.sent = False

    def aim(self, x, y):
        self.pending = (time.monotonic(), xy_command(x,y))

    def release(self):
        self.pending = None

    def service(self, dev, packet):
        if packet.protocol != 'T2' or packet.status in ('E','C'):
            self.release()
            self.sent = False
            return
        latest = self.pending
        if latest and time.monotonic()-latest[0] < .150:
            self.sent = True
            dev.write(latest[1])
        else:
            self.stop(dev)

    def stop(self, dev):
        if self.sent:
            self.sent = False
            dev.write(b'STOP\n')


def decode(line):
    try:
        if len(line) > 120 or not line.endswith(b'\n'):
            return None
        body, check = line.rstrip(b'\r\n').rsplit(b'*', 1)
        if check != b'%02X' % reduce(xor, body, 0):
            return None
        tag, status, *fields = body.decode('ascii').split(',')
        allowed = {'T1': ('W','R','E','C'), 'T2': ('B','W','R','P','E','C')}
        if status not in allowed.get(tag, ()) or len(fields) != 9:
            return None
        data = tuple(map(float, fields))
        if not all(map(math.isfinite, data)):
            return None
        x, y, *angles, bx, by, radius = data
        if (math.hypot(x, y) > 1.001 or math.hypot(bx, by) > 3.141 or
                not 0 < radius <= 80 or not all(0 <= a <= 270 for a in angles)):
            return None
        return Packet(status, x, y, tuple(angles), bx, by, radius, tag)
    except (ValueError, OverflowError):
        return None


def candidates():
    forced = os.getenv('TENTACLE_PORT')
    if forced:
        return [forced]
    usb = [p for p in list_ports.comports() if p.vid is not None or 'USB' in p.hwid.upper()]
    usb.sort(key=lambda p: p.vid not in (0x10c4, 0x1a86, 0x0403, 0x303a))
    return [p.device for p in usb]


def listen(stop, events, ports=candidates, factory=serial.Serial, control=None):
    try:
        names = ports()
    except OSError:
        names = []
    busy = False
    for name in names:
        if stop.is_set():
            return
        live = False
        try:
            with factory(port=None, baudrate=115200, timeout=0.12, write_timeout=.08) as dev:
                dev.dtr = dev.rts = False
                dev.port = name
                dev.open()
                deadline = time.monotonic() + 3.2
                while not stop.is_set() and time.monotonic() < deadline:
                    packet = decode(dev.read_until(b'\n', size=121))
                    if packet is not None:
                        live = True
                        if control and not stop.is_set():
                            control.service(dev, packet)
                        events.put((name, packet))
                        deadline = time.monotonic() + 1.2
                if control:
                    control.stop(dev)
        except (OSError, serial.SerialException, ValueError):
            busy = True
        if live:
            events.put(('Связь потеряна. Проверьте кабель USB.', None))
            return
    message = ('Закройте монитор порта и проверьте USB.' if busy else
               'Нет данных. Проверьте прошивку.' if names else
               'ESP32 не найдена. Проверьте USB и драйвер.')
    events.put((message, None))


class Receiver:
    def __init__(self):
        self.stop = threading.Event()
        self.events = Queue()
        self.control = Control()
        self.thread = threading.Thread(target=listen, args=(self.stop, self.events),
                                       kwargs={'control': self.control}, daemon=True)
        self.thread.start()

    def close(self):
        self.control.release()
        self.stop.set()
        self.thread.join(timeout=0.3)
