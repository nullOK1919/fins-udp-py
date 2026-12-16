"""In-process FINS/UDP responder used by the tests (no real PLC needed)."""

from __future__ import annotations

import socket
import struct
import threading


class FakePlc:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self.words: dict[tuple[int, int], int] = {}  # (area code, address) -> word
        self.fail_with: tuple[int, int] | None = None
        self.silent = False
        self.last_request: bytes = b""
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._t.start()
        return self

    def stop(self):
        self._stop.set()
        self._t.join()
        self.sock.close()

    def _run(self):
        while not self._stop.is_set():
            try:
                req, peer = self.sock.recvfrom(4096)
            except socket.timeout:
                continue
            self.last_request = req
            if self.silent:
                continue
            self.sock.sendto(self._answer(req), peer)

    def _answer(self, req: bytes) -> bytes:
        # swap destination / source in the header, mark as response
        h = req[:10]
        hdr = bytes([0xC0, 0x00, 0x02, h[6], h[7], h[8], h[3], h[4], h[5], h[9]])
        mrc, src = req[10], req[11]
        body = req[12:]
        if self.fail_with:
            return hdr + bytes([mrc, src, *self.fail_with])
        area, addr, bit, count = struct.unpack(">BHBH", body[:6])
        bit_area = area in (0x30, 0x31, 0x32, 0x33, 0x02)
        word_area = {0x30: 0xB0, 0x31: 0xB1, 0x32: 0xB2, 0x33: 0xB3, 0x02: 0x82}.get(area, area)
        if src == 0x01:  # read
            if bit_area:
                w = self.words.get((word_area, addr), 0)
                data = bytes([(w >> bit) & 1])
            else:
                data = b"".join(
                    struct.pack(">H", self.words.get((area, addr + i), 0)) for i in range(count)
                )
            return hdr + bytes([mrc, src, 0, 0]) + data
        # write
        payload = body[6:]
        if bit_area:
            w = self.words.get((word_area, addr), 0)
            w = (w | (1 << bit)) if payload[0] else (w & ~(1 << bit))
            self.words[(word_area, addr)] = w
        else:
            for i in range(count):
                (v,) = struct.unpack(">H", payload[2 * i : 2 * i + 2])
                self.words[(area, addr + i)] = v
        return hdr + bytes([mrc, src, 0, 0])
