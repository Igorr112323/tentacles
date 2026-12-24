"""Receive-only USB UART connection. Never send commands to the controller."""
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


def decode(line):
    try:
        if len(line) > 120 or not line.endswith(b'\n'):
            return None
        body, check = line.rstrip(b'\r\n').rsplit(b'*', 1)
        if check != b'%02X' % reduce(xor, body, 0):
            return None
        tag, status, *fields = body.decode('ascii').split(',')
        if tag != 'T1' or status not in ('W', 'R', 'E', 'C') or len(fields) != 9:
            return None
        data = tuple(map(float, fields))
        if not all(map(math.isfinite, data)):
            return None
        x, y, *angles, bx, by, radius = data
        if (math.hypot(x, y) > 1.001 or math.hypot(bx, by) > 3.141 or
                not 0 < radius <= 80 or not all(0 <= a <= 270 for a in angles)):
            return None
        return Packet(status, x, y, tuple(angles), bx, by, radius)
    except (ValueError, OverflowError):
        return None


def candidates():
    forced = os.getenv('TENTACLE_PORT')
    if forced:
        return [forced]
    usb = [p for p in list_ports.comports() if p.vid is not None or 'USB' in p.hwid.upper()]
    usb.sort(key=lambda p: p.vid not in (0x10c4, 0x1a86, 0x0403, 0x303a))
    return [p.device for p in usb]


def listen(stop, events, ports=candidates, factory=serial.Serial):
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
            with factory(port=None, baudrate=115200, timeout=0.12) as dev:
                dev.dtr = dev.rts = False
                dev.port = name
                dev.open()
                deadline = time.monotonic() + 3.2
                while not stop.is_set() and time.monotonic() < deadline:
                    packet = decode(dev.read_until(b'\n', size=121))
                    if packet is not None:
                        live = True
                        events.put((name, packet))
                        deadline = time.monotonic() + 1.2
        except (OSError, serial.SerialException, ValueError):
            busy = True
        if live:
            events.put(('Связь потеряна. Проверьте кабель USB.', None))
            return
    message = ('Закройте монитор порта и проверьте USB.' if busy else
               'Нет данных T1. Проверьте прошивку.' if names else
               'ESP32 не найдена. Проверьте USB и драйвер.')
    events.put((message, None))


class Receiver:
    def __init__(self):
        self.stop = threading.Event()
        self.events = Queue()
        self.thread = threading.Thread(target=listen, args=(self.stop, self.events), daemon=True)
        self.thread.start()

    def close(self):
        self.stop.set()
        self.thread.join(timeout=0.3)
