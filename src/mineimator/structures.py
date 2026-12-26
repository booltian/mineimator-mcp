"""Minecraft's own structures (houses, towers, whole villages) for a world_map.Land.

python -m mineimator.structures [word]       names of all pieces with that word in them, and of all pools
    place(land, "village/plains/houses/plains_small_house_1", (x, z))      one piece, standing on the ground
    grow(land, "village/plains/town_centers", (x, z), seed=3)              a whole village, put together by the game's own rules

They come out of the Minecraft on this PC, so keep them out of Git. Mobs, chest contents, random ageing (moss, cracks) and trees of a village are left out.
Mansions, temples, strongholds and mineshafts are put together by the game's program, not by rules in files: for those only the pieces, if any.
"""
import gzip
import json
import random
import sys
import zipfile
from functools import cache
from pathlib import Path

import numpy as np

from .world_map import Land, block, nbt, state

WAYS = ("north", "east", "south", "west")
STEP = {"north": (0, 0, -1), "east": (1, 0, 0), "south": (0, 0, 1), "west": (-1, 0, 0), "up": (0, 1, 0), "down": (0, -1, 0)}
BACK = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up"}


@cache
def jar():
    found = [*Path.home().glob(".gradle/caches/fabric-loom/*/minecraft-merged.jar"), *Path.home().glob("AppData/Roaming/.minecraft/versions/*/*.jar")]
    if not found:
        raise FileNotFoundError("no Minecraft .jar on this PC: start the game once in its launcher")
    return zipfile.ZipFile(max(found, key=lambda f: f.stat().st_mtime))


@cache
def piece(name):
    b = jar().read(f"data/minecraft/structure/{name}.nbt")
    return nbt(gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b)


@cache
def pool(name):
    """(weight, element) of a pool and the name of its fallback; None if there is no such pool."""
    try:
        d = json.loads(jar().read(f"data/minecraft/worldgen/template_pool/{name}.json"))
    except KeyError:
        return None
    return [(e["weight"], e["element"]) for e in d["elements"]], d["fallback"].removeprefix("minecraft:")


def turned(s, n):
    """A block state after n quarter turns clockwise."""
    def word(w):
        return WAYS[(WAYS.index(w) + n) % 4] if w in WAYS else w
    props = {}
    for k, v in s.get("Properties", {}).items():
        if k == "axis" and n % 2:
            v = {"x": "z", "z": "x"}.get(v, v)
        elif k == "rotation":
            v = str((int(v) + 4 * n) % 16)
        elif k == "shape" and "_" in v and not v.startswith(("inner", "outer")):  # rails: north_south, south_east, ascending_east
            v = "_".join(sorted(map(word, v.split("_")), key=("ascending", *WAYS[::2], "east", "west").index))
        elif k in ("facing", "orientation"):
            v = "_".join(map(word, v.split("_")))
        props[word(k)] = v
    return {**s, "Properties": props} if props else s


def spin(x, z, n):
    for _ in range(n % 4):
        x, z = -z, x
    return x, z


@cache
def parts(name, n):
    """The blocks (x, y, z, state) of a turned piece, its joints and its box, all measured from the piece's own corner."""
    r, blocks, joints = piece(name), [], []
    pal = [turned(block(e), n) for e in (r["palette"] if "palette" in r else r["palettes"][0])]
    for b in r["blocks"]:
        (x, y, z), s = b["pos"], pal[b["state"]]
        x, z = spin(x, z, n)
        if s["Name"] == "minecraft:jigsaw":
            j = b["nbt"]
            front, up = s["Properties"]["orientation"].split("_")
            joints.append(dict(pos=(x, y, z), front=front, up=up, loose=j.get("joint") == "rollable", name=j["name"], target=j["target"],
                               pool=j["pool"].removeprefix("minecraft:"), first=j.get("selection_priority", 0)))
            s = turned(state(j["final_state"]), n)
        if s["Name"] not in ("minecraft:structure_void", "minecraft:structure_block"):
            blocks.append((x, y, z, s))
    (w, h, d), (a, b) = r["size"], (0, 0)
    a, b = spin(w - 1, d - 1, n)
    return blocks, joints, (min(0, a), 0, min(0, b), max(0, a), h - 1, max(0, b))


def shifted(box, x, y, z):
    return tuple(v + o for v, o in zip(box, (x, y, z) * 2))


def meet(a, b):
    return all(a[i] <= b[i + 3] and b[i] <= a[i + 3] for i in range(3))


