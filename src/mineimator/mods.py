"""Blocks and mobs Mine-imator does not know: out of a mod's .jar, a Bedrock add-on, a resource pack, Blockbench, or a newer Minecraft.

Used through Project.model() and Project.mod_block(). Nothing in a .jar is ever run: only its pictures and JSON files are read.

python -m mineimator.mods list <mod.jar>                 what is in there that can be used
python -m mineimator.mods world <region folder>          blocks in a converted world that Mine-imator does not know
"""
import io
import json
import math
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops


class Files:
    """Files of a .jar/.zip/.mcpack or an unpacked folder; what is missing there comes from Minecraft itself."""

    def __init__(self, path):
        self.path = Path(path)
        if self.path.is_dir():
            self.names = {f.relative_to(self.path).as_posix() for f in self.path.rglob("*") if f.is_file()}
            self.get = lambda n: (self.path / n).read_bytes()
        elif self.path.is_file():
            z = zipfile.ZipFile(self.path)
            self.names, self.get = set(z.namelist()), z.read
        else:
            raise ValueError(f"no mod, pack or folder {path}")

    def read(self, kind, name, end):
        """assets/<mod>/<kind>/<path><end>; `name` is "mod:path", or a plain path for Minecraft's own."""
        space, _, path = name.rpartition(":")
        full = f"assets/{space or 'minecraft'}/{kind}/{path}{end}"
        if full in self.names:
            return self.get(full)
        if (space or "minecraft") == "minecraft":
            from .structures import jar
            try:
                return jar().read(full)
            except KeyError:
                pass
        raise ValueError(f"{self.path.name} has no {full}")

    def json(self, kind, name):
        return json.loads(self.read(kind, name, ".json").decode("utf-8-sig"))

    def ids(self):
        return sorted(f"{p[1]}:{'/'.join(p[3:])[:-5]}" for n in self.names if (p := n.split("/"))[0] == "assets" and len(p) > 3 and p[2] == "blockstates" and n.endswith(".json"))


def png(img):
    out = io.BytesIO()
    img.save(out, "png")
    return out.getvalue()


def frame(raw):
    """A texture's first frame: moving ones (water, lanterns) are a tall strip of squares."""
    img = Image.open(io.BytesIO(raw)).convert("RGBA")
    return img.crop((0, 0, img.width, img.width)) if img.height > img.width and img.height % img.width == 0 else img


def variant(files, block, state):
    """[(model, x, y)] that a block shows in a state; turns in degrees."""
    d = files.json("blockstates", block)

    def fits(text):
        return all(k in state and str(state[k]).lower() in v.split("|") for k, _, v in (p.partition("=") for p in text.split(",") if p) if k in state or v != "false") if text else True

    def when(w):
        if "OR" in w or "AND" in w:
            return (any if "OR" in w else all)(map(when, w.get("OR") or w["AND"]))
        return all(str(state.get(k, "none")).lower() in str(v).lower().split("|") for k, v in w.items())
    if "variants" in d:
        full = next((v for k, v in d["variants"].items() if fits(k)), None)
        if full is None:
            raise ValueError(f"{block} has none that fits {state}; it has {list(d['variants'])[:12]}")
        found = [full]
    else:
        found = [p["apply"] for p in d["multipart"] if "when" not in p or when(p["when"])]
    found = [m[0] if isinstance(m, list) else m for m in found]  # several to choose from: always the first
    return [(m["model"], m.get("x", 0), m.get("y", 0)) for m in found]


def flat_model(files, name, stem, tint="#7DB24C"):
    """One block model with its parents melted in, since Mine-imator does not look for parents. Returns (json, {file name: png bytes})."""
    tex, elements, seen = {}, None, name
    while name:
        if name.rpartition(":")[2].startswith("builtin/"):
            raise ValueError(f"{seen} is drawn by the mod's program, not by a model file")
        m = files.json("models", name)
        tex = {**m.get("textures", {}), **tex}
        elements = elements or m.get("elements")
        name = m.get("parent")
    if not elements:
        raise ValueError(f"{seen} has no shape in its model file: the mod's program draws it")

    def real(v):
        v = v.get("sprite", v.get("texture")) if isinstance(v, dict) else v  # newest versions write {"sprite": ...}
        for _ in range(9):
            if not str(v).startswith("#"):
                return v
            v = tex.get(v[1:])
            v = v.get("sprite") if isinstance(v, dict) else v
        return None
    out, pics = {}, {}

    def face(f):
        key = (real("#" + f["texture"].lstrip("#")), f.get("tintindex", -1) >= 0)
        if key not in out:
            img = frame(files.read("textures", key[0], ".png"))
            if key[1]:
                img = ImageChops.multiply(img, Image.new("RGBA", img.size, tint))
            out[key] = f"{stem}_{len(out)}"
            pics[out[key] + ".png"] = png(img)
        return {**{k: v for k, v in f.items() if k not in ("cullface", "tintindex")}, "texture": "#" + out[key]}
    elements = [{**e, "faces": {d: face(f) for d, f in e["faces"].items() if real("#" + f["texture"].lstrip("#"))}} for e in elements]
    return {"textures": {v: v for v in out.values()}, "elements": elements}, pics


