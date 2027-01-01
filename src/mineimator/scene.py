"""Build Mine-imator 2.0 scenes from Python by writing .miproject files.

Z is up, 16 units = 1 block, characters face +Y. Every feature here is shown in docs/GUIDE.md with how it was tested.
"""
import difflib
import functools
import io
import json
import math
import random
import re
import shutil
import subprocess
import tempfile
import zlib
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

from .config import DATA, HIDE, app, assets_dir, game_sounds, version, work

B = 16  # one block
LIFT = 8000  # so far up there is nothing: impact()

TRANSITIONS = {"linear", "instant", "bezier"} | {
    f"ease{d}{c}" for d in ("in", "out", "inout")
    for c in ("quad", "cubic", "quart", "quint", "sine", "expo", "circ", "elastic", "back", "bounce")}

VALUES = set((DATA / "mi_values.txt").read_text().split())  # every keyframe value Mine-imator 2.0 knows

# Templates need these spelled out: a mob without a texture is invisible
TEX = dict.fromkeys(["tex", "tex_material", "tex_normal"], "default")

# What a character and its body parts pass down, as Mine-imator itself saves it
_ALL = dict.fromkeys(["position", "rotation", "scale", "alpha", "color", "texture", "surface", "subsurface",
                      "visibility", "rot_point", "glow_color"], True)
PART_INHERIT = {**_ALL, "bend": False, "select": False, "pose": False}
ROOT_INHERIT = {**PART_INHERIT, "alpha": False, "color": False, "texture": False, "rot_point": False}

_assets = None


def assets():
    global _assets
    if _assets is None:
        _assets = json.loads((app() / f"Data/Minecraft/{version()}.midata").read_text(encoding="utf-8-sig"))
    return _assets


def _find(kind, name):
    for a in assets()[kind]:
        if a.get("name") == name:
            return a
    raise ValueError(f"no {kind} named {name!r}{_as_variant(kind, name)}")


def _as_variant(kind, word):
    """Where a name is that no mob or block has: "steve" is a human, "husk" a zombie."""
    for a in assets()[kind]:
        for v in a.get("states", {}).get("variant", []):
            if word in (v := v["value"] if isinstance(v, dict) else v):
                return f': take "{a["name"]}" with variant="{v}"'
    return ""


def _item(name):
    """An item's full name, from one with or without "item/"."""
    full, known = f"item/{name.removeprefix('item/')}", assets()["item_textures"]
    if full not in known:
        raise ValueError(f"no {full}; nearest: {', '.join(n.removeprefix('item/') for n in difflib.get_close_matches(full, known, 6))}")
    return full


def _state(asset, given):
    """Default state plus the given one; unknown names or values are refused, since Mine-imator ignores them silently."""
    state = dict(p.split("=") for p in asset.get("default_state", "").split(",") if p)
    for k, v in given.items():
        v = str(v).lower() if isinstance(v, bool) else str(v)
        allowed = [x["value"] if isinstance(x, dict) else x for x in asset.get("states", {}).get(k, [])]
        if v not in allowed:
            raise ValueError(f"{asset['name']}: {k}={v} is not one of {allowed}")
        state[k] = v
    return state


def _chosen(asset, state, what):
    """The file or the texture that a state chooses for the whole model."""
    return next((o[what] for k, options in asset.get("states", {}).items() for o in options if isinstance(o, dict) and o.get("value") == state.get(k) and what in o), None)


def _model_file(asset, state):
    if file := _chosen(asset, state, "file") or asset.get("file"):  # a foal and a donkey have a file of their own
        return file
    raise ValueError(f"no model file for {asset['name']} {state}")


def _textures(model):
    """Every picture a .mimodel names, in its parts and shapes too."""
    found = {model["texture"]} if "texture" in model else set()
    return found.union(*(_textures(x) for x in (*model.get("parts", []), *model.get("shapes", []))))


def _picture_of(shape, model, asset, state):
    """The file a box is drawn with: its own, the one a state chooses for it (a player's variant, a villager's clothes), or the model's."""
    chosen = {d: t for k, options in asset.get("states", {}).items() for o in options if isinstance(o, dict) and o["value"] == state.get(k) for d, t in o.get("shape_texture", {}).items()}
    return assets_dir() / "textures" / f"{shape.get('texture') or chosen.get(shape.get('description')) or _chosen(asset, state, 'texture') or model['texture']}.png"


