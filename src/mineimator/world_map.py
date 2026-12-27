"""Look at a Minecraft Java world from above, to choose a place for a scene.

python -m mineimator.world_map <region folder> map.png            every finished chunk, north up, a grid line every 100 blocks
python -m mineimator.world_map <region folder> map.png x z size   a square with its middle at x, z
python -m mineimator.world_map convert <region folder> <new folder> x0 z0 x1 z1
    copies that part in the 1.21 layout. Needed for worlds from Minecraft 26.3 and up: they crash Mine-imator 2.0.2 (build 1.0.14).
"""
import gzip
import json
import math
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

from .config import DATA

COLORS = dict(water="3F76E4", grass_block="7FB238", sand="F7E9A3", sandstone="E5D9A0", stone="8A8A8A", gravel="9C9490", dirt="976D4D", snow="FFFFFF", ice="A0A0FF", lava="FF5000",
              short_grass="86BD45", tall_grass="86BD45", oak_leaves="3E7A1E", birch_leaves="5F8F3F", spruce_leaves="2F5A35", leaves="33691E", log="6B4F2A", planks="B8945F", path="B59A5B",
              poppy="E03030", dandelion="FFE030", tulip="F08050", allium="B878E0", azure="E8E8F0", cornflower="4060E0", oxeye="F0F0F0", lily="F0F0F0", flower="F0A0D0")


# every block's normal settings (upright log, lower half...), from `java -DbundlerMainClass=net.minecraft.data.Main -jar server.jar --reports`
DEFAULTS = json.loads((DATA / "mc_defaults.json").read_text())


def nbt(b):
    p = 0

    def rd(f):
        nonlocal p
        v = struct.unpack_from(">" + f, b, p)[0]
        p += struct.calcsize(f)
        return v

    def text():
        nonlocal p
        n = rd("H")
        p += n
        return b[p - n:p].decode("utf-8", "replace")

    def val(t):
        nonlocal p
        if t <= 6:
            return rd(" bhiqfd"[t])
        if t == 8:
            return text()
        if t == 9:
            k, n = rd("b"), rd("i")
            return [val(k) for _ in range(n)]
        if t == 10:
            d = {}
            while k := rd("b"):
                name = text()
                d[name] = val(k)
            return d
        v = np.frombuffer(b, {7: "i1", 11: ">i4", 12: ">i8"}[t], rd("i"), p)
        p += v.nbytes
        return v
    rd("b"), text()
    return val(10)


def block(e):
    """A palette entry as 1.21 writes it. 26.3 has plain names, names under an empty key, or id + properties, and leaves out normal settings."""
    name = e if isinstance(e, str) else next(e[k] for k in ("", "Name", "id") if k in e)
    props = {**DEFAULTS.get(name, {}), **({} if isinstance(e, str) else e.get("Properties") or e.get("properties") or {})}
    return {"Name": name, **({"Properties": props} if props else {})}


def state(text):
    """"oak_stairs[facing=east]" as a palette entry, with the settings that are not named at their normal value."""
    name, _, props = text.removeprefix("minecraft:").rstrip("]").partition("[")
    if "minecraft:" + name not in DEFAULTS and props:
        raise ValueError(f"{name} has no settings")
    return block({"Name": "minecraft:" + name, "Properties": dict(p.split("=") for p in props.split(",") if p)})


def _entry(text):
    """Like state(), but a mod's block may have settings nobody knows here."""
    name, _, props = text.rstrip("]").partition("[")
    return {"Name": name, **({"Properties": dict(p.split("=") for p in props.split(",") if p)} if props else {})}


def pack(v):
    """The other way round from nbt(): int is 32-bit, np.int8 a byte, an array a list of longs."""
    def kind(v):
        return 1 if isinstance(v, np.int8) else 3 if isinstance(v, int) else 8 if isinstance(v, str) else 9 if isinstance(v, list) else 10 if isinstance(v, dict) else 12

    def text(s):
        return struct.pack(">H", len(s.encode())) + s.encode()

    def body(v):
        k = kind(v)
        if k == 1:
            return struct.pack(">b", v)
        if k == 3:
            return struct.pack(">i", v)
        if k == 8:
            return text(v)
        if k == 9:
            return struct.pack(">bi", kind(v[0]) if v else 10, len(v)) + b"".join(map(body, v))
        if k == 10:
            return b"".join(bytes([kind(x)]) + text(n) + body(x) for n, x in v.items()) + b"\0"
        return struct.pack(">i", len(v)) + v.astype(">i8").tobytes()
    return b"\x0a\0\0" + body(v)