def _turn(x, y, z):
    """Turns as .geo.json gives them (side, up, depth axis; side first), as Mine-imator wants them (depth first, then side, then up)."""
    a, b, c = (math.radians(v) for v in (x, -y, -z))
    rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    r = rz @ ry @ rx
    return [round(math.degrees(v), 4) + 0 for v in (math.asin(np.clip(-r[1, 2], -1, 1)), math.atan2(r[0, 2], r[2, 2]), math.atan2(r[1, 0], r[1, 1]))]


def geo_model(raw, texture, stem, which=None):
    """A Bedrock / GeckoLib / Blockbench .geo.json as a Mine-imator model. Returns (model, {file name: png bytes})."""
    d = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    shapes = {g["description"]["identifier"]: (g["description"].get("texture_width", 64), g["description"].get("texture_height", 64), g.get("bones", [])) for g in d.get("minecraft:geometry", [])}
    shapes |= {k: (g.get("texturewidth", 64), g.get("textureheight", 64), g.get("bones", [])) for k, g in d.items() if k.startswith("geometry.")}
    if not shapes:
        raise ValueError("no geometry in this file")
    if which and which not in shapes:
        raise ValueError(f"no {which}; the file has {list(shapes)}")
    w, h, bones = shapes[which or next(iter(shapes))]
    img = texture if isinstance(texture, Image.Image) else Image.open(texture)
    img = img.convert("RGBA")
    if img.width * h != img.height * w and img.height > img.width * h / w:
        img = img.crop((0, 0, img.width, round(img.width * h / w)))  # moving texture: first frame
    # Mine-imator only wraps a whole box. Boxes with a picture per side, or odd sizes, are painted again under the old picture
    redo, k = [], img.width / w

    def shape(cube, bone, pivot):
        size, start = cube["size"], cube["origin"]
        inflate, mirror = cube.get("inflate", bone.get("inflate", 0)), cube.get("mirror", bone.get("mirror", False))
        at = cube.get("pivot", pivot) if cube.get("rotation") else pivot
        s = {"type": "block", "from": [start[0] - at[0], start[1] - at[1], at[2] - start[2] - size[2]],
             "to": [start[0] + size[0] - at[0], start[1] + size[1] - at[1], at[2] - start[2]],
             "position": [at[0] - pivot[0], at[1] - pivot[1], pivot[2] - at[2]], "inflate": inflate}
        turn = np.array(cube.get("rotation", [0, 0, 0]), float)
        if any(bone.get("bind_pose_rotation", [])):  # the old kind: turns the boxes but not what hangs on the bone
            turn = turn + bone["bind_pose_rotation"]
        if any(turn):
            s["rotation"] = _turn(*turn)
        uv = cube.get("uv", [0, 0])
        sw, sh, sd = (math.floor(v + 1e-6) for v in size)
        if mirror and isinstance(uv, list):
            s["texture_mirror"] = True
        if isinstance(uv, list) and [sw, sh, sd] != list(size):  # the game rounds sizes down for the picture
            u, v = uv
            uv = {"east": (u, v + sd, sd, sh), "north": (u + sd, v + sd, sw, sh), "west": (u + sd + sw, v + sd, sd, sh), "south": (u + 2 * sd + sw, v + sd, sw, sh),
                  "up": (u + sd, v, sw, sd), "down": (u + sd + sw, v + sd, sw, -sd)}
        elif isinstance(uv, dict):
            sides = {"east": (size[2], size[1]), "west": (size[2], size[1]), "north": size[:2], "south": size[:2], "up": (size[0], size[2]), "down": (size[0], size[2])}
            uv = {n: (*f["uv"], *f.get("uv_size", sides[n])) for n, f in uv.items()}
        if isinstance(uv, dict):
            redo.append((s, size, uv))
        else:
            s["uv"] = [uv[0] + size[2], uv[1] + size[2]]
        return s

    by_name = {b["name"]: b for b in bones}
    made = {}
    for b in bones:
        p, up = b.get("pivot", [0, 0, 0]), by_name.get(b.get("parent"), {}).get("pivot", [0, 0, 0])
        made[b["name"]] = part = {"name": b["name"], "position": [p[0] - up[0], p[1] - up[1], up[2] - p[2]]}
        if any(b.get("rotation", [])):
            part["rotation"] = _turn(*b["rotation"])
        if cubes := [shape(c, b, p) for c in b.get("cubes", []) if any(c["size"])]:
            part["shapes"] = cubes
        part["parts"] = []
    tops = []
    for b in bones:
        (made[b["parent"]]["parts"] if b.get("parent") in made else tops).append(made[b["name"]])
    if redo:
        img, side = _repaint(img, w, h, redo, k)
        w = h = side
    out = {"name": stem, "texture": stem + ".png", "texture_size": [w, h], "parts": tops}
    return out, {stem + ".png": png(_square(img))}


