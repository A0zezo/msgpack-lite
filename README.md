# msgpack-lite

A MessagePack encoder and decoder for the common types, written against the format: nil, booleans, integers
in every width, float64, strings, binary, arrays and maps. Every value starts with a byte that says what
follows; the small forms pack the length into that byte and the large forms follow it with a length field.
Integers are written in the smallest form that fits, which is what makes the size comparison with JSON
interesting.

## Layout

```
mpack/codec.py        encode, decode, and the marker dispatch for every supported type
tests/test_codec.py   the documented bytes for small values, integer boundaries, nesting, wide strings, errors
demo.py               a realistic record, 1000 integers, and 20000 records against JSON
```

## Run it

```
python3 -m pytest -q
python3 demo.py
```

## Real output

```
record encoded to 819 bytes, round trip equal: True
  json equivalent: 1303 bytes
  first bytes: 84 a2 69 64 ce 00 0e 03 01 a4 75 73 65 72 84 a4

1000 random integers
  msgpack 2746 bytes, json 5388 bytes, ratio 1.96x

20000 records: 928509 bytes msgpack, 1683188 bytes json
  encode 0.096 s, decode 0.110 s, json.dumps 0.025 s
  round trip equal: True
```

Tests:

```
.......                                                                  [100%]
7 passed in 0.01s
```

## What the numbers say

- A nested record with binary payload encodes to 819 bytes against 1303 for the JSON equivalent, and the
  round trip returns an equal object.
- 1000 random integers take 2746 bytes against 5388 for JSON, 1.96x smaller, because small integers are one
  byte each and JSON writes them as text.
- 20000 records: 928509 bytes against 1683188, and encoding takes 0.096 s against 0.025 s for
  `json.dumps`. MessagePack is smaller here but not faster in pure Python, which is worth saying: the C
  implementation is what makes msgpack fast in production, not the format.
- The tests pin the exact bytes for small values (`1` is `01`, `-1` is `ff`, `"a"` is `a1 61`, `[1,2]` is
  `92 01 02`) and the boundary where each integer width starts.

## Limits

- Not the whole format: no ext types, no timestamps, no float32, no bin32 on the encode side, and maps with
  duplicate keys silently keep the last one.
- Integers are limited to 64 bits; larger Python ints raise rather than falling back to a big-int
  representation.
- `decode` rejects trailing bytes, which is the strict choice: a stream of concatenated messages needs the
  offset-returning internal reader instead.
- Decoding builds plain dicts and lists, so a hostile payload of nested arrays can exhaust memory; there is
  no depth limit.
- One bug worth naming: the first version wrote two-byte length prefixes under the one-byte str8 marker, so
  every string longer than 31 characters decoded as trailing bytes. `test_round_trip_random_values` caught
  it, and each width now has its own marker.
