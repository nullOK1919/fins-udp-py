# finsudp

A small, dependency-free **FINS/UDP client for Omron PLCs**, written in pure Python (3.9+).

- Read / write words (DM, CIO, WR, HR, AR)
- Read / write single bits
- Clear errors: timeout, protocol error, and PLC end codes
- No third-party dependencies

## Install

```bash
pip install git+https://github.com/nullOK1919/fins-udp-py
```

## Usage

```python
from finsudp import FinsUdpClient

with FinsUdpClient("192.168.0.10", dest_node=10, src_node=5) as plc:
    print(plc.read_words("DM", 100, 3))      # [12, 0, 345]
    plc.write_words("DM", 200, [1, 2, 3])
    print(plc.read_bit("CIO", 5, 3))         # True / False
    plc.write_bit("WR", 0, 1, True)
```

`dest_node` is the PLC's FINS node number (usually the last octet of its IP address)
and `src_node` is the node number of the computer.

## Errors

| Exception | Meaning |
|---|---|
| `FinsTimeoutError` | no response within `timeout` |
| `FinsEndCodeError` | the PLC returned a non-zero end code (`.main` / `.sub`) |
| `FinsProtocolError` | the response was malformed |

## Status

Implemented: memory area read (`01 01`) and write (`01 02`), word and bit access.
The test suite runs against an in-process simulator (`tests/fake_plc.py`) that checks
the frame layout. Word and bit reads have also been confirmed against a real Omron CJ2M (CPU32) over FINS/UDP; write access and other PLC models are untested.
Use at your own risk on real equipment, and read before you write.

## Development

```bash
pip install -e . pytest
pytest
```

## License

MIT
