"""One small house, written in the three formats people share buildings in, straight from the formats' descriptions. For test_scene.py and feature_reel_3.py."""
import gzip
import struct

import numpy as np

from mineimator.world_map import Land, state


def house():
    land = Land.blank(0, 0, 7, 6)

    def put(x, h, z, text):
        land.b[64 + h - land.y0, z, x] = land.id(state(text))
    for x in range(7):
        for z in range(6):
            wall, corner = x in (0, 6) or z in (0, 5), x in (0, 6) and z in (0, 5)
            put(x, 0, z, "cobblestone"), put(x, 4, z, "spruce_planks")
            for h in (1, 2, 3):
                if corner or wall:
                    put(x, h, z, "oak_log" if corner else "glass" if h == 2 and x in (0, 6) else "bricks")
    for h, half in ((1, "lower"), (2, "upper")):
        put(3, h, 5, f"oak_door[facing=south,half={half}]")
    for x in range(1, 6):
        for z, facing in ((1, "south"), (4, "north")):
            put(x, 5, z, f"dark_oak_stairs[facing={facing}]")
    return land


def _tag(v):
    """(type number, bytes) of one NBT value; numpy's int16 and uint8 arrays become a short and a byte array."""
    if isinstance(v, np.int16):
        return 2, struct.pack(">h", v)
    if isinstance(v, int):
        return 3, struct.pack(">i", v)
    if isinstance(v, np.ndarray):
        return (7, struct.pack(">i", len(v)) + v.tobytes()) if v.dtype == np.uint8 else (12, struct.pack(">i", len(v)) + v.astype(">i8").tobytes())
    if isinstance(v, str):
        return 8, struct.pack(">H", len(v.encode())) + v.encode()
    if isinstance(v, list):
        k = [_tag(x) for x in v]
        return 9, struct.pack(">bi", k[0][0] if k else 10, len(k)) + b"".join(x[1] for x in k)
    return 10, b"".join(bytes([_tag(x)[0]]) + struct.pack(">H", len(n.encode())) + n.encode() + _tag(x)[1] for n, x in v.items()) + b"\0"


def _varint(n):
    out = []
    while n > 127:
        out.append(n & 127 | 128)
        n >>= 7
    return [*out, n]


def write(land, folder):
    """house.nbt, house.schem and house.litematic in `folder`; returns their paths."""
    h, l, w = 6, 6, 7
    v = land.b[64 - land.y0:64 - land.y0 + h, :l, :w]
    words = [s["Name"] + ("[" + ",".join(f"{k}={x}" for k, x in s["Properties"].items()) + "]" if "Properties" in s else "") for s in land.states]
    high = lambda i: i + 200 if i == 3 else i  # one number above 127, to test numbers of two bytes
    bits = max(2, (len(words) - 1).bit_length())
    big = sum(int(n) << i * bits for i, n in enumerate(v.ravel()))
    longs = np.array([big >> 64 * i & 2 ** 64 - 1 for i in range(-(-v.size * bits // 64))], "u8").view("i8")
    files = {
        "house.nbt": {"DataVersion": 4671, "size": [w, h, l], "palette": land.states, "blocks": [{"pos": [int(x), int(y), int(z)], "state": int(v[y, z, x])} for y, z, x in zip(*np.nonzero(v))]},
        "house.schem": {"Schematic": {"Version": 3, "Width": np.int16(w), "Height": np.int16(h), "Length": np.int16(l), "Blocks": {
            "Palette": {n: high(i) for i, n in enumerate(words)}, "Data": np.array([b for n in v.ravel().tolist() for b in _varint(high(n))], "u1")}}},
        "house.litematic": {"Regions": {"house": {"Size": {"x": -w, "y": h, "z": l}, "Position": {"x": 5, "y": 0, "z": 0}, "BlockStatePalette": land.states, "BlockStates": longs}}}}
    for name, d in files.items():
        (folder / name).write_bytes(gzip.compress(b"\x0a\0\0" + _tag(d)[1], mtime=0))
    return [folder / n for n in files]