def _square(img):
    side = max(img.size)
    if img.size == (side, side):
        return img
    out = Image.new("RGBA", (side, side))
    out.paste(img)
    return out


def _repaint(img, w, h, redo, k):
    """Give every box in `redo` its own place in the picture, unfolded the way Mine-imator reads a box."""
    fine = max(1, round(4 / k)) if any(v % 1 for _, size, uv in redo for v in (*size, *(n for f in uv.values() for n in f))) else 1
    K = k * fine  # pixels for one unit
    spots, x, y, row, side = [], 0, h, 0, max(w, h, 64)
    side = max(side, max(math.ceil(2 * (s[0] + s[2])) for _, s, _ in redo))
    for _, s, _ in redo:
        bw, bh = math.ceil(2 * (s[0] + s[2])) + 1, math.ceil(s[1] + s[2]) + 1
        if x + bw > side + 1:
            x, y, row = 0, y + row, 0
        spots.append((x, y))
        x, row = x + bw, max(row, bh)
    side = max(side, y + row)
    big = Image.new("RGBA", (round(side * K),) * 2)
    big.paste(img.resize((round(w * K), round(h * K)), Image.NEAREST))
    for (shape, (sx, sy, sz), uv), (x, y) in zip(redo, spots):
        shape["uv"] = [x + sz, y + sz]
        places = {"east": (x, y + sz, sz, sy), "north": (x + sz, y + sz, sx, sy), "west": (x + sz + sx, y + sz, sz, sy), "south": (x + 2 * sz + sx, y + sz, sx, sy),
                  "up": (x + sz, y, sx, sz), "down": (x + sz + sx, y, sx, sz)}
        for name, (u, v, uw, vh) in uv.items():
            px, py, pw, ph = (round(n * K) for n in places[name])
            if not pw or not ph or not uw or not vh:
                continue
            if name == "down":  # Mine-imator reads the underside from bottom to top
                v, vh = v + vh, -vh
            cut = img.crop([math.floor(n * k + 1e-6) for n in (min(u, u + uw), min(v, v + vh))] + [math.ceil(n * k - 1e-6) for n in (max(u, u + uw), max(v, v + vh))])
            cut = cut.transpose(Image.FLIP_LEFT_RIGHT) if uw < 0 else cut
            cut = cut.transpose(Image.FLIP_TOP_BOTTOM) if vh < 0 else cut
            big.paste(cut.resize((pw, ph), Image.NEAREST), (px, py))
    return big, side


def known():
    """All block names Mine-imator reads out of a world."""
    from .scene import assets

    def names(v):
        return {v.removeprefix("minecraft:")} if isinstance(v, str) else set().union(*map(names, v))
    return set().union(*(names(b["id"]) for b in assets()["blocks"])) | {"air", "cave_air", "void_air"}


def unknown(land):
    """{block name: how many} in a Land that Mine-imator does not know, most first."""
    ok, out = known(), {}
    for s, n in zip(land.states, np.bincount(land.b.ravel(), minlength=len(land.states))):
        if n and s["Name"].removeprefix("minecraft:") not in ok:
            out[s["Name"]] = out.get(s["Name"], 0) + int(n)
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("list", "world"):
        sys.exit(__doc__)
    if sys.argv[1] == "world":
        from .world_map import Land
        print("\n".join(f"{n:7} {k}" for k, n in unknown(Land(sys.argv[2])).items()) or "Mine-imator knows every block in it")
    else:
        f = Files(sys.argv[2])
        ok, bad = [], []
        for i in f.ids():
            try:
                d = f.json("blockstates", i)
                first = next(iter(d["variants"].values())) if "variants" in d else d["multipart"][0]["apply"]
                flat_model(f, (first[0] if isinstance(first, list) else first)["model"], "x")
                ok.append(i)
            except (ValueError, KeyError) as e:
                bad.append(f"{i}: {e}")
        print(f"{len(ok)} blocks for p.mod_block:", ", ".join(ok))
        print(f"{len(bad)} that can't be used:", "; ".join(bad))
        print("mobs for p.model:", ", ".join(sorted(n for n in f.names if n.endswith(".geo.json"))) or "none (their shape is in the mod's program)")