def _slim(skin):
    """Skins for thin arms leave the fourth column of the arm empty."""
    if not Path(skin).is_file():
        return False  # _resource() says so, with the path
    img = Image.open(skin).convert("RGBA")
    return img.size[0] == img.size[1] and img.getpixel((54 * img.width // 64, 24 * img.width // 64))[3] == 0


OFF = .001  # on top of every wind strength: Mine-imator gives an object the full blow when its wind_influence is the same number as the strength


def _missing(what):
    raise ValueError(f"there is no {what}")


class Obj:
    """One row in Mine-imator's timeline."""

    def __init__(self, project, type_, name="", parent=None, **fields):
        self.p, self.parts, self.last = project, {}, {}
        siblings = sum(t["parent"] == (parent.id if parent else "root") for t in project.data["timelines"])
        self.d = {"id": project.new_id(), "type": type_, "name": name, **fields,
                  "default_values": {}, "keyframes": {},
                  "parent": parent.id if parent else "root", "parent_tree_index": siblings}
        project.data["timelines"].append(self.d)
        project.objects.append(self)

    @property
    def id(self):
        return self.d["id"]

    def __getitem__(self, part):
        if part not in self.parts:
            raise KeyError(f"{self.d['name']} has no part {part!r}; it has {list(self.parts)}")
        return self.parts[part]

    def key(self, frame, ease="easeinoutquad", **values):
        """Pose at a frame. Values you leave out stay as in the previous key. `ease` shapes the move to the NEXT key."""
        if ease not in TRANSITIONS:
            raise ValueError(f"unknown ease {ease!r}")
        self.p.undo()
        frames = self.d["keyframes"]
        frame = round(frame)
        if frames and frame < (last := max(map(int, frames))):
            mob = next((t["name"] for t in self.p.data["timelines"] if t["id"] == self.d.get("part_of")), None)
            who = f"{mob}, {self.d['model_part_name']}" if mob else self.d["name"] or self.d["type"]
            raise ValueError(f"{who}: a key at {frame} was added after one at {last}; add keys in time order" + (". walk, run and act move every part, and act begins before its frame: call them first, then add keys of your own" if mob or self.parts else ""))
        if unknown := {k.upper() for k in values} - VALUES:
            raise ValueError(f"Mine-imator has no keyframe value {sorted(unknown)}; see data/mi_values.txt")  # it would ignore them silently
        if {"item_name", "item_slot"} & {k.lower() for k in values}:
            values = self._picture(frame, {k.lower(): v for k, v in values.items()})
        for k, v in values.items():
            if k.lower() == "bg_fog_object_color" and isinstance(v, str):
                v = int.from_bytes(bytes.fromhex(v[1:]), "little")  # the one colour it does not read as #RRGGBB: black otherwise
            if k.lower() == "bg_wind_strength" and v:
                v += OFF
            # Mine-imator resets every value a keyframe does not mention, so each key carries the full pose
            self.last[k.upper()] = v.id if isinstance(v, Obj) else round(v, 4) if isinstance(v, float) else v
        frames[str(frame)] = {**self.last, "TRANSITION": ease}
        return self

    def _picture(self, frame, values):
        """Another picture for an item, checked and switched on. Mine-imator says nothing: it ignores both values without custom_item_slot, shows a diamond sword for a name it does not know and some other picture for a wrong number."""
        item = next((t["item"] for t in self.p.data["templates"] if t["id"] == self.d.get("temp") and "item" in t), None)
        if item is None:
            raise ValueError(f"{self.d['name'] or self.d['type']} is not an item: only those take item_name and item_slot")
        res = next((r for r in self.p.data["resources"] if r["id"] == item["tex"]), {"type": "pack"})  # Minecraft's own pictures are a pack, too
        if "item_slot" in values:
            count = math.prod(res.get("item_sheet_size", (0,)))
            if values["item_slot"] not in range(count):
                raise ValueError(f"{self.d['name']} has no picture {values['item_slot']!r}: " + (f"its sheet has 0 to {count - 1}" if count else "item_slot is for p.item(..., image=, sheet=(columns, rows)), Minecraft's own items take item_name"))
        if "item_name" in values:
            if res["type"] != "pack":
                raise ValueError(f"{self.d['name']} has a picture of its own, and item_name is for Minecraft's: give p.item a sheet= and key item_slot")
            new = values["item_name"] = _item(values["item_name"])
            last = max((f for f in map(int, self.d["keyframes"]) if f < frame), default=None)
            before = self.d["keyframes"].get(str(last), {})
            if before.get("ITEM_NAME") and before["TRANSITION"] != "instant":
                known = assets()["item_textures"]
                a, b = sorted(map(known.index, (before["ITEM_NAME"], new)))
                if len({n.rstrip("0123456789") for n in known[a:b + 1]}) > 1:  # clock_00 to clock_63 are neighbours: there it is what moves the hands
                    raise ValueError(f"from frame {last} to {frame} {self.d['name']} would flash through all items between {before['ITEM_NAME']} and {new}: put \"instant\" on its key at {last}. To move it meanwhile, move a folder it is in")
        return {"custom_item_slot": True, **values}

    def at(self, x=0, y=0, z=0, frame=0, **values):
        return self.key(frame, pos_x=x, pos_y=y, pos_z=z, **values)

    def curve(self, f0, f1, fn, step=1):
        """Key every `step` frames from fn(t), t = 0..1, for moves whose axes need different curves (jumps, shakes)."""
        for f in [*range(f0, f1, step), f1]:
            self.key(f, "linear", **fn((f - f0) / (f1 - f0)))
        return self

    def look(self, frame, src, dst, ease="easeinoutsine", **values):
        """Camera move: stand at src, look at dst, turning the short way round from the last key."""
        v = look(src, dst)
        if "ROT_Z" in self.last:
            v["rot_z"] += 360 * round((self.last["ROT_Z"] - v["rot_z"]) / 360)
        return self.key(frame, ease, **v, **values)

    def orbit(self, frame, point, distance, angle, height=15, ease="linear", **values):
        """Camera move on a circle round a point: angle 0 stands behind it (-Y), 180 in front; height is in degrees."""
        if self.d["parent"] != "root" and self.d.get("inherit", {}).get("rotation", True):
            raise ValueError("the circle does not turn with what the camera hangs on, so it would look past the point: p.camera(parent=...).set(inherit={\"rotation\": False}) first")
        x, y, z = point
        return self.key(frame, ease, pos_x=x, pos_y=y, pos_z=z, rot_x=height, rot_y=0, rot_z=angle, cam_rotate=True,
                        cam_rotate_distance=distance, cam_rotate_angle_xy=angle, cam_rotate_angle_z=height, **values)

    def set(self, **fields):
        """Object settings that are not keyframed: glow, shadows, hide, backfaces, depth, ..."""
        self.d.update(fields)
        if "depth" in fields:  # a mob's own render depth does nothing: its parts are what is drawn
            for part in self.parts.values():
                part.d["depth"] = fields["depth"]
        return self


class Face:
    """Eyes, lids, brows and a mouth stuck on the front of a human-shaped mob's head (human, zombie, skeleton).

    Flat coloured cubes over the painted face. Key everything with pose(); what you leave out stays as it was.
    gaze: (-1..1 to its left, -1..1 up). lids: 0 open, 1 shut. brow: tilt in degrees, + angry, - worried. lift: brows up in units.
    eyes: size, 1 normal. mouth: (width, height) in units, height 0 is a closed line.
    """

    def __init__(self, mob, skin, white="#FFFFFF", pupil="#101018", brow="#20180F", inside="#4A0E12"):
        self.now = dict(gaze=(0, 0), lids=0, brow=0, lift=0, eyes=1, mouth=(2.4, 0))
        make = lambda name, color: mob.p.shape("cube", f"{name}", mob["head"]).set(shadows=False, ssao=False).key(0, mix_color=color, mix_percent=1)
        self.o = {}
        for side in ("right", "left"):
            for part, color in (("eye", white), ("pupil", pupil), ("lid", skin), ("brow", brow)):
                self.o[side, part] = make(f"{side} {part}", color)
        self.o["mouth"], self.o["teeth"] = make("mouth", inside), make("teeth", white)
        self.pose(0)

    def pose(self, frame, ease="easeinoutquad", **changes):
        if unknown := changes.keys() - self.now.keys():
            raise ValueError(f"a face has no {sorted(unknown)}")
        self.now.update(changes)
        n = self.now

        def patch(key, x, z, w, h, layer, tilt=0):  # x is its middle, z its lower edge
            self.o[key].key(frame, ease, pos_x=x, pos_y=4 + .06 * layer, pos_z=z, rot_y=tilt, sca_x=w / B, sca_y=.1 / B, sca_z=max(h, .01) / B)
        for side, s in (("right", -1), ("left", 1)):
            w, h = 2 * min(n["eyes"], 1.2), 2 * n["eyes"]
            patch((side, "eye"), 2 * s, 3, w, h, 1)
            patch((side, "pupil"), 2 * s + n["gaze"][0] * (w / 2 - .5), 3 + (h - 1) * (.5 + n["gaze"][1] / 2), 1, 1, 2)
            patch((side, "lid"), 2 * s, 3 + h * (1 - n["lids"]), w + .1, h * n["lids"] + .05, 3)
            patch((side, "brow"), 2 * s, 3.1 + h + n["lift"], 2.4, .6, 4, s * n["brow"])
        w, h = n["mouth"]
        patch("mouth", 0, 1.8 - max(h, .3), w, max(h, .3), 1)
        patch("teeth", 0, 1.4, w * .8, .4 if h > 1 else 0, 2)
        return self


class Project:
    def __init__(self, name, width=1920, height=1080, tempo=30, quality="performance"):
        self.rng = random.Random(name)  # same name, same ids: rebuilding gives the same file
        self.name, self.ids, self.files, self.jars, self.worn, self.inwards = name, set(), {}, {}, [], {}  # inwards: how far save() moves legs that would flicker in the side of the body
        self.objects, self.swung = [], []  # swung: what the last save() moved, each with the keys it had before
        self.data = {"format": 34, "created_in": "2.0.2",
                     "project": {"name": name, "author": "", "description": "", "video_width": width,
                                 "video_height": height, "video_keep_aspect_ratio": True, "tempo": tempo,
                                 "render_settings": quality},
                     "render": json.loads((app() / f"Data/Render/{quality}.mirender").read_text(encoding="utf-8-sig"))["render"],
                     "background": {"wind_strength": .5 + OFF}, "templates": [], "timelines": [], "resources": []}

    def new_id(self):
        while (i := "".join(self.rng.choices("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ", k=16))) in self.ids:
            pass
        self.ids.add(i)
        return i

    def _temp(self, type_, **fields):
        t = {"id": self.new_id(), "type": type_, "name": "", **fields}
        self.data["templates"].append(t)
        return t["id"]

    def _model(self, kind, type_, name, label, parent, state):
        asset = _find("characters" if kind == "char" else "special_blocks", name)
        state = _state(asset, state)
        temp = self._temp(type_, model_tex="default", model_tex_material="default", model_tex_normal="default", model={"name": name, "state": state, "model_version": asset.get("version", 0)})
        root = Obj(self, type_, label or name, parent, temp=temp, parts=[], inherit=ROOT_INHERIT, scale_resize=True)
        folder = assets_dir() / "models" / ("character" if kind == "char" else "special_block")
        return self._parts(root, json.loads((folder / _model_file(asset, state)).read_text(encoding="utf-8-sig")))

    def _parts(self, root, model):
        temp = root.d["temp"]

        def add(parts, owner):
            for part in parts:
                o = Obj(self, "bodypart", "", owner, temp=temp, model_part_name=part["name"], part_of=root.id,
                        inherit=PART_INHERIT, scale_resize=False)
                root.parts[part["name"]] = o
                root.d["parts"].append(o.id)
                add(part.get("parts", []), o)
        add(model["parts"], root)
        return root

    def char(self, name, label="", parent=None, skin=None, joints=None, **state):
        """`skin` is a player skin .png of your own, or the path of one of Minecraft's textures. Thin arms (type="slim") are seen in the picture itself.

        joints: how the legs of a grown horse, camel, llama, cow or wolf bend while it walks and carries somebody, all through the film: 3 (hip, knee and ankle), as they do without a word, or 2 (hip and one knee). All others have 2.
        """
        from .joints import LONG  # here, because these two need this file
        from .ride import _joints
        if joints not in (None, 2, 3):
            raise ValueError(f"a leg has 2 or 3 joints, not {joints!r}")
        if skin and name == "human" and "type" not in state and _slim(skin):
            state["type"] = "slim"
        o = self._model("char", "char", name, label, parent, state)
        if skin:
            self.data["templates"][-1]["model_tex"] = self._resource("skin", skin, player_skin=name == "human")
        if name == "slime":  # half see-through: at depth 0 it shows the sky instead of the set behind it
            o.set(depth=1)
        o.leg_joints = joints
        if joints == 3 and (name not in LONG or not _joints(o)):
            raise ValueError(f"legs with 3 joints are made for {', '.join(LONG)}, and not for their young: a {name} like this one takes joints=2, or nothing")
        return o

    def special(self, name, label="", parent=None, **state):
        return self._model("special", "spblock", name, label, parent, state)

    def model(self, path, texture=None, label="", parent=None, geometry=None):
        """A model of your own or out of a mod: .mimodel (its pictures next to it), a Java block .json from Blockbench, or .geo.json (Bedrock, GeckoLib) with its `texture`.

        `path` can also be (jar, "assets/mod/geo/x.geo.json"), and `texture` a path inside the same jar. Its body parts work like a mob's: m["head"].
        `geometry` picks one shape when a file holds several.
        """
        from . import mods  # here, so that `python -m mineimator.mods` works without a warning
        files = mods.Files(path[0]) if isinstance(path, tuple) else None
        name = path[1] if files else str(path)
        raw = files.get(name) if files else Path(name).read_bytes()
        stem = re.sub(r"[^a-z0-9_]+", "_", Path(name).name.partition(".")[0].lower())
        if name.endswith(".mimodel"):
            model = json.loads(raw.decode("utf-8-sig"))
            pics = {t: (Path(name).parent / t).read_bytes() for t in _textures(model)}
            return self._own_model(stem + ".mimodel", model, pics, label or stem, parent)
        data = json.loads(raw.decode("utf-8-sig"))
        if "elements" in data:
            folder = Path(name).parent

            def pic(t):  # Blockbench writes "block/x" or "x" and leaves the picture next to the model
                return next((folder / n for n in (t + ".png", t.rpartition("/")[2] + ".png") if (folder / n).is_file()), None) or _missing(f"{t}.png next to {name}")
            tex = {k: str(v).rpartition(":")[2] for k, v in data.get("textures", {}).items() if not str(v).startswith("#")}
            pics = {f"{stem}_{i}.png": mods.png(mods.frame(pic(t).read_bytes())) for i, t in enumerate(tex.values())}
            data = {"textures": {k: f"{stem}_{i}" for i, k in enumerate(tex)}, "elements": data["elements"]}
            return self._own_model(stem + ".json", data, pics, label or stem, parent)
        if texture is None:
            raise ValueError("a .geo.json needs its texture= as well")
        picture = io.BytesIO(files.get(texture)) if files and texture in files.names else texture
        model, pics = mods.geo_model(data, picture, stem, geometry)
        return self._own_model(stem + ".mimodel", model, pics, label or stem, parent)

    def _own_model(self, name, model, pics, label, parent):
        for n, b in pics.items():
            self._made(n, b)
        fresh = name not in self.files
        res = self._made(name, json.dumps(model).encode(), "model")
        if fresh:
            self._temp("model", model=res)
        temp = next(t["id"] for t in self.data["templates"] if t.get("model") == res)
        root = Obj(self, "model", label, parent, temp=temp, parts=[], inherit=ROOT_INHERIT, scale_resize=True)
        return self._parts(root, model) if "parts" in model else root

    def mod_block(self, jar, name, corner=(0, 0, 0), label="", parent=None, tint=None, **state):
        """A block out of a mod's .jar (or a pack, or a Minecraft newer than Mine-imator's), as "mod:block", standing on `corner` (in blocks).

        Directions are the world's: north is away from the camera, east is right. `tint` colours the parts the game colours by itself: plants are green without it, dyed things such as a lampshade white.
        One block per call. `python -m mineimator.mods list <jar>` lists what can be used. Blocks drawn by the mod's own program have no model file.
        """
        from . import mods
        tint = tint or ("#7DB24C" if re.search("leaves|grass|fern|vine|bush|cane|lily|stem|clover|petals|wildflower|hedge", name) else "#FFFFFF")
        files = self.jars.setdefault(str(jar), mods.Files(jar))
        x, y, z = ((c + s) * B for c, s in zip(corner, (.5, .5, 0)))
        root = self.folder(label or name, parent).at(x, y, z)
        for model, tilt, turn in mods.variant(files, name, state):
            stem = re.sub(r"[^a-z0-9_]+", "_", model.lower())
            data, pics = mods.flat_model(files, model, stem, tint) if stem + ".json" not in self.files else (json.loads(self.files[stem + ".json"][0]), {})
            middle = self.folder("turn", root).at(0, 0, B / 2, rot_x=-tilt, rot_z=-turn) if tilt else root  # blocks tilt around their middle
            self._own_model(stem + ".json", data, pics, model, middle).at(0, 0, -B / 2 if tilt else 0, rot_z=0 if tilt else -turn)
        return root

    def mod_blocks(self, jar, land, origin, turn=0, parent=None, most=400):
        """Put the mod blocks of a modded world in place: every block of a Land that Mine-imator does not know. Same `origin` and `turn` as p.world()."""
        from . import mods
        strange = mods.unknown(land)
        if sum(strange.values()) > most:
            raise ValueError(f"{sum(strange.values())} blocks, more than {most}: cut a smaller piece of the world, or swap the common ones with land.swap(). {dict(list(strange.items())[:8])}")
        spin, left = self.folder("Mod blocks", parent).at(0, 0, 0, rot_z=turn), {}
        for i, s in enumerate(land.states):
            if s["Name"] in strange:
                for y, z, x in zip(*np.where(land.b == i)):
                    spot = (int(x) + land.x0 - origin[0], int(z) + land.z0 - origin[2], int(y) + land.y0 - origin[1])
                    try:
                        self.mod_block(jar, s["Name"], spot, parent=spin, **s.get("Properties", {}))
                    except ValueError as e:
                        left[s["Name"]] = str(e)
        return left

    def block(self, name, corner=(0, 0, 0), size=(1, 1, 1), label="", parent=None, **state):
        """A box of blocks. `corner` is its lowest corner in blocks, `size` is in blocks along X, Y, Z; 5.6 blocks are 6, a little squeezed."""
        if name in ("chest", "sign", "hanging_sign", "tripwire_hook", "shulker_box", "conduit", "mob_head", "decorated_pot"):
            raise ValueError(f"{name} shows nothing as a block: use p.special({name!r}).at(x, y, z)")
        whole = [max(1, math.ceil(s - 1e-6)) for s in size]  # Mine-imator only repeats whole blocks and drops the rest without a word
        squeeze = {f"sca_{a}": s / n for a, s, n in zip("xyz", size, whole) if abs(s - n) > 1e-6}
        temp = self._temp("block", block={
            **TEX, "name": name, "state": _state(_find("blocks", name), state), "randomize": False,
            "repeat_enable": whole != [1, 1, 1], "repeat": [whole[0], whole[2], whole[1]]})  # saved as X, up, Y
        x, y, z = ((c + s / 2) * B for c, s in zip(corner, size))
        return Obj(self, "block", label or name, parent, temp=temp).at(x, y, z - size[2] * B / 2, **squeeze)

    def scenery(self, name, label="", parent=None):
        """A building or landscape: a name from Mine-imator's Schematics folder ("Hamlet") or a path to a .schematic, .nbt, .schem or .litematic."""
        path = Path(name) if Path(name).suffix else next((app() / "Schematics").rglob(f"{name}.schematic"), None)
        if path is None:
            raise ValueError(f"no schematic named {name!r}")
        if path.suffix != ".schematic":  # .nbt closes Mine-imator (build 1.0.14), and it does not know the others: go through a small world
            from .world_map import Land
            land, f = Land.file(path), self.folder(label or path.stem, parent)
            w, h, d = land.size
            region = work() / "worlds" / f"_{path.stem}_{zlib.crc32(path.read_bytes()):08x}" / "region"  # two files may have the same name
            if not region.is_dir():
                land.save(region)
            self.world(region, (0, 64, 0), (w, 64 + h, d), origin=(w // 2, 64, d // 2), label=path.stem, parent=f)
            return f
        res = self._resource("scenery", path, scenery_tl_add=True, scenery_download_skins=False)
        temp = self._temp("scenery", scenery=res, block={**TEX, "repeat_enable": False, "repeat": [1, 1, 1]})
        return Obj(self, "scenery", label or path.stem, parent, temp=temp)

    def world(self, regions, start, end, origin, turn=0, label="World", parent=None):
        """A box out of a Minecraft Java world (1.2 and newer), read straight from its `region` folder.

        `start`, `end` and `origin` are block positions (x, y, z) as Minecraft's F3 screen shows them. `end` itself is left out. The low corner of block `origin`
        lands on the middle of the scene; `turn` spins the land around that point, in degrees: at 0 a camera at +Y looks north, at 90 east, at -90 west. Choose the place with world_map.py.
        """
        if not any(Path(regions).glob("*.mca")):
            raise ValueError(f"no .mca files in {regions}")
        lo, hi = ([f(a, b) for a, b in zip(start, end)] for f in (min, max))
        # Mine-imator keeps the finished land in "<filename>.meshcache", so a changed box or world needs a new name
        key = zlib.crc32(repr((lo, hi, [(f.name, f.stat().st_mtime_ns) for f in sorted(Path(regions).glob("*.mca"))])).encode())
        res = {"id": self.new_id(), "type": "fromworld", "filename": f"{label} {key:08x}", "material_format": 0, "scenery_tl_add": False, "scenery_download_skins": False,
               "world_regions_dir": str(Path(regions).resolve()).replace("\\", "/"), "world_box_start": [lo[0], lo[2], lo[1]], "world_box_end": [hi[0], hi[2], hi[1]],
               "world_filter_mode": 0, "world_filter_array": []}
        self.data["resources"].append(res)
        spin = self.folder(label + " turn", parent).at(0, 0, 0, rot_z=turn)
        temp = self._temp("scenery", scenery=res["id"], block={**TEX, "repeat_enable": False, "repeat": [1, 1, 1]})
        x, y, z = ((a + b) / 2 - o for a, b, o in zip(lo, hi, origin))
        return Obj(self, "scenery", label, spin, temp=temp).at(x * B, z * B, (lo[1] - origin[1]) * B, rot_z=-90)  # Mine-imator loads land a quarter turn round

    def mesh(self, path, size=1, label="", parent=None):
        """Any shape from Blender, exported as .obj: round, bevelled, with several pictures or plain colours. One metre is one block, times `size`. Hang it on a body part with `parent`."""
        from . import mesh
        path = Path(path)
        place, normal, uv, sheet = mesh.read(path)
        return self._mesh(path.stem, place * size, normal, uv, sheet, label, parent)

    def _mesh(self, stem, place, normal, uv, sheet, label="", parent=None):
        from . import mesh
        data = mesh.cache(place, normal, uv)
        name = f"{re.sub(r'[^a-z0-9_]+', '_', stem.lower())} {zlib.crc32(data):08x}"
        self._made(name + ".meshcache", data)  # Mine-imator takes what it finds here and never looks for the world itself
        res = {"id": self.new_id(), "type": "fromworld", "filename": name, "material_format": 0, "scenery_tl_add": False, "scenery_download_skins": False,
               "world_regions_dir": "", "world_box_start": [0, 0, 0], "world_box_end": [1, 1, 1], "world_filter_mode": 0, "world_filter_array": []}
        self.data["resources"].append(res)
        temp = self._temp("scenery", scenery=res["id"], block={**TEX, "tex": self._made(name + ".png", mesh.png(sheet), "blocksheet"), "repeat_enable": False, "repeat": [1, 1, 1]})
        return Obj(self, "scenery", label or stem, parent, temp=temp)

    def studio(self, color="#FF7F9C", at=(0, 0, 0), sky=None, frame=0):
        """A photo studio for one figure that stands at `at` and looks to +Y: a pale floor that runs up into the wall without an edge, and five lamps. Turn the figure, not the camera; the figure gets subsurface=.3 for the light along its edges.

        color: of the lamp for the wall. The lamps are room["wall"], ["key"], ["fill"], ["left edge"] and ["right edge"]: key them like any lamp. sky: the film's sky if it has one already; from `frame` on it is dark.
        """
        room = self.folder("studio").at(*at)
        room.parts = {"backdrop": self._mesh("backdrop", *_backdrop(), "backdrop", room).at(0, 0, 0)}
        for name, spot, place, to, shadows, v in (
                ("wall", False, (0, -120, 46), None, False, dict(light_color=color, light_strength=2.4, light_range=360)),
                ("key", True, (-85, 120, 95), (0, 0, 18), True, dict(light_color="#FFF4E6", light_strength=1.35, light_range=420, light_spot_radius=60, light_spot_sharpness=.2, light_size=8)),
                ("fill", False, (100, 90, 40), None, False, dict(light_color="#DCE6FF", light_strength=.25, light_range=300)),
                ("left edge", True, (22, -30, 34), (0, 0, 22), True, dict(light_color="#FFFFFF", light_strength=14, light_range=47, light_size=0, light_fade_size=0, light_spot_radius=50, light_spot_sharpness=.5)),
                ("right edge", True, (-22, -30, 34), (0, 0, 22), True, dict(light_color="#FFFFFF", light_strength=14, light_range=47, light_size=0, light_fade_size=0, light_spot_radius=50, light_spot_sharpness=.5))):
            lamp = room.parts[name] = self.light(name, spot, room).set(shadows=shadows)
            lamp.look(0, place, to, "instant", **v) if to else lamp.at(*place, ease="instant", **v)  # another colour comes at a cut, it does not creep in
        (sky or self.sky()).key(frame, "instant", bg_sunlight_strength=0, bg_ambient_color="#2C2A32", bg_ground_show=False, bg_sky_clouds_show=False)
        return room

    def path(self, points, label="path", parent=None, closed=False):
        """A smooth route. Send something along it with .key(f, path_obj=route, path_offset=distance in units).

        Leave the traveller outside the path's folder: the path already adds the folder's position, so it would count twice.
        """
        o = Obj(self, "path", label, parent, path={"smooth": True, "closed": closed, "detail": 6, "shape_generate": False})
        for i, xyz in enumerate(points):
            Obj(self, "pathpoint", f"point {i + 1}", o).at(*xyz)
        return o

    def item(self, name, label="", parent=None, thick=True, image=None, sheet=None, **flags):
        """One of Minecraft's items, or your own: `image` is a square picture of it, see-through around it. A blade has its handle in the lower left corner.

        Another picture from a frame on: key(f, "instant", item_name="water_bucket"). For your own: sheet=(columns, rows) cuts `image` into equal pictures, key item_slot, which counts from 0 as you read.
        """
        if image:
            if sheet and (wrong := [f"{a} / {n}" for a, n in zip(Image.open(image).size, sheet) if n < 1 or a % n]):
                raise ValueError(f"{Path(image).name} can't be cut into {sheet[0]} columns and {sheet[1]} rows: {' and '.join(wrong)} is not a whole number of pixels")
            flags["tex"], label = self._resource("itemsheet", image, item_sheet_size=list(sheet)) if sheet else self._resource("texture", image), label or name
        which = {"slot": 0} if sheet else {"name": "item/stick" if image else _item(name)}  # with a name, a sheet begins with some other of its pictures
        return Obj(self, "item", label or which.get("name", ""), parent,
                   temp=self._temp("item", item={**TEX, **which, "3d": thick, **flags}))

    def shape(self, kind, label="", parent=None, image=None, **shape):
        """cube, cone, cylinder, sphere or surface (a flat card). `image` is a picture to put on it: a poster, a sign, a screen."""
        if image:
            shape["tex"] = self._resource("texture", image)
        return Obj(self, kind, label or kind, parent, temp=self._temp(kind, shape=shape))

    def text(self, words, label="", parent=None, face_camera=False, thick=False, font=None):
        """`font` is a .ttf or .otf file; without it, Minecraft's own letters."""
        temp = self._temp("text", text={"font": self._resource("font", font) if font else "default", "3d": thick, "face_camera": face_camera})
        o = Obj(self, "text", label or words, parent, temp=temp, text=words)
        o.last["TEXT"] = words
        return o

    def camera(self, label="camera", parent=None):
        """The film camera. Cut with ease="instant" on the last key of a shot.

        parent: a mob, body part or folder it rides on; look() then counts from there, in its directions. Of several cameras the one made last films, for as long as it is visible: make the plain one first.
        """
        o = Obj(self, "camera", label, parent)
        self.data["project"].setdefault("view_main_camera", o.id)
        return o

    def light(self, label="light", spot=False, parent=None):
        return Obj(self, "spotlight" if spot else "pointlight", label, parent)

    def folder(self, label, parent=None):
        return Obj(self, "folder", label, parent)

    def impact(self, cam, frame, fighters, at, white=1, lines=6, push=0):
        """The flash of a heavy blow: `white` frames of white, `lines` frames of white figures on black with lines that run to the point `at`, then the colours again. Returns the frame they are back at.

        fighters: the folder both of them are in, and nothing else. For these frames it is lifted into the empty sky, with the camera, so the set is gone. The camera needs a key before `frame`, and stands still from there. push=.2: over the lines it glides a fifth of the way to the blow.
        """
        from .check import _turn, eye  # here, because check needs the config only
        if cam.d["parent"] != "root":
            raise ValueError("the flash needs a camera that hangs on nothing: cut to p.camera() before the blow")
        old, over = {k: cam.last.get(k, v) for k, v in dict(POS_X=0, POS_Y=0, POS_Z=0, CAM_COLOR_CORRECTION=False, CAM_CONTRAST=0, CAM_BRIGHTNESS=0, CAM_SATURATION=1).items()}, frame + white + lines
        for o in (cam, fighters):
            o.key(frame - 1, "instant")
        place, ahead = eye([(0, cam.last)], 0)
        way = np.subtract(at, place)
        deep = way @ ahead
        if deep < 1:
            raise ValueError(f"the point {tuple(at)} of the blow is behind the camera")
        far = deep + 300  # behind the fighters
        wide, high = self.data["project"]["video_width"], self.data["project"]["video_height"]
        size = 4.4 * far * math.tan(math.radians(cam.last.get("CAM_FOV", 45)) / 2) * max(1, wide / high)
        card = self.shape("surface", "impact").set(shadows=False, ssao=False, fog=False, backfaces=True)
        next(t for t in self.data["templates"] if t["id"] == card.d["temp"])["shape"]["tex"] = self._made("impact lines.png", _burst(), "texture")
        card.key(0, "instant", visible=False, emissive=1, sca_x=size / B, sca_z=size / B)
        for i, f in enumerate(range(frame + white, over, 2)):  # another turn of the picture every 2 frames, so that the lines are alive
            turn = cam.last.get("ROT_X", 0), 137 * i % 360, cam.last.get("ROT_Z", 0)
            x, y, z = place + way * far / deep - _turn(*turn) @ (0, 0, size / 2)
            card.key(f, "instant", visible=True, pos_x=float(x), pos_y=float(y), pos_z=float(z) + LIFT, rot_x=turn[0], rot_y=turn[1], rot_z=turn[2])
        card.key(over, "instant", visible=False)
        z = fighters.last.get("POS_Z", 0)
        fighters.key(frame, "instant", pos_z=z + LIFT).key(over, "instant", pos_z=z)
        flat = dict(pos_z=old["POS_Z"] + LIFT, cam_color_correction=True, cam_saturation=0)
        cam.key(frame, "instant", **flat, cam_contrast=0, cam_brightness=1)
        cam.key(frame + white, "linear" if push else "instant", cam_contrast=8, cam_brightness=3.86)  # everything that is not quite black turns white
        if push:
            cam.key(over - 1, "instant", **{f"pos_{a}": float(cam.last.get(f"POS_{a.upper()}", 0) + push * w) for a, w in zip("xyz", way)})
        cam.key(over, "instant", **{k.lower(): v for k, v in old.items()})
        return over

    def sky(self, label="sky"):
        """Keyframes for sky, sun, fog and weather (BG_... values)."""
        sky = Obj(self, "background", label)
        sky.last["BG_WIND_STRENGTH"] = .5 + OFF  # .5 is what it takes without a key
        return sky

    def particles(self, preset, label="", parent=None, size=1, **changes):
        """A preset from Mine-imator's Particles folder. Key spawn=True to start, spawn=False to stop, clear=True to remove.

        `size` scales the pieces themselves; sca_x and so on only spread them. `changes` are preset settings, such as
        spawn_amount or bounding_box_ground_z (where they land).
        """
        f = json.loads((app() / f"Particles/{preset}.miparticles").read_text(encoding="utf-8-sig"))
        d, ids = f["particles"], {}
        for t in f.get("templates", []):  # blocks the preset throws around
            ids[t["id"]] = t["id"] = self.new_id()
            self.data["templates"].append(t)
        for t in d["types"]:
            t["id"] = self.new_id()
            for k in ("scale", "scale_random_min", "scale_random_max", "scale_add"):
                t[k] = t.get(k, 0) * size
            if t.get("temp") in ids:
                t["temp"] = ids[t["temp"]]
        d.update(changes)
        return Obj(self, "particles", label or preset, parent, temp=self._temp("particles", particles=d))

    def _resource(self, type_, path, **fields):
        """Id of a file that save() copies into the project folder."""
        path = Path(path)
        if not path.is_file():
            raise ValueError(f"no file {path}")
        if self.files.setdefault(path.name, (path, None))[0] != path:
            raise ValueError(f"two different files are called {path.name}: rename one")
        if self.files[path.name][1] is None:
            r = {"id": self.new_id(), "type": type_, "filename": path.name, "material_format": 0, **fields}
            self.data["resources"].append(r)
            self.files[path.name] = (path, r["id"])
        return self.files[path.name][1]

    def _made(self, name, data, type_=None):
        """The same for a file made here, from its bytes."""
        if self.files.setdefault(name, (data, None))[0] != data:
            raise ValueError(f"two different files are called {name}: rename one")
        if type_ and self.files[name][1] is None:
            r = {"id": self.new_id(), "type": type_, "filename": name, "material_format": 0}
            self.data["resources"].append(r)
            self.files[name] = (data, r["id"])
        return self.files[name][1]

    def pack(self, path):
        """Use a Minecraft resource pack (.zip) on everything made so far that has the standard textures; call it last."""
        res = self._resource("pack", path)
        for t in self.data["templates"]:
            for d in (t, *(t[k] for k in ("block", "item") if isinstance(t.get(k), dict))):
                for k in ("tex", "model_tex"):
                    if d.get(k) == "default":
                        d[k] = res

    def glow(self, thing, pack=None, dim=.4, slight=.5, extra=None):
        """Let only the shining pixels of a building or block shine: the eyes of a jack o'lantern, the cracks in magma, the specks in sculk.

        `thing` comes from p.world(), p.scenery() or p.block(). Gives back the shining part, a copy in the same place. To switch it off: key(f, "instant", emissive=0, glow_color="#000000", mix_color="#000000", mix_percent=.8).
        It lights up nothing around it: put lamps there. pack: the same texture pack as in p.pack(). dim: how dark the rest of a lamp is. slight: strength of redstone, sculk and the like.
        extra: more textures, as {"diamond_ore": "stone"}: what differs from stone shines.
        """
        from . import glow
        below, tl = {thing.id}, thing.d
        for t in self.data["timelines"]:  # some buildings come in folders
            if t["parent"] in below and "temp" not in tl:
                below.add(t["id"])
                tl = t if t["type"] == "scenery" else tl
        temp = next((t for t in self.data["templates"] if t["id"] == tl.get("temp") and t["type"] in ("scenery", "block")), None)
        if temp is None or temp["block"]["tex"] != "default":
            raise ValueError(f"{thing.d['name']}: glow() is for a world, scenery or block, once each and before p.pack()")
        rest, only = (self._made(f"glow {name} {zlib.crc32(b):08x}.zip", b, "pack") for name, b in zip(("off", "on"), glow.packs(pack, dim, slight, extra)))
        copy = self._temp(temp["type"], **{k: v for k, v in temp.items() if k not in ("id", "type", "name")} | {"block": {**temp["block"], "tex": only}})
        temp["block"]["tex"] = rest
        o = Obj(self, tl["type"], f"{tl['name']} glow", SimpleNamespace(id=tl["id"]), temp=copy)
        return o.set(glow=True).at(0, 0, 0, emissive=1)

    def sound(self, path, frame=0, volume=1.0, pitch=1.0, start=0, length=None, fade=.1):
        """`path` is a sound file of your own, or one of Minecraft's as "minecraft:mob/villager/no1", taken from the game on this PC.

        `start` and `length` (seconds of the file) take a piece out of a long one, music too; it comes and goes over `fade` seconds.
        """
        game = str(path).startswith("minecraft:")
        source = sound_file(path)
        label = f"mc_{str(path).removeprefix('minecraft:').removesuffix('.ogg').replace('/', '_')}" if game else source.stem
        if start or length:
            res = self._made(f"{label}_{start}_{length}_{fade}.ogg", _piece(source, start, length, fade), "sound")
        elif game:
            res = self._made(f"{label}.ogg", source.read_bytes(), "sound")
        else:
            res = self._resource("sound", path)
        return Obj(self, "audio", Path(path).stem).key(frame, "linear", sound_obj=res, sound_volume=volume, sound_pitch=pitch)

    def undo(self):
        """The scene as it was keyed, without what save() worked out for riders, legs, hair and clothes: the next save() does that anew, with all that has come until then."""
        for o, frames in self.swung:
            o.d["keyframes"] = frames
        self.swung = []

    def save(self, folder=None):
        self.undo()
        before = [(o, dict(o.last), {f: dict(v) for f, v in o.d["keyframes"].items()}) for o in self.objects]
        try:
            for w in sorted(self.worn, key=lambda w: getattr(w, "after", 0)):  # hair and clothes move with what is keyed by now, and new legs with where getting on put the old ones
                w.swing()
        finally:
            for o, last, _ in before:
                o.last = last  # who goes on acting goes on from his own pose
            self.swung = [(o, frames) for o, _, frames in before if frames != o.d["keyframes"]]
        places = {}
        for t in sorted(self.data["timelines"], key=lambda t: t["parent_tree_index"]):  # who got a new parent left a gap, and two with the same number end up in the wrong place
            t["parent_tree_index"] = places[t["parent"]] = places.get(t["parent"], -1) + 1
        out = Path(folder or app() / "Projects") / self.name
        out.mkdir(parents=True, exist_ok=True)
        for name, (src, _) in self.files.items():
            (out / name).write_bytes(src) if isinstance(src, bytes) else shutil.copy2(src, out / name)
        f = out / f"{self.name}.miproject"
        # only in the file, not in the scene: legs with one more joint are worked out from these keys, and saved twice it is the same film
        rows = [{**t, "keyframes": {k: {**v, "POS_X": round(v.get("POS_X", 0) + aside, 4)} if v.get("VISIBLE", True) else v for k, v in t["keyframes"].items()}} if (aside := self.inwards.get(t["id"])) else t for t in self.data["timelines"]]
        f.write_text(json.dumps({**self.data, "timelines": rows}, indent="\t"), encoding="utf-8")
        return f


@functools.cache
def sound_file(path):
    """The file of a sound: your own, or one of Minecraft's as "minecraft:mob/villager/no1"."""
    if not str(path).startswith("minecraft:"):
        return Path(path)
    name, sounds = str(path).removeprefix("minecraft:").removesuffix(".ogg"), game_sounds()
    if name not in sounds:
        raise ValueError(f"Minecraft has no sound {name}; nearest: {', '.join(difflib.get_close_matches(name, sounds, 6, .4))}")
    return sounds[name]


def loudness(path, step, start=0, length=None):
    """How loud a sound is in every `step` seconds, 0 to 1."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(start), *(["-t", str(length)] if length else []), "-i", str(sound_file(path)), "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                       capture_output=True, stdin=subprocess.DEVNULL, creationflags=HIDE)
    n = max(1, round(8000 * step))
    a = np.frombuffer(r.stdout, "<i2").astype(float)
    if r.returncode or not len(a):
        raise ValueError(f"ffmpeg could not read {path}: {r.stderr.decode(errors='replace')[-300:]}")
    a = np.sqrt((np.pad(a, (0, -len(a) % n)).reshape(-1, n) ** 2).mean(1))
    return a / max(a.max(), 1)


def _piece(source, start, length, fade):
    """A piece of a sound file as .ogg, faded in and out."""
    if not Path(source).is_file():
        raise ValueError(f"no file {source}")
    if length is not None and length < 2 * fade:
        raise ValueError(f"length={length} is too short for fading in and out over {fade} s")
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "piece.ogg"
        # turned round to fade the end, so that it also works without knowing how long the file is
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(start), *(["-t", str(length)] if length else []), "-i", str(source), "-vn",
                            "-af", f"afade=d={float(fade)},areverse,afade=d={float(fade)},areverse", "-c:a", "libvorbis", "-q:a", "5", "-bitexact", str(out)],
                           capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL, creationflags=HIDE)
        if r.returncode or not out.is_file():
            raise ValueError(f"ffmpeg could not cut {source}: {r.stderr[-300:]}")
        return out.read_bytes()


def _backdrop(floor=10, curve=5, high=20, steps=16):
    """The round wall and floor of studio(), in blocks, as mesh.read() gives a shape: places, normals, places on the picture, the picture. Open to the front."""
    a = np.radians(np.linspace(0, 90, steps))
    r = np.concatenate(([0, floor], floor + curve * np.sin(a[1:]), [floor + curve]))
    z = np.concatenate(([0, 0], curve * (1 - np.cos(a[1:])), [high]))
    lean = np.concatenate(([0, 0], a[1:], [np.pi / 2]))  # of the normal, from up to inwards
    quads = []
    for i in range(len(r) - 1):
        turns = np.radians(np.linspace(0, 360, 73) if i == 0 else np.linspace(-30, 210, 49))  # from the figure's left over the back to its right
        for t, u in zip(turns, turns[1:]):
            corner = lambda j, w: ((r[j] * np.cos(w), -r[j] * np.sin(w), z[j]), (-np.sin(lean[j]) * np.cos(w), np.sin(lean[j]) * np.sin(w), np.cos(lean[j])))
            quads += [corner(i, t), corner(i + 1, t), corner(i + 1, u), corner(i, t), corner(i + 1, u), corner(i, u)]
    place, normal = (np.array(q) for q in zip(*quads))
    return place, normal, np.full((len(place), 2), .5), Image.new("RGBA", (16, 16), (168, 166, 168, 255))


@functools.cache
def _burst(size=2048, lines=170):
    """The picture of impact(): white wedges on black, from the edge to near the middle, where they end in points."""
    rng, n = np.random.default_rng(5), 8192
    start = np.full(n, 9.0)  # for every direction, how far from the middle the white begins
    for middle, half, r in zip(rng.integers(0, n, lines), rng.uniform(3, 17, lines), rng.uniform(.05, .16, lines)):
        off = np.arange(-int(half), int(half) + 1)
        start[(middle + off) % n] = np.minimum(start[(middle + off) % n], r + .1 * np.abs(off) / half)
    y, x = np.mgrid[:size, :size] - (size - 1) / 2
    white = np.hypot(x, y) / size > start[(np.arctan2(y, x) / (2 * np.pi) * n).astype(int) % n]
    out = io.BytesIO()
    Image.fromarray(white).convert("RGB").save(out, "PNG")
    return out.getvalue()


def look(src, dst, roll=0):
    """Camera values: stand at src, look at dst."""
    dx, dy, dz = (b - a for a, b in zip(src, dst))
    return {"pos_x": src[0], "pos_y": src[1], "pos_z": src[2],
            "rot_x": -math.degrees(math.atan2(dz, math.hypot(dx, dy))), "rot_y": roll,
            "rot_z": math.degrees(math.atan2(dx, dy))}


def hop(a, b, height):
    """For Obj.curve: a jump from point a to point b, rising `height` above the straight line."""
    def at(t):
        x, y, z = (p + (q - p) * t for p, q in zip(a, b))
        return {"pos_x": x, "pos_y": y, "pos_z": z + 4 * height * t * (1 - t)}
    return at
