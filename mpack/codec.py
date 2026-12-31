"""A MessagePack encoder and decoder for the common types, written against the format spec.

Every value starts with a byte that says what follows: fixint, fixstr, fixarray and fixmap pack small
values into that byte, and the larger forms follow it with a length. The decoder returns the value and the
offset just past it, so nested containers can be read in one pass without slicing the buffer. Unsigned and
signed integers are written in the smallest form that fits, which is what makes the size comparison with
JSON interesting.
"""
from __future__ import annotations

import struct


class DecodeError(ValueError):
    pass


def _pack_integer(value: int) -> bytes:
    if 0 <= value <= 0x7F:
        return bytes([value])
    if -32 <= value < 0:
        return struct.pack(">b", value)
    if 0 <= value <= 0xFF:
        return b"\xcc" + struct.pack(">B", value)
    if 0 <= value <= 0xFFFF:
        return b"\xcd" + struct.pack(">H", value)
    if 0 <= value <= 0xFFFFFFFF:
        return b"\xce" + struct.pack(">I", value)
    if 0 <= value <= 0xFFFFFFFFFFFFFFFF:
        return b"\xcf" + struct.pack(">Q", value)
    if -0x80 <= value < 0:
        return b"\xd0" + struct.pack(">b", value)
    if -0x8000 <= value < 0:
        return b"\xd1" + struct.pack(">h", value)
    if -0x80000000 <= value < 0:
        return b"\xd2" + struct.pack(">i", value)
    if -0x8000000000000000 <= value < 0:
        return b"\xd3" + struct.pack(">q", value)
    raise ValueError(f"integer {value} does not fit in 64 bits")


def _pack_length(fix_prefix, fix_limit, marker8, marker16, marker32, length: int) -> bytes:
    """The header for a string, array or map, in the smallest form that fits the length."""
    if length <= fix_limit:
        return bytes([fix_prefix | length])
    if marker8 is not None and length <= 0xFF:
        return bytes([marker8, length])
    if length <= 0xFFFF:
        return bytes([marker16]) + struct.pack(">H", length)
    if length <= 0xFFFFFFFF:
        return bytes([marker32]) + struct.pack(">I", length)
    raise ValueError("value is too long for this format")


def encode(value) -> bytes:
    if value is None:
        return b"\xc0"
    if value is True:
        return b"\xc3"
    if value is False:
        return b"\xc2"
    if isinstance(value, int):
        return _pack_integer(value)
    if isinstance(value, float):
        return b"\xcb" + struct.pack(">d", value)
    if isinstance(value, str):
        payload = value.encode("utf-8")
        return _pack_length(0xA0, 31, 0xD9, 0xDA, 0xDB, len(payload)) + payload
    if isinstance(value, (bytes, bytearray)):
        payload = bytes(value)
        if len(payload) <= 0xFF:
            return b"\xc4" + struct.pack(">B", len(payload)) + payload
        if len(payload) <= 0xFFFF:
            return b"\xc5" + struct.pack(">H", len(payload)) + payload
        return b"\xc6" + struct.pack(">I", len(payload)) + payload
    if isinstance(value, (list, tuple)):
        head = _pack_length(0x90, 15, None, 0xDC, 0xDD, len(value))
        return head + b"".join(encode(item) for item in value)
    if isinstance(value, dict):
        head = _pack_length(0x80, 15, None, 0xDE, 0xDF, len(value))
        body = bytearray()
        for key, item in value.items():
            body.extend(encode(key))
            body.extend(encode(item))
        return head + bytes(body)
    raise TypeError(f"cannot encode {type(value).__name__}")


def _need(data: bytes, offset: int, count: int):
    if offset + count > len(data):
        raise DecodeError("buffer ended in the middle of a value")


