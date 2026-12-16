import pytest

from finsudp import (
    FinsEndCodeError,
    FinsTimeoutError,
    FinsUdpClient,
)
from fake_plc import FakePlc


@pytest.fixture
def plc():
    p = FakePlc().start()
    yield p
    p.stop()


@pytest.fixture
def client(plc):
    with FinsUdpClient("127.0.0.1", plc.port, dest_node=10, src_node=5, timeout=0.5) as c:
        yield c


def test_command_frame_layout(plc, client):
    client.read_words("DM", 100, 3)
    r = plc.last_request
    # ICF RSV GCT DNA DA1 DA2 SNA SA1 SA2 SID MRC SRC
    assert r[:3] == bytes([0x80, 0x00, 0x02])
    assert (r[4], r[7]) == (10, 5)  # DA1 / SA1
    assert r[10:12] == bytes([0x01, 0x01])  # memory area read
    assert r[12:] == bytes([0x82, 0x00, 0x64, 0x00, 0x00, 0x03])  # DM, 100, bit 0, 3 words


def test_write_then_read_words(client):
    client.write_words("DM", 200, [1, 2, 65535])
    assert client.read_words("DM", 200, 3) == [1, 2, 65535]


def test_bits(client):
    client.write_bit("CIO", 5, 3, True)
    assert client.read_bit("CIO", 5, 3) is True
    assert client.read_bit("CIO", 5, 4) is False
    assert client.read_words("CIO", 5, 1) == [0b1000]
    client.write_bit("CIO", 5, 3, False)
    assert client.read_bit("CIO", 5, 3) is False


def test_helpers(client):
    client.write_words("DM", 0, [0xFFFE, 0x0001])
    assert client.read_int16("DM", 0) == -2
    assert client.read_uint32("DM", 0) == 0x0001FFFE


def test_end_code_error(plc, client):
    plc.fail_with = (0x11, 0x01)
    with pytest.raises(FinsEndCodeError) as e:
        client.read_words("DM", 0, 1)
    assert (e.value.main, e.value.sub) == (0x11, 0x01)
    assert "parameter error" in str(e.value)


def test_timeout(plc, client):
    plc.silent = True
    with pytest.raises(FinsTimeoutError):
        client.read_words("DM", 0, 1)


def test_validation(client):
    with pytest.raises(ValueError):
        client.read_words("XX", 0, 1)
    with pytest.raises(ValueError):
        client.read_words("DM", 0, 1000)
    with pytest.raises(ValueError):
        client.read_bit("DM", 0, 16)
