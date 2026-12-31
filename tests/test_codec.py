import math
import random

import pytest

from mpack import DecodeError, decode, encode


def test_small_encodings_are_the_documented_bytes():
    assert encode(1) == b"\x01"
    assert encode(-1) == b"\xff"
    assert encode(None) == b"\xc0"
    assert encode(True) == b"\xc3"
    assert encode(False) == b"\xc2"
    assert encode("a") == b"\xa1a"
    assert encode([1, 2]) == b"\x92\x01\x02"
    assert encode({"a": 1}) == b"\x81\xa1a\x01"


def test_integer_boundaries():
    for value in (0, 127, 128, 255, 256, 65535, 65536, 2 ** 32 - 1, 2 ** 32, 2 ** 63 - 1):
        assert decode(encode(value)) == value
    for value in (-1, -32, -33, -128, -129, -32768, -32769, -2 ** 31, -2 ** 31 - 1, -2 ** 63):
        assert decode(encode(value)) == value
    with pytest.raises(ValueError):
        encode(2 ** 64)


def test_round_trip_nested_structures():
    payload = {
        "name": "ahmed",
        "scores": [1, 2.5, -3, None, True],
        "nested": {"a": [{"b": b"bytes"}]},
        "empty": [],
    }
    assert decode(encode(payload)) == payload


def test_round_trip_random_values():
    rng = random.Random(0)
    for _ in range(200):
        value = rng.choice([rng.randrange(-1000, 1000), rng.random(), "x" * rng.randrange(0, 40), None, True])
        assert decode(encode(value)) == value


def test_long_strings_use_the_wide_forms():
    assert encode("x" * 31)[0] == 0xBF          # fixstr holds up to 31 bytes
    assert encode("x" * 200)[0] == 0xD9         # str8, one length byte
    assert encode("x" * 300)[0] == 0xDA         # str16, two length bytes
    assert encode("x" * 70000)[0] == 0xDB       # str32, four length bytes
    for text in ("x" * 31, "x" * 200, "x" * 300, "x" * 70000):
        assert decode(encode(text)) == text


def test_float_precision():
    for value in (0.0, -0.0, 1 / 3, math.pi, 1e300, -1e-300):
        assert decode(encode(value)) == value


def test_errors():
    with pytest.raises(TypeError):
        encode(object())
    with pytest.raises(TypeError):
        decode("string")
    with pytest.raises(DecodeError):
        decode(b"\x92\x01")
    with pytest.raises(DecodeError):
        decode(b"\x01\x02")
    with pytest.raises(DecodeError):
        decode(b"\xd4")
    with pytest.raises(DecodeError):
        decode(b"\xc1")
