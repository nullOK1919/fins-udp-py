"""Minimal FINS/UDP client (memory area read / write)."""

from __future__ import annotations

import socket
import struct
from typing import Sequence

from . import frame
from .errors import FinsProtocolError, FinsTimeoutError
from .frame import Address

DEFAULT_PORT = 9600
# FINS limits a single command to 2000 bytes of data -> 999 words max.
MAX_WORDS = 999


class FinsUdpClient:
    """Talk to an Omron PLC over FINS/UDP.

    >>> with FinsUdpClient("192.168.0.10", dest_node=10, src_node=5) as plc:
    ...     plc.read_words("DM", 100, 3)
    """

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_PORT,
        *,
        dest_node: int,
        src_node: int,
        dest_network: int = 0,
        dest_unit: int = 0,
        src_network: int = 0,
        src_unit: int = 0,
        timeout: float = 2.0,
    ):
        self._addr = (host, port)
        self._dest = Address(dest_network, dest_node, dest_unit)
        self._src = Address(src_network, src_node, src_unit)
        self._timeout = timeout
        self._sid = 0
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.settimeout(timeout)

    # -- lifecycle ---------------------------------------------------------
    def close(self) -> None:
        self._sock.close()

    def __enter__(self) -> "FinsUdpClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- low level ---------------------------------------------------------
    def _next_sid(self) -> int:
        self._sid = (self._sid + 1) & 0xFF
        return self._sid

    def _request(self, src_code: int, data: bytes) -> frame.Response:
        sid = self._next_sid()
        packet = frame.build_command(
            self._dest, self._src, sid, frame.MRC_MEMORY, src_code, data
        )
        self._sock.sendto(packet, self._addr)
        while True:
            try:
                reply, _ = self._sock.recvfrom(4096)
            except socket.timeout:
                raise FinsTimeoutError(
                    f"no response from {self._addr[0]}:{self._addr[1]} "
                    f"within {self._timeout}s"
                ) from None
            resp = frame.parse_response(reply)
            if resp.sid != sid:
                continue  # stale reply from an earlier timed-out request
            if (resp.mrc, resp.src) != (frame.MRC_MEMORY, src_code):
                raise FinsProtocolError("response command code does not match request")
            frame.check_end_code(resp)
            return resp

    # -- words -------------------------------------------------------------
    def read_words(self, area: str, address: int, count: int = 1) -> list[int]:
        """Read ``count`` 16-bit words (unsigned) starting at ``address``."""
        if count > MAX_WORDS:
            raise ValueError(f"count must be <= {MAX_WORDS}")
        spec = frame.memory_spec(area, address, 0, count, bit_access=False)
        resp = self._request(frame.SRC_READ, spec)
        if len(resp.data) != count * 2:
            raise FinsProtocolError(
                f"expected {count * 2} data bytes, got {len(resp.data)}"
            )
        return list(struct.unpack(f">{count}H", resp.data))

    def write_words(self, area: str, address: int, values: Sequence[int]) -> None:
        """Write 16-bit unsigned words starting at ``address``."""
        if not 1 <= len(values) <= MAX_WORDS:
            raise ValueError(f"number of words must be 1-{MAX_WORDS}")
        spec = frame.memory_spec(area, address, 0, len(values), bit_access=False)
        self._request(frame.SRC_WRITE, spec + struct.pack(f">{len(values)}H", *values))

    # -- bits --------------------------------------------------------------
    def read_bit(self, area: str, address: int, bit: int) -> bool:
        spec = frame.memory_spec(area, address, bit, 1, bit_access=True)
        resp = self._request(frame.SRC_READ, spec)
        if len(resp.data) != 1:
            raise FinsProtocolError(f"expected 1 data byte, got {len(resp.data)}")
        return bool(resp.data[0])

    def write_bit(self, area: str, address: int, bit: int, value: bool) -> None:
        spec = frame.memory_spec(area, address, bit, 1, bit_access=True)
        self._request(frame.SRC_WRITE, spec + bytes([1 if value else 0]))

    # -- signed / 32-bit helpers ------------------------------------------
    def read_int16(self, area: str, address: int) -> int:
        (v,) = struct.unpack(">h", struct.pack(">H", self.read_words(area, address, 1)[0]))
        return v

    def read_uint32(self, area: str, address: int) -> int:
        """Read two words as one 32-bit value (low word first, as Omron stores it)."""
        lo, hi = self.read_words(area, address, 2)
        return (hi << 16) | lo