def _put(land, name, n, at, ground=None, footing=True):
    """Write one piece. With `ground` its blocks follow the land (streets); without, it stands level on a footing of dirt."""
    low = {}
    for x, y, z, s in parts(name, n)[0]:
        x, z, air = x + at[0], z + at[2], s["Name"] == "minecraft:air"
        if ground is not None:
            if air:
                continue
            y += ground[z - land.z0, x - land.x0]
        else:
            y += at[1]
            if not air and y == at[1]:
                low[x, z] = y
        land.b[y - land.y0, z - land.z0, x - land.x0] = land.id(s)
    if footing:
        dirt, solid = land.id(state("dirt")), {i for i, s in enumerate(land.states) if s["Name"].endswith(Land.SOLID)}
        for (x, z), y in low.items():
            y -= land.y0 + 1
            while y > 0 and land.b[y, z - land.z0, x - land.x0] not in solid:
                land.b[y, z - land.z0, x - land.x0] = dirt
                y -= 1


def place(land, name, spot, y=None, turn=0):
    """One piece with its middle at spot (x, z). `turn` counts quarter turns clockwise. `y` is the height of its lowest layer; without it, it stands on the ground."""
    box = parts(name, turn)[2]
    x, z = spot[0] - (box[0] + box[3]) // 2, spot[1] - (box[2] + box[5]) // 2
    if y is None:
        a = land.ground()[z + box[2] - land.z0:z + box[5] + 1 - land.z0, x + box[0] - land.x0:x + box[3] + 1 - land.x0]
        y = int(np.median(a)) + 1
    _put(land, name, turn, (x, y, z))
    return shifted(box, x, y, z)


def stamp(land, made, at, turn=0):
    """Copy everything but air from `made` (Land.blank with something built in it) into the land. Its block 0, 64, 0 lands on `at`."""
    ids = [land.id(turned(s, turn)) for s in made.states]
    for y, z, x in zip(*np.where(made.b)):
        a, b = spin(x + made.x0, z + made.z0, turn)
        land.b[y + made.y0 - 64 + at[1] - land.y0, b + at[2] - land.z0, a + at[0] - land.x0] = ids[made.b[y, z, x]]


def names(e):
    """The pieces of a pool element; none for "nothing here", for features (trees, flowers) and for pieces the game names but does not have."""
    found = [m for x in e["elements"] for m in names(x)] if "elements" in e else [e.get("location", "").removeprefix("minecraft:")]
    return [n for n in found if f"data/minecraft/structure/{n}.nbt" in jar().NameToInfo]


