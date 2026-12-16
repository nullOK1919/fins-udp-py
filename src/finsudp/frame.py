"""FINS frame building and parsing (header + command + data)."""

from __future__ import annotations

import struct
from dataclasses import dataclass

from .errors import FinsEndCodeError, FinsProtocolError

HEADER_LEN = 10
ICF_COMMAND = 0x80  # command frame, response required
ICF_RESPONSE = 0xC0  # response frame
GCT = 0x02

MRC_MEMORY = 0x01
SRC_READ = 0x01
SRC_WRITE = 0x02

# (word-access code, bit-access code or None)
AREAS: dict[str, tuple[int, int | None]] = {
    "CIO": (0xB0, 0x30),
    "WR": (0xB1, 0x31),
    "HR": (0xB2, 0x32),
    "AR": (0xB3, 0x33),
    "DM": (0x82, 0x02),
}


@dataclass(frozen=True)
class Address:
    """Destination / source FINS address."""

    network: int = 0x00
    node: int = 0x00
    unit: int = 0x00


def build_command(
    dest: Address, src: Address, sid: int, mrc: int, src_code: int, data: bytes = b""
) -> bytes:
    header = bytes(
        [
            ICF_COMMAND,
            0x00,
            GCT,
            dest.network,
            dest.node,
            dest.unit,
            src.network,
            src.node,
            src.unit,
            sid & 0xFF,
        ]
    )
    return header + bytes([mrc, src_code]) + data


def memory_spec(area: str, address: int, bit: int, count: int, *, bit_access: bool) -> bytes:
    """Area code (1) + word address (2) + bit position (1) + item count (2)."""
    try:
        word_code, bit_code = AREAS[area.upper()]
    except KeyError:
        raise ValueError(f"unknown memory area: {area!r}") from None
    code = bit_code if bit_access else word_code
    if code is None:
        raise ValueError(f"area {area!r} has no bit access")
    if not 0 <= address <= 0xFFFF:
        raise ValueError("address out of range")
    if not 0 <= bit <= 15:
        raise ValueError("bit must be 0-15")
    if not 1 <= count <= 0xFFFF:
        raise ValueError("count out of range")
    return struct.pack(">BHBH", code, address, bit, count)


@dataclass(frozen=True)
class Response:
    sid: int
    mrc: int
    src: int
    end_main: int
    end_sub: int
    data: bytes


def parse_response(frame: bytes) -> Response:
    # header(10) + MRC/SRC(2) + end code(2)
    if len(frame) < HEADER_LEN + 4:
        raise FinsProtocolError(f"response too short: {len(frame)} bytes")
    if not frame[0] & 0x40:
        raise FinsProtocolError("frame is not a response (ICF bit 6 is 0)")
    sid = frame[9]
    mrc, src = frame[10], frame[11]
    end_main, end_sub = frame[12], frame[13]
    return Response(sid, mrc, src, end_main, end_sub, frame[14:])


def check_end_code(resp: Response) -> None:
    # Bit 7 of the main code marks a relay error; bit 6 of the sub code marks
    # a non-fatal condition on some commands. Anything non-zero is surfaced.
    if resp.end_main != 0 or resp.end_sub != 0:
        raise FinsEndCodeError(resp.end_main, resp.end_sub)