def _read(data: bytes, offset: int):
    _need(data, offset, 1)
    marker = data[offset]
    offset += 1
    if marker <= 0x7F:
        return marker, offset
    if marker >= 0xE0:
        return marker - 0x100, offset
    if 0xA0 <= marker <= 0xBF:
        length = marker & 0x1F
        _need(data, offset, length)
        return data[offset:offset + length].decode("utf-8"), offset + length
    if 0x90 <= marker <= 0x9F:
        return _read_array(data, offset, marker & 0x0F)
    if 0x80 <= marker <= 0x8F:
        return _read_map(data, offset, marker & 0x0F)
    if marker == 0xC0:
        return None, offset
    if marker == 0xC2:
        return False, offset
    if marker == 0xC3:
        return True, offset
    if marker == 0xC4:
        _need(data, offset, 1)
        length = data[offset]
        offset += 1
        _need(data, offset, length)
        return bytes(data[offset:offset + length]), offset + length
    if marker == 0xC5:
        _need(data, offset, 2)
        length = struct.unpack(">H", data[offset:offset + 2])[0]
        offset += 2
        _need(data, offset, length)
        return bytes(data[offset:offset + length]), offset + length
    if marker == 0xCB:
        _need(data, offset, 8)
        return struct.unpack(">d", data[offset:offset + 8])[0], offset + 8
    if marker == 0xCC:
        _need(data, offset, 1)
        return data[offset], offset + 1
    if marker == 0xCD:
        _need(data, offset, 2)
        return struct.unpack(">H", data[offset:offset + 2])[0], offset + 2
    if marker == 0xCE:
        _need(data, offset, 4)
        return struct.unpack(">I", data[offset:offset + 4])[0], offset + 4
    if marker == 0xCF:
        _need(data, offset, 8)
        return struct.unpack(">Q", data[offset:offset + 8])[0], offset + 8
    if marker == 0xD0:
        _need(data, offset, 1)
        return struct.unpack(">b", data[offset:offset + 1])[0], offset + 1
    if marker == 0xD1:
        _need(data, offset, 2)
        return struct.unpack(">h", data[offset:offset + 2])[0], offset + 2
    if marker == 0xD2:
        _need(data, offset, 4)
        return struct.unpack(">i", data[offset:offset + 4])[0], offset + 4
    if marker == 0xD3:
        _need(data, offset, 8)
        return struct.unpack(">q", data[offset:offset + 8])[0], offset + 8
    if marker == 0xD9:
        _need(data, offset, 1)
        length = data[offset]
        offset += 1
        _need(data, offset, length)
        return data[offset:offset + length].decode("utf-8"), offset + length
    if marker == 0xDA:
        _need(data, offset, 2)
        length = struct.unpack(">H", data[offset:offset + 2])[0]
        offset += 2
        _need(data, offset, length)
        return data[offset:offset + length].decode("utf-8"), offset + length
    if marker == 0xDB:
        _need(data, offset, 4)
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        offset += 4
        _need(data, offset, length)
        return data[offset:offset + length].decode("utf-8"), offset + length
    if marker == 0xDC:
        _need(data, offset, 2)
        return _read_array(data, offset + 2, struct.unpack(">H", data[offset:offset + 2])[0])
    if marker == 0xDD:
        _need(data, offset, 4)
        return _read_array(data, offset + 4, struct.unpack(">I", data[offset:offset + 4])[0])
    if marker == 0xDE:
        _need(data, offset, 2)
        return _read_map(data, offset + 2, struct.unpack(">H", data[offset:offset + 2])[0])
    if marker == 0xDF:
        _need(data, offset, 4)
        return _read_map(data, offset + 4, struct.unpack(">I", data[offset:offset + 4])[0])
    raise DecodeError(f"marker 0x{marker:02x} is not supported")


def _read_array(data, offset, count):
    items = []
    for _ in range(count):
        item, offset = _read(data, offset)
        items.append(item)
    return items, offset


def _read_map(data, offset, count):
    result = {}
    for _ in range(count):
        key, offset = _read(data, offset)
        value, offset = _read(data, offset)
        result[key] = value
    return result, offset


def decode(data: bytes):
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("decode takes bytes")
    payload = bytes(data)
    value, offset = _read(payload, 0)
    if offset != len(payload):
        raise DecodeError(f"{len(payload) - offset} trailing bytes after the value")
    return value
