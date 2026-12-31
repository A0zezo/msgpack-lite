"""Encode a realistic record, compare with JSON, and time both."""
import json
import random
import time

from mpack import decode, encode

record = {
    "id": 918273,
    "user": {"name": "ahmed", "active": True, "score": 4.75, "tags": ["ai", "data", "python"]},
    "events": [{"kind": "click", "at": 1767225600 + index, "weight": 0.1 * index} for index in range(20)],
    "payload": b"\x00\x01\x02binary",
}
blob = encode(record)
restored = decode(blob)
print(f"record encoded to {len(blob)} bytes, round trip equal: {restored == record}")
print(f"  json equivalent: {len(json.dumps(record, default=str).encode())} bytes")
print(f"  first bytes: {blob[:16].hex(' ')}")

rng = random.Random(0)
numbers = [rng.randrange(-1000, 1000) for _ in range(1000)]
integers = encode(numbers)
as_json = json.dumps(numbers).encode()
print()
print("1000 random integers")
print(f"  msgpack {len(integers)} bytes, json {len(as_json)} bytes, ratio {len(as_json) / len(integers):.2f}x")

records = [
    {"id": index, "name": f"user{index}", "score": rng.random(), "tags": ["a", "b"]}
    for index in range(20000)
]
start = time.perf_counter()
packed = encode(records)
pack_seconds = time.perf_counter() - start
start = time.perf_counter()
decoded = decode(packed)
unpack_seconds = time.perf_counter() - start
start = time.perf_counter()
text = json.dumps(records).encode()
json_seconds = time.perf_counter() - start
print()
print(f"20000 records: {len(packed)} bytes msgpack, {len(text)} bytes json")
print(f"  encode {pack_seconds:.3f} s, decode {unpack_seconds:.3f} s, json.dumps {json_seconds:.3f} s")
print(f"  round trip equal: {decoded == records}")