def write(folder, made):
    """Region files from (x, z, chunk) in blocks. A chunk needs DataVersion, xPos, zPos, yPos, Status and sections."""
    Path(folder).mkdir(parents=True, exist_ok=True)
    files = {}
    for x, z, c in made:
        files.setdefault((x >> 9, z >> 9), []).append(((z >> 4 & 31) * 32 + (x >> 4 & 31), zlib.compress(pack(c))))
    for (rx, rz), items in files.items():
        head, data = bytearray(8192), bytearray()
        for i, raw in items:
            n = math.ceil((len(raw) + 5) / 4096)
            head[i * 4:i * 4 + 4] = (2 + len(data) // 4096).to_bytes(3, "big") + bytes([n])
            data += (struct.pack(">IB", len(raw) + 1, 2) + raw).ljust(n * 4096, b"\0")
        (Path(folder) / f"r.{rx}.{rz}.mca").write_bytes(head + data)


def old(c):
    secs = [{"Y": np.int8(s["Y"]), "block_states": {**s["block_states"], "palette": [block(e) for e in s["block_states"]["palette"]]}} for s in c["sections"] if "block_states" in s]
    return {"DataVersion": 4671, "xPos": c["xPos"], "zPos": c["zPos"], "yPos": c["yPos"], "Status": c["Status"], "Heightmaps": c["Heightmaps"], "sections": secs, "block_entities": []}


def convert(src, dst, *box):
    write(dst, ((x, z, old(c)) for x, z, c in chunks(src, tuple(map(int, box)))))
    # self-check: the copy must hold the same blocks
    for (x, z, a), (u, v, b) in zip(chunks(src, tuple(map(int, box))), chunks(dst), strict=True):
        assert (x, z) == (u, v) and (top(a)[1] == top(b)[1]).all() and (top(a)[0] == top(b)[0]).all()


class Land:
    """All blocks of a converted region folder as numbers, so the ground can be reshaped. self.b is [y][z][x] from self.x0, self.y0, self.z0."""
    TREE = ("_log", "_leaves", "_wood", "bee_nest", "vine", "mushroom_block", "mushroom_stem", "cocoa")
    SOLID = ("grass_block", "dirt", "stone", "andesite", "diorite", "granite", "gravel", "sand", "clay", "podzol", "mud", "moss_block", "_ore", "tuff", "deepslate", "calcite", "snow_block", "terracotta", "bedrock", "ice")

    def __init__(self, folder):
        self.chunks = [(x, z, old(c)) for x, z, c in (chunks(folder) if isinstance(folder, (str, Path)) else folder)]
        self.x0, self.z0, self.y0 = min(c[0] for c in self.chunks), min(c[1] for c in self.chunks), -64
        w, d = max(c[0] for c in self.chunks) + 16 - self.x0, max(c[1] for c in self.chunks) + 16 - self.z0
        self.states, self.ids = [{"Name": "minecraft:air"}], {"minecraft:air": 0}
        self.b = np.zeros((384, d, w), "u2")
        for x, z, c in self.chunks:
            for s in c["sections"]:
                bs, y = s["block_states"], (int(s["Y"]) + 4) * 16
                pal = np.array([self.id(e) for e in bs["palette"]], "u2")
                if 0 <= y < 384:
                    idx = unpack(bs["data"], max(4, (len(pal) - 1).bit_length()), 4096) if "data" in bs else np.zeros(4096, int)
                    self.b[y:y + 16, z - self.z0:z - self.z0 + 16, x - self.x0:x - self.x0 + 16] = pal[idx].reshape(16, 16, 16)

    @classmethod
    def blank(cls, x0, z0, x1, z1):
        """Empty land, to build on from nothing; the borders go out to whole chunks."""
        return cls([(x, z, {"xPos": x >> 4, "zPos": z >> 4, "yPos": -4, "Status": "minecraft:full", "Heightmaps": {}, "sections": []})
                    for z in range(z0 & -16, z1, 16) for x in range(x0 & -16, x1, 16)])

    @classmethod
    def flat(cls, x0, z0, x1, z1, top=63):
        """A meadow for when there is no real world to copy: stone, three layers of dirt, and grass whose top block is at height `top`."""
        land = cls.blank(x0, z0, x1, z1)
        for low, high, name in ((-64, top - 4, "stone"), (top - 3, top - 1, "dirt"), (top, top, "grass_block")):
            land.b[low - land.y0:high + 1 - land.y0] = land.id(state(name))
        return land

    @classmethod
    def file(cls, path):
        """A building saved as .nbt (structure block), .schem (WorldEdit, Axiom) or .litematic (Litematica), with its lowest corner on block 0, 64, 0. Of a .litematic all parts are taken."""
        raw = Path(path).read_bytes()
        d = nbt(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        d = d.get("Schematic", d)
        parts = []  # (corner, size x y z, palette, numbers in the order y z x)
        if "blocks" in d and "size" in d:
            w, h, l = d["size"]
            v = np.zeros((h, l, w), int)
            pal = [{"Name": "minecraft:air"}, *(d["palette"] if "palette" in d else d["palettes"][0])]
            for b in d["blocks"]:
                x, y, z = b["pos"]
                v[y, z, x] = b["state"] + 1
            parts.append(((0, 0, 0), (w, h, l), pal, v.ravel()))
        elif "Regions" in d:
            for r in d["Regions"].values():
                size, at = ([r[k][a] for a in "xyz"] for k in ("Size", "Position"))
                corner = [p + min(0, s + 1) for p, s in zip(at, size)]
                size = [abs(s) for s in size]
                pal, n = r["BlockStatePalette"], size[0] * size[1] * size[2]
                bits = max(2, (len(pal) - 1).bit_length())  # here a number may lie across two longs
                stream = np.unpackbits(r["BlockStates"].astype("<i8").view("u1"), bitorder="little")[:n * bits].reshape(n, bits)
                parts.append((corner, size, pal, stream @ (1 << np.arange(bits))))
        elif "Width" in d:
            box = d.get("Blocks", d)
            data, v, now, shift = box.get("Data", box.get("BlockData")).view("u1").tolist(), [], 0, 0
            for b in data:  # varints: 7 bits at a time
                now |= (b & 127) << shift
                shift += 7
                if b < 128:
                    v.append(now)
                    now = shift = 0
            names = {i: k for k, i in box["Palette"].items()}
            pal = [_entry(names.get(i, "minecraft:air")) for i in range(max(names) + 1)]
            parts.append(((0, 0, 0), [d[k] & 0xFFFF for k in ("Width", "Height", "Length")], pal, np.array(v)))
        else:
            raise ValueError(f"{path} is not a building file this can read (.nbt, .schem, .litematic)")
        low = [min(p[0][i] for p in parts) for i in range(3)]
        high = [max(p[0][i] + p[1][i] for p in parts) for i in range(3)]
        if high[1] - low[1] > 256:
            raise ValueError("higher than 256 blocks")
        land = cls.blank(0, 0, high[0] - low[0], high[2] - low[2])
        land.size = tuple(h - l for h, l in zip(high, low))
        for corner, (w, h, l), pal, v in parts:
            x, y, z = (c - o for c, o in zip(corner, low))
            ids = np.array([land.id(block(e)) if block(e)["Name"] not in ("minecraft:structure_void", "minecraft:jigsaw") else 0 for e in pal], "u2")[v].reshape(h, l, w)
            spot = land.b[64 - land.y0 + y:64 - land.y0 + y + h, z:z + l, x:x + w]
            spot[ids != 0] = ids[ids != 0]
        return land

    def id(self, state):
        key = state["Name"] + "".join(f",{k}={v}" for k, v in sorted(state.get("Properties", {}).items()))
        if key not in self.ids:
            self.ids[key] = len(self.states)
            self.states.append(state)
        return self.ids[key]

    def like(self, *words):
        """For every block: does its name end with one of the words?"""
        return np.array([s["Name"].endswith(words) for s in self.states])[self.b]

    def swap(self, **blocks):
        """Another block in place of one Mine-imator does not know: land.swap(**{"mod:marble": "quartz_block", "mod:rope": "air"}). Returns how many."""
        n = 0
        for i, s in enumerate(list(self.states)):
            if new := blocks.get(s["Name"]) or blocks.get(s["Name"].removeprefix("minecraft:")):
                here = self.b == i
                n += int(here.sum())
                self.b[here] = 0 if new == "air" else self.id(state(new))
        return n

    def ground(self):
        """Height of the soil or rock in every column, below plants, trees and water."""
        return self.y0 + 383 - self.like(*self.SOLID)[::-1].argmax(0)

    def plan(self, spot, half, turn, blend):
        """How far each column is outside a (turned) rectangle, as 0..1 over `blend` blocks."""
        z, x = np.mgrid[:self.b.shape[1], :self.b.shape[2]]
        x, z, t = x + self.x0 + .5 - spot[0], z + self.z0 + .5 - spot[1], math.radians(-turn)
        u, v = np.abs(x * math.cos(t) - z * math.sin(t)), np.abs(x * math.sin(t) + z * math.cos(t))
        return np.clip(np.hypot(np.maximum(u - half[0], 0), np.maximum(v - half[1], 0)) / blend, 0, 1)

    def level(self, spot, half, turn=0, blend=20, clear=(0, 0)):
        """Make a flat place at spot (x, z), `half` = half its width and depth, and let it run out into the land over `blend` blocks.

        Only soil moves: changed columns get grass and dirt, so no stone shows. Trees standing there go, with their leaves. `clear` is
        the half size of the part that must be free of plants (the built floor). Returns the height of the flat ground's top block.
        """
        g, d = self.ground(), self.plan(spot, half, turn, blend)
        h = int(np.median(g[d == 0]))
        new = np.rint(h + (g - h) * (d * d * (3 - 2 * d))).astype(int)
        low = np.min([np.roll(new, s, a) for s, a in ((1, 0), (-1, 0), (1, 1), (-1, 1))], 0)
        tree, plant = self.like(*self.TREE), ~self.like(*self.SOLID, *self.TREE, "air", "water", "lava")
        bare, grass, dirt = self.plan(spot, clear, turn, 1) < 1, self.id({"Name": "minecraft:grass_block", "Properties": {"snowy": "false"}}), self.id({"Name": "minecraft:dirt"})
        for z, x in zip(*np.where((d < 1) & ((new != g) | bare | (d == 0)))):
            col, a, n = self.b[:, z, x], g[z, x] - self.y0, new[z, x] - self.y0
            top = [col[y] for y in (a + 1, a + 2) if plant[y, z, x] and not bare[z, x]]
            col[min(a, n) + 1:] = 0
            col[min(n, low[z, x] - self.y0) - 3:n] = dirt
            col[n] = grass
            col[n + 1:n + 1 + len(top)] = top
        # leaves fall as in the game: none further than 6 steps from a log
        leaves = self.like("_leaves")
        z, x = np.where((d < 1))
        box = np.s_[:, max(0, z.min() - 8):z.max() + 9, max(0, x.min() - 8):x.max() + 9]
        lv, near = leaves[box], self.like("_log", "_wood")[box]
        for _ in range(6):
            grow = near.copy()
            for a in range(3):
                grow |= np.roll(near, 1, a) | np.roll(near, -1, a)
            near = near | (grow & lv)
        self.b[box][lv & ~near & (self.b[box] != 0)] = 0
        return h

    def best(self, xs, zs, half, turn, blend=20):
        """The spot (x, z) where level() has to move the least soil. No water, no bare rock. `turn` may depend on the spot."""
        g, tree = self.ground(), self.like("_log").any(0)
        wet = self.like("water").any(0) & (g < 64) | ~self.like("grass_block").any(0)
        found = []
        for x in xs:
            for z in zs:
                d = self.plan((x, z), half, turn(x, z) if callable(turn) else turn, blend)
                h = np.median(g[d == 0])
                cost = (np.abs(g - h) * (1 - d * d * (3 - 2 * d)))[d < 1].mean() + tree[d < 1].mean() * 20 + wet[d < 1].mean() * 40
                found.append((round(float(cost), 2), x, z, int(h)))
        return sorted(found)

    def save(self, folder):
        solid, air = self.like(*self.SOLID), self.b != 0

        def packed(v, bits):
            per = 64 // bits
            v = np.concatenate([v, np.zeros(-len(v) % per, v.dtype)]).reshape(-1, per).astype("u8")
            return np.bitwise_or.reduce(v << (np.arange(per, dtype="u8") * np.uint64(bits)), 1).astype("i8")

        def made(x, z, c):
            s = np.s_[:, z - self.z0:z - self.z0 + 16, x - self.x0:x - self.x0 + 16]
            secs = []
            for y in range(24):
                pal, idx = np.unique(self.b[s][y * 16:y * 16 + 16].ravel(), return_inverse=True)
                bs = {"palette": [self.states[i] for i in pal]}
                if len(pal) > 1:
                    bs["data"] = packed(idx, max(4, (len(pal) - 1).bit_length()))
                secs.append({"Y": np.int8(y - 4), "block_states": bs})
            maps = {k: packed((384 - a[s][::-1].argmax(0)).ravel(), 9) for k, a in (("WORLD_SURFACE", air), ("MOTION_BLOCKING_NO_LEAVES", solid))}
            return {**c, "yPos": -4, "sections": secs, "Heightmaps": maps}
        write(folder, ((x, z, made(x, z, c)) for x, z, c in self.chunks))


def unpack(longs, bits, n):
    per = 64 // bits
    v = longs.astype("u8")[:, None] >> (np.arange(per, dtype="u8") * np.uint64(bits))
    return (v & np.uint64(2 ** bits - 1)).ravel()[:n].astype(int)


def chunks(folder, box=None):
    """Finished chunks (Minecraft 1.18 and newer); box = x0, z0, x1, z1 in blocks."""
    for f in sorted(Path(folder).glob("r.*.mca")):
        rx, rz = map(int, f.stem.split(".")[1:])
        b = f.read_bytes()
        for i in range(1024 if len(b) > 8192 else 0):
            x, z = (rx * 32 + i % 32) * 16, (rz * 32 + i // 32) * 16
            o = int.from_bytes(b[i * 4:i * 4 + 3], "big") * 4096
            if o and (box is None or (x + 16 > box[0] and x < box[2] and z + 16 > box[1] and z < box[3])):
                n, kind = struct.unpack_from(">IB", b, o)
                c = nbt({1: gzip.decompress, 2: zlib.decompress}[kind](b[o + 5:o + 4 + n]))
                if c.get("Status") == "minecraft:full":
                    yield x, z, c


def top(c, kind="WORLD_SURFACE"):
    """Height of the top block and its name for the 16x16 columns, as [z][x]. MOTION_BLOCKING_NO_LEAVES skips leaves and flowers."""
    y = unpack(c["Heightmaps"][kind], 9, 256).reshape(16, 16) + c["yPos"] * 16 - 1
    secs = {s["Y"]: s for s in c["sections"]}
    names = np.full((16, 16), "air", object)
    for sy in np.unique(y >> 4):
        if "block_states" not in (s := secs.get(int(sy), {})):
            continue
        pal = [block(e)["Name"][10:] for e in s["block_states"]["palette"]]
        idx = unpack(s["block_states"]["data"], max(4, (len(pal) - 1).bit_length()), 4096).reshape(16, 16, 16) if "data" in s["block_states"] else np.zeros((16, 16, 16), int)
        for z, x in zip(*np.where(y >> 4 == sy)):
            names[z, x] = pal[idx[y[z, x] & 15, z, x]]
    return y, names


def fresh(folder, *sources):
    """Is a region folder newer than everything it is made from (scripts and region folders)?"""
    made = [f.stat().st_mtime for f in Path(folder).glob("*.mca")]
    return bool(made) and min(made) > max(f.stat().st_mtime for s in map(Path, sources) for f in ([s] if s.is_file() else s.glob("*.mca")))


def main(folder, out, *area):
    from PIL import Image, ImageDraw
    box = None
    if area:
        x, z, size = map(int, area)
        box = x - size // 2, z - size // 2, x + size // 2, z + size // 2
    tiles = [(x, z, *top(c)) for x, z, c in chunks(folder, box)]
    x0, z0 = min(t[0] for t in tiles), min(t[1] for t in tiles)
    w, h = max(t[0] for t in tiles) - x0 + 16, max(t[1] for t in tiles) - z0 + 16
    H, img = np.zeros((h, w)), np.zeros((h, w, 3))
    for x, z, y, names in tiles:
        s = np.s_[z - z0:z - z0 + 16, x - x0:x - x0 + 16]
        H[s] = y
        for n in set(names.ravel()):
            col = COLORS.get(n) or next((v for k, v in COLORS.items() if k in n), "8A8A8A")
            img[s][names == n] = [int(col[i:i + 2], 16) for i in (0, 2, 4)]
    slope = np.clip((H - np.roll(H, 1, 0)) * .12, -.35, .35)
    im = Image.fromarray(np.clip(img * (1 + slope[..., None]), 0, 255).astype("u1"))
    k = max(1, 1000 // max(w, h))
    im = im.resize((w * k, h * k), 0)
    d, step = ImageDraw.Draw(im), 20 if max(w, h) < 200 else 100
    for v in range(-(-x0 // step) * step, x0 + w, step):
        d.line([((v - x0) * k, 0), ((v - x0) * k, h * k)], fill="black"), d.text(((v - x0) * k + 2, 0), f"x{v}", fill="red")
    for v in range(-(-z0 // step) * step, z0 + h, step):
        d.line([(0, (v - z0) * k), (w * k, (v - z0) * k)], fill="black"), d.text((0, (v - z0) * k), f"z{v}", fill="red")
    im.save(out)
    print(f"x {x0}..{x0 + w}  z {z0}..{z0 + h}  height {H[H > 0].min():.0f}..{H.max():.0f}")


if __name__ == "__main__":
    convert(*sys.argv[2:]) if sys.argv[1] == "convert" else main(*sys.argv[1:])
