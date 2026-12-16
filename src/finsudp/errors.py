"""Exceptions raised by finsudp."""

# Main response code (first byte of the FINS end code) -> short description.
_MAIN_CODE_TEXT = {
    0x00: "normal completion",
    0x01: "local node error",
    0x02: "destination node error",
    0x03: "communications controller error",
    0x04: "not executable (service unsupported)",
    0x05: "routing error",
    0x10: "command format error",
    0x11: "parameter error",
    0x20: "read not possible",
    0x21: "write not possible",
    0x22: "not executable in current mode",
    0x23: "no such device",
    0x24: "cannot start/stop",
    0x25: "unit error",
    0x26: "command error",
    0x30: "access right error",
    0x40: "abort",
}


class FinsError(Exception):
    """Base class for all finsudp errors."""


class FinsTimeoutError(FinsError):
    """No response arrived within the timeout."""


class FinsProtocolError(FinsError):
    """The response frame was malformed or did not match the request."""


class FinsEndCodeError(FinsError):
    """The PLC answered with a non-zero end code."""

    def __init__(self, main: int, sub: int):
        self.main = main
        self.sub = sub
        text = _MAIN_CODE_TEXT.get(main & 0x7F, "unknown error")
        super().__init__(f"FINS end code {main:02X}{sub:02X}: {text}")