def grow(land, start, spot, y=None, seed=0, depth=6, reach=80, keep=(), step=4):
    """A whole structure from its start pool, with the start piece at spot (x, z): villages, outposts, camps, trial chambers, bastions, ancient cities.

    Without `y` it stands on the land: houses go where the ground differs by no more than `step` blocks and there is no water. With `y` (its lowest
    layer) it ignores the land. `keep` holds boxes (x0, z0, x1, z1) to stay out of. Returns [(piece, box)].
    """
    rnd, ground = random.Random(seed), land.ground()
    wet = land.like("water").any(0) & (ground < 64)
    keep = [(a, -999, b, c, 999, d) for a, b, c, d in keep]
    edge = (land.x0, land.y0, land.z0, land.x0 + land.b.shape[2] - 1, land.y0 + 383, land.z0 + land.b.shape[1] - 1)

    def tall(b):
        """On open land only the footprint counts: a house is higher than the piece of street it belongs to."""
        return (b[0], -999, b[2], b[3], 999, b[5]) if y is None else b

    def inside(b, a):
        return all(a[i] <= b[i] and b[i + 3] <= a[i + 3] for i in range(3))

    def fits(b, flat):
        if not inside(b, edge) or any(meet(b, k) for k in keep) or max(abs((b[0] + b[3]) / 2 - spot[0]), abs((b[2] + b[5]) / 2 - spot[1])) > reach:
            return False
        s = np.s_[b[2] - land.z0:b[5] + 1 - land.z0, b[0] - land.x0:b[3] + 1 - land.x0]
        return y is not None or not wet[s].any() and (np.ptp(ground[s]) if flat else np.abs(ground[s] - b[1]).max()) <= (3 * step if flat else step)

    def drawn(name):
        got = pool(name)
        items = list(got[0]) if got else []
        while items:
            i = rnd.choices(range(len(items)), [w for w, _ in items])[0]
            yield items.pop(i)[1]

    first = next(e for e in drawn(start) if names(e))
    n = rnd.randrange(4)
    box = parts(names(first)[0], n)[2]
    x, z = spot[0] - (box[0] + box[3]) // 2, spot[1] - (box[2] + box[5]) // 2
    at = (x, int(ground[spot[1] - land.z0, spot[0] - land.x0]) if y is None else y, z)
    b = shifted(box, *at)
    # `room` is what a joint pointing out of its piece may use: (the box to stay in or None, the boxes already taken)
    todo, done = [(first, n, at, b, (None, [tall(b)]), 0)], []
    # shortcut: pieces are handled in order of depth, without the game's placement_priority; add it if a trial chamber misses a room
    while todo:
        e, n, at, box, room, level = todo.pop(0)
        done.append((e, n, at, box))
        within, follows = (tall(box), []), e.get("projection") == "terrain_matching" and y is None
        joints = [j for j in parts(names(e)[0], n)[1] if j["pool"] != "empty"]
        rnd.shuffle(joints)
        for j in sorted(joints, key=lambda j: -j["first"]):
            jx, jy, jz = (p + a for p, a in zip(j["pos"], at))
            if follows:
                jy = int(ground[jz - land.z0, jx - land.x0]) + j["pos"][1]
            tx, ty, tz = (p + s for p, s in zip((jx, jy, jz), STEP[j["front"]]))
            use = within if inside((tx, ty, tz) * 2, tall(box)) else room
            got = pool(j["pool"])
            if not got:  # shortcut: pools that a structure renames (spawners of trial chambers) stay empty
                continue
            choice = [c for name in ((j["pool"], got[1]) if level < depth else (got[1],)) for c in drawn(name)]
            new = None
            for c in choice:
                if c["element_type"].endswith("empty_pool_element"):
                    break
                for m in rnd.sample(range(4), 4) if names(c) else ():
                    _, others, cbox = parts(names(c)[0], m)
                    soft = c.get("projection") == "terrain_matching" and y is None
                    for o in others:
                        if o["front"] != BACK[j["front"]] or o["name"] != j["target"] or not (j["loose"] or o["up"] == j["up"]):
                            continue
                        ox, oy, oz = (t - p for t, p in zip((tx, ty, tz), o["pos"]))
                        if (soft or follows) and j["front"] not in ("up", "down"):
                            if not (0 <= jz - land.z0 < ground.shape[0] and 0 <= jx - land.x0 < ground.shape[1]):
                                continue
                            oy = int(ground[jz - land.z0, jx - land.x0]) + 1 - o["pos"][1]
                        nb = shifted(cbox, ox, oy, oz)
                        if (use[0] is None or inside(tall(nb), use[0])) and not any(meet(tall(nb), t) for t in use[1]) and fits(nb, soft):
                            new = (c, m, (ox, oy, oz), nb, use, level + 1)
                            break
                    if new:
                        break
                if new:
                    break
            if new:
                use[1].append(tall(new[3]))
                todo.append(new)
    done.sort(key=lambda d: d[0].get("projection") != "terrain_matching")  # houses over streets
    for e, n, at, box in done:
        soft = e.get("projection") == "terrain_matching" and y is None
        for name in names(e):
            _put(land, name, n, at, ground if soft else None, footing=y is None)
    return [(names(e)[0], box) for e, n, at, box in done]


def check():
    s = turned(state("oak_stairs[facing=north]"), 1)
    assert s["Properties"]["facing"] == "east" and turned(state("rail[shape=north_east]"), 1)["Properties"]["shape"] == "south_east"
    assert turned(state("oak_fence[north=true]"), 3)["Properties"]["west"] == "true"
    land = Land.blank(0, 0, 160, 160)
    land.b[:128] = land.id(state("grass_block"))
    got = grow(land, "village/plains/town_centers", (80, 80), seed=1)
    houses = [b for n, b in got if "/houses/" in n]
    assert len(houses) > 5 and not any(meet(a, b) for i, a in enumerate(houses) for b in houses[:i])
    assert not land.like("jigsaw", "structure_void").any() and all(62 <= b[1] <= 64 for b in houses), "houses stand on the grass (63); farms and cellars are set into it"
    print(f"ok: a village of {len(got)} pieces, {len(houses)} houses")


if __name__ == "__main__":
    word = sys.argv[1] if len(sys.argv) > 1 else None
    if word is None:
        check()
    for kind, path in (("piece", "data/minecraft/structure/"), ("pool", "data/minecraft/worldgen/template_pool/")):
        print(*(f"{kind}  {n[len(path):].rsplit('.', 1)[0]}" for n in sorted(jar().namelist()) if n.startswith(path) and not n.endswith("/") and word and word in n), sep="\n")
