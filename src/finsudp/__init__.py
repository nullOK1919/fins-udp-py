"""finsudp - a small, dependency-free FINS/UDP client for Omron PLCs."""

from .client import DEFAULT_PORT, FinsUdpClient
from .errors import (
    FinsEndCodeError,
    FinsError,
    FinsProtocolError,
    FinsTimeoutError,
)

__all__ = [
    "DEFAULT_PORT",
    "FinsUdpClient",
    "FinsError",
    "FinsEndCodeError",
    "FinsProtocolError",
    "FinsTimeoutError",
]
__version__ = "0.1.0"
