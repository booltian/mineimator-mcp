"""Hands for every body with arms: the end of the arm is cut off its skin and comes back as a palm with fingers, in the skin's own pixels.

    h = Hands(steve)                     # the end of the arm cut into four fingers; shut, it is the arm's own square with a hole for a handle. fingers=3, or 1 for a mitten
    h = Hands(steve, style="spread")     # grown out of the arm and as wide as it: fingers with gaps, that fold into the end of the arm
    h = Hands(steve, longer=1)           # arms one pixel longer, up to 4: a piece of forearm more above the hand
    h.pose(24, "point", "right").pose(60, "fist")
    h.hold("right", p.item("diamond_sword"))
    sword = h.both(p.item("diamond_sword"))   # in both hands: key only the sword, the arms follow
"""
import io
import json
import math
import zipfile
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

from .check import _turn, keys
from .config import assets_dir

K = 8  # points of the new pictures per pixel of the skin

# each finger from the thumb's side on: (curl at the knuckle, bend in the middle); the thumb: (away from the fingers, in front of the palm, bend across the fingers); how far the fingers fan out
HANDS = {
    "relaxed": ((14, 22), (18, 26), (22, 30), (26, 34), (-26, 14, 14), .3),
    "open": ((0, 0), (0, 0), (0, 0), (0, 0), (-58, 0, -4), 1),
    "fist": ((90, 98), (90, 98), (90, 98), (90, 98), (0, 74, 78), 0),
    "point": ((0, 0), (90, 98), (90, 98), (90, 98), (0, 74, 78), 0),
    "grip": ((72, 92), (72, 92), (72, 92), (72, 92), (0, 62, 76), 0),
    "thumbs_up": ((90, 98), (90, 98), (90, 98), (90, 98), (-92, 0, 0), 0),
    "claw": ((32, 62), (32, 62), (32, 62), (32, 62), (-45, 30, 40), .9),
    "two": ((0, 0), (0, 0), (90, 98), (90, 98), (0, 74, 78), 1.4),
    "press": ((0, 24), (0, 24), (0, 24), (0, 24), (0, 0, 0), .5),  # up along what the arm pushes against: Hands.press()
}
# in quarters of the hand's width: its boxes (thick to, from, to, counted down from the wrist), how thick a finger is, how long up to its middle and from there, gap between
# two fingers, and the thumb: thick, long up to its joint and from there, where it begins (from the outer side, down from the wrist, back from the front edge). thumbs, curls: where they differ
# from HANDS. full: poses in which the hole for a handle is filled, so that the hand looks like Minecraft's own from every side. start: the fingers begin below the end of the hand, so far from its outer side. grip: where a handle lies, from the palm out and up from the knuckles
SHAPES = {
    "spread": dict(wide=1.04, palm=((3.98, -.3, 1.9), (1.7, 1.8, 4.1)), finger=(1.12, 1.95, 1.5), gap=.2, thumb=(1.12, 1.6, 1.0), root=(3.42, 1.3, .5),
                   thumbs={"relaxed": (-34, 0, 18), "open": (-72, 0, 8), "fist": (24, 0, 50), "point": (24, 0, 50), "two": (24, 0, 50), "grip": (18, 0, 46), "claw": (-52, 0, 34)}),
    "block": dict(wide=1, palm=((4, 0, 1), (1, .9, 2)), finger=(1, 2, 1.5), gap=0, start=0, grip=(.5, 1), thumb=(1, 1, 2), root=(3.49, 1.5, .51),
                  thumbs={"open": (-55, 0, 20), "claw": (-50, 0, 60), **dict.fromkeys(("relaxed", "fist", "point", "two", "grip"), (12, 0, 78))}, curls=dict.fromkeys(("relaxed", "fist", "grip"), (90, 90)), full=("relaxed", "fist")),
}
LONG = {4: (.92, 1, .95, .8), 3: (.95, 1, .86), 2: (1, .92), 1: (1,)}  # no two fingers of a hand are the same length


class Box:
    """A box and its place on a picture, the way Minecraft wraps them. In the model's own directions: x to the mob's left, y up, z to the front."""

    def __init__(self, low, high, uv):
        self.low, self.high, self.uv = np.array(low, float), np.array(high, float), uv
        self.size = self.high - self.low

    def sides(self):
        """Per side: left edge, upper edge, width, height on the picture, and what brings a point (across, down) on it to a place in space."""
        (x0, y0, z0), (x1, y1, z1), (u, v) = self.low, self.high, self.uv
        w, h, d = self.size
        return {"front": (u, v, w, h, lambda a, b: (x0 + a, y1 - b, z1)), "back": (u + w + d, v, w, h, lambda a, b: (x1 - a, y1 - b, z0)),
                "right": (u - d, v, d, h, lambda a, b: (x0, y1 - b, z0 + a)), "left": (u + w, v, d, h, lambda a, b: (x1, y1 - b, z1 - a)),
                "top": (u, v - d, w, d, lambda a, b: (x0 + a, y1, z0 + b)), "bottom": (u + w, v - d, w, d, lambda a, b: (x0 + a, y0, z0 + b))}

    def spot(self, side, at):
        """Where on the picture a place in space is, or the nearest one on that side."""
        (x0, y0, z0), (x1, y1, z1) = self.low, self.high
        x, y, z = np.clip(at, self.low + .01, self.high - .01)
        left, up = self.sides()[side][:2]
        a, b = {"front": (x - x0, y1 - y), "back": (x1 - x, y1 - y), "right": (z - z0, y1 - y), "left": (z1 - z, y1 - y), "top": (x - x0, z - z0), "bottom": (x - x0, z - z0)}[side]
        return left + a, up + b


def build(mob, name, parts, parent):
    """A small model on a body part, painted pixel by pixel. `parts` is a tree of {name, position, boxes: [(low, high, pixel)], parts, bend}; pixel(side, place) gives a colour.

    Boxes are in the place they have on the body at rest, counted from the body part.
    """
    pics, shelf = [], [0, 0, 0]

    def make(part, origin):
        here, shapes = origin + part["position"], []
        for low, high, pixel in part["boxes"]:
            w, h, d = np.subtract(high, low)
            if shelf[0] + 2 * (w + d) > 63:
                shelf[:] = [0, shelf[1] + shelf[2] + .5, 0]
            box = Box(low, high, (shelf[0] + d, shelf[1] + d))
            shelf[0], shelf[2] = shelf[0] + 2 * (w + d) + .5, max(shelf[2], h + d)
            pics.append((box, pixel))
            shapes.append({"type": "block", "from": (box.low - here).tolist(), "to": (box.high - here).tolist(), "uv": list(map(float, box.uv))})
        return {"name": part["name"], "position": list(map(float, part["position"])), "shapes": shapes, "parts": [make(q, here) for q in part.get("parts", ())], **{k: part[k] for k in ("bend",) if k in part}}
    tree = [make(q, np.zeros(3)) for q in parts]
    size = 64 if shelf[1] + shelf[2] <= 64 else 128
    out = np.zeros((size * K, size * K, 4), np.uint8)
    for box, pixel in pics:
        for side, (u, v, w, h, place) in box.sides().items():
            for row in range(int(v * K), int(np.ceil((v + h) * K))):
                for col in range(int(u * K), int(np.ceil((u + w) * K))):
                    out[row, col] = (*pixel(side, np.array(place(min(max((col + .5) / K - u, 0), w), min(max((row + .5) / K - v, 0), h)))), 255)
    b = io.BytesIO()
    Image.fromarray(out).save(b, "PNG")
    stem = f"{name.replace(' ', '_')}_{mob.id[:8].lower()}"
    return mob.p._own_model(stem + ".mimodel", {"name": name, "texture": stem + ".png", "texture_size": [size, size], "parts": tree}, {stem + ".png": b.getvalue()}, name, parent)


def colour(boxes, source, k, side, at):
    """What the skin shows at a place on one side of a body part, the clothes over the skin."""
    c = np.zeros(3)
    for box in boxes:
        u, v = box.spot(side, at)
        got = source[min(int(v * k), source.shape[0] - 1), min(int(u * k), source.shape[1] - 1)]
        c = got[:3] * (got[3] / 255) + c * (1 - got[3] / 255)
    return c


def dress(limb, name, picture):
    """Give one body part a skin of its own, all through the film."""
    limb.p.undo()
    b = io.BytesIO()
    Image.fromarray(picture).save(b, "PNG")
    limb.last["TEXTURE_OBJ"] = limb.p._made(f"{name}_{limb.id[:8].lower()}.png", b.getvalue(), "skin")  # a body part ignores any other type, without a word
    for key in limb.d["keyframes"].values():
        key["TEXTURE_OBJ"] = limb.last["TEXTURE_OBJ"]
    if not limb.d["keyframes"]:
        limb.key(0, "instant")  # it only carries the picture, so no slow move from here to the first pose


def turned_round(boxes, img, k):
    """The picture of a body part that looks the same when the part is turned back to front: front and back, and left and right, change places."""
    old = np.array(img)
    new = old.copy()
    for box in boxes:
        at = {side: (slice(round(v * k), round((v + h) * k)), slice(round(u * k), round((u + w) * k))) for side, (u, v, w, h, _) in box.sides().items()}
        for here, there in (("front", "back"), ("back", "front"), ("left", "right"), ("right", "left")):
            new[at[here]] = old[at[there]]
        for end in ("top", "bottom"):
            new[at[end]] = old[at[end]][::-1, ::-1]
    return new


class Turned:
    """The hind legs of a cow or a wolf. Mine-imator bends them forwards only, so ride() turns them back to front while they move: for as long as one is turned it wears a picture that is turned as well, and nobody sees it.

    shortcut: a leg that somebody gave a picture of its own keeps that and is seen turning, turn that one as well when a film needs it."""
    after = 2  # p.save() does this last of all: Joints steps back from a leg that wears a picture

    def __init__(self, mob):
        self.mob = mob
        mob.p.worn.append(self)

    def swing(self):
        mob, bare, (kind, parts, skin) = self.mob, None, body_of(self.mob)
        temp = next(t for t in mob.p.data["templates"] if t["id"] == mob.d["temp"])
        for name in (n for n in mob.legs.names if n in mob.legs.turned):
            ks = [v for _, v in keys(mob[name].d)]
            if any(v.get("TEXTURE_OBJ") not in (None, *mob.legs.pictures) for v in ks):
                continue
            if turned := [v for v in ks if v.get("VISIBLE", True) and _turn(*(v.get(f"ROT_{a}", 0) for a in "XYZ"))[0, 0] < 0]:  # its left side is on the right
                boxes, *more = skin(parts[name])
                if len(boxes) > 1 and mob[name].d["temp"] == mob.d["temp"]:  # a wolf's collar is a layer over its legs as well, without a pixel there. The picture would be painted on that one too, in the colour of the collar
                    bare = bare or mob.p._temp("char", **{k: v for k, v in temp.items() if k not in ("id", "type")} | {"model": {**temp["model"], "state": {**temp["model"]["state"], "collar": "none"}}})
                    mob[name].d["temp"] = bare
                b = io.BytesIO()
                Image.fromarray(turned_round(boxes, *more)).save(b, "PNG")
                picture = mob.p._made(f"{kind}_turned_{zlib.crc32(b.getvalue()):08x}.png", b.getvalue(), "skin")
                mob.legs.pictures.add(picture)
                for v in turned:
                    v["TEXTURE_OBJ"] = picture


def body_of(mob):
    """The mob's name, its body parts as {name: part}, each with its `owner`, and skin(part) -> its boxes and their picture, clothes and all, and the picture's points per pixel."""
    from .scene import _find, _model_file, _picture_of
    p = mob.p
    temp = next(t for t in p.data["templates"] if t["id"] == mob.d["temp"])
    name, state = temp["model"]["name"], temp["model"]["state"]
    asset = _find("characters", name)
    model = json.loads((assets_dir() / "models/character" / _model_file(asset, state)).read_text(encoding="utf-8-sig"))
    parts, todo = {}, [(q, None) for q in model["parts"]]
    while todo:
        q, owner = todo.pop(0)
        parts[q["name"]] = {**q, "owner": owner}
        todo += [(r, q["name"]) for r in q.get("parts", [])]
    hidden = {d for k, options in asset.get("states", {}).items() for o in options if isinstance(o, dict) and o["value"] == state.get(k) for d in (*o.get("shape_hide", ()), *o.get("hide", ()))}
    given = next((source for source, i in p.files.values() if i and i == temp["model_tex"]), None)

    def picture(shape):
        file = _picture_of(shape, model, asset, state)
        if isinstance(given, Path) and given.suffix.lower() == ".zip":  # after p.pack()
            with zipfile.ZipFile(given) as z:
                inside = f"assets/minecraft/textures/{file.relative_to(assets_dir() / 'textures').as_posix()}"
                return z.read(inside) if inside in z.namelist() else file
        return given or file

    def skin(part, more=()):
        boxes, img, k = [], None, 1
        for s in sorted((s for s in (*part.get("shapes", []), *more) if s["type"] == "block" and s.get("description") not in hidden), key=lambda s: s.get("inflate", 0)):
            source = picture(s)
            pic = Image.open(io.BytesIO(source) if isinstance(source, bytes) else source).convert("RGBA")
            at = np.array(s.get("position", (0, 0, 0)), float)
            box = Box(at + s["from"], at + s["to"], s["uv"])
            if img is None:
                img, k = pic, pic.width / model["texture_size"][0]
            else:  # clothes and glowing eyes are pictures of their own: one picture for all, since a part can only be given one
                for u, v, w, h, _ in box.sides().values():
                    img.alpha_composite(pic.crop([round(c * pic.width / model["texture_size"][0]) for c in (u, v, u + w, v + h)]).resize((round(w * k), round(h * k)), Image.NEAREST), (round(u * k), round(v * k)))
            boxes.append(box)
        if img and img.width * model["texture_size"][1] != img.height * model["texture_size"][0]:
            raise ValueError(f"the skin is {img.width}x{img.height}: an old one, it has to be converted to 64x64 first")
        return boxes, img, k
    return name, parts, skin


def _arms(mob):
    """The mob's two arms, and the boxes and the picture of each."""
    name, parts, skin = body_of(mob)
    out = {}
    for side in ("right", "left"):
        part = parts.get(f"{side}_arm", {})
        boxes, img, k = skin(part)
        size = boxes[0].size if boxes else (1, 0, 1)
        if size[1] < 2.5 * max(size[0], size[2]) or name == "ender_dragon":  # none, or wings, paws and sticks
            raise ValueError(f"a {name} has no arms to put hands on")
        out[side] = part, boxes, img, k
    return out


def _angles(r):
    """rot_x, rot_y, rot_z of a turn: _turn() backwards."""
    return [math.degrees(v) for v in (-math.asin(max(-1, min(1, r[2, 1]))), math.atan2(r[2, 0], r[2, 2]), math.atan2(r[0, 1], r[1, 1]))]


def _rest(part):
    """How a part is turned by itself, as a tail, the neck of a horse or a spider's leg. Mine-imator turns and moves it from there, along its own directions: its keys are not added to these angles."""
    side, up, front = part.get("rotation") or (0, 0, 0)
    return _turn(side, front, up)


def _aim(part, turn):
    """rot_x, rot_y, rot_z that bring a part to this turn, seen from what it hangs on."""
    return _angles(_rest(part).T @ turn)


def _unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def bend_to(way, elbow, upper, lower):
    """The turn of an arm and the bend of its elbow that bring its end `way` from the shoulder, the elbow towards `elbow`; and how far that is out of reach. All in units, in the directions of the body."""
    far = np.linalg.norm(way)
    d = min(max(far, abs(upper - lower) + .5), upper + lower - .01)
    line = _unit(way)
    out = _unit(elbow - line * (elbow @ line))
    along = (upper ** 2 - lower ** 2 + d ** 2) / (2 * d)
    down = (line * along + out * math.sqrt(max(0, upper ** 2 - along ** 2))) / upper  # from the shoulder to the elbow
    front = _unit(line - down * (line @ down))  # the side the elbow bends to
    bend = math.degrees(math.acos(max(-1, min(1, (d ** 2 - upper ** 2 - lower ** 2) / (2 * upper * lower)))))
    return np.column_stack((np.cross(front, -down), front, -down)), bend, far - d


def _around(axis, angle):
    """The turn by an angle around a line; without a line, forwards and up."""
    x, y, z = _unit(axis) if np.linalg.norm(axis) > 1e-6 else (1, 0, 0)
    k = np.array(((0, -z, y), (z, 0, -x), (-y, x, 0)))
    return np.eye(3) + math.sin(angle) * k + (1 - math.cos(angle)) * k @ k


class Stiff:
    """An arm or leg that points at something and never bends, as in old block animations. Nothing to key: p.save() works it out in every frame, whatever the body does.

        Stiff(grubb, "right_arm", balloon, 20, 96)

    target: any object, folder or body part (fenn["head"]), or a folder that hangs on one. From `first` on the limb swings there in `over` frames, from `last` on back to your own keys.
    The hand reaches what is 10 from the shoulder (11 with Hands(longer=1)), the foot 12 from the hip. After save(), `miss` says for every frame how far the target is from the hand: above 0 too far away, below 0 the hand goes through it.
    """
    def __init__(self, mob, limb, target, first=0, last=None, over=6):
        if last is not None and last < first:
            raise ValueError(f"the {limb} lets go at {last}, before it starts at {first}")
        self.mob, self.name, self.limb, self.target, self.first, self.last, self.over = mob, limb, mob[limb], target, first, last, over
        mob.p.worn.append(self)

    def swing(self):
        from .wear import _ease, _turns, places, stand, track  # here, because wear needs this file
        p, ks, parts = self.mob.p, keys(self.limb.d), body_of(self.mob)
        if any("IK_TARGET" in k for _, k in ks):
            raise ValueError(f"the {self.name} has an ik_target already: take that or Stiff, not both")
        end = last_frame(p) if self.last is None else self.last + self.over
        own = [f for f, _ in ks]
        start, end = max((f for f in own if f <= self.first), default=self.first), min((f for f in own if f >= end), default=end)  # from key to key, so that the eases of your own keys stay
        n = end + 1
        where, size = places(self.mob, n)
        body, joint = where[f"{parts[1][self.name]['owner']}'"][0], where[self.name][1]
        way = np.einsum("fji,fj->fi", body, stand(p, self.target.d, n)[1] - joint) / size[:, None]
        self.miss = np.linalg.norm(way, axis=1) + parts[2](parts[1][self.name])[0][0].low[1] - getattr(self.limb, "longer", 0)
        ramp = lambda f: _ease("easeinoutsine", np.clip((np.arange(n) - f) / max(self.over, 1e-6), 0, 1))
        on = ramp(self.first) * (1 if self.last is None else 1 - ramp(self.last))
        names = {k for _, v in ks for k in v} - {"TRANSITION"}
        still = {k for k in names if any(isinstance(v.get(k), (str, bool)) for _, v in ks)}  # colours, pictures and switches: as they were
        moved = {k: track(ks, k, n, 1 if k.startswith(("SCA_", "ALPHA")) else 0) for k in names - still}
        turns, rows = _turns(ks, n), {}
        for f in range(start, n):
            down = _unit(way[f])
            aim = _around(np.cross((0, 0, -1), down), math.acos(max(-1, min(1, -down[2]))))
            rest = turns[f].T @ aim
            half = math.acos(max(-1, min(1, (np.trace(rest) - 1) / 2)))
            turn = turns[f] @ _around((rest[2, 1] - rest[1, 2], rest[0, 2] - rest[2, 0], rest[1, 0] - rest[0, 1]), half * on[f])
            now = next((v for g, v in reversed(ks) if g <= f), ks[0][1] if ks else {})
            rows[f] = {**{k: now[k] for k in still if k in now}, **{k: round(float(v[f] * (1 - on[f] if k.startswith("BEND_") else 1)), 4) for k, v in moved.items()},
                       **{f"ROT_{a}": round(v, 4) for a, v in zip("XYZ", _angles(turn))}, "TRANSITION": "linear"}
        keep = {f: v for f, v in rows.items() if not (start < f < end and rows[f - 1] == v == rows[f + 1])}
        if end in own:
            keep[end] = dict(ks)[end]
        self.limb.d["keyframes"] = {str(f): v for f, v in sorted({**dict(ks), **keep}.items()) if f in keep or not start <= f <= end}


def last_frame(p):
    return max(int(f) for t in p.data["timelines"] for f in t["keyframes"] if t["type"] != "audio")


# How Minecraft 26.3 holds a thing in the right hand: the middle of its picture, seen from the shoulder (aside, forwards, up), its turn and its size
FIST = {
    "tool": ((0, 6, -9.5), (0, 145, 90), .85), "rod": ((0, 6, -7.5), (0, -35, -90), .85), "bow": ((1, 0, -7.5), (1.7, 130.1, 99.9), .9),
    "crossbow": ((-2, 2.1, -13), (0, 120, 0), .9), "flat": ((0, 5, -9), (-90, 0, 180), .55), "spear": ((0, 4, -8), (0, 45, 90), (1.7, .85, 1.7)),
}
TOOLS = ("sword", "axe", "shovel", "hoe", "mace", "stick", "bone", "bamboo", "blaze_rod", "breeze_rod")
# And how it moves a spear, step by step: after which part of the time, rot_x of the arm, the middle of the picture forwards and up from the shoulder, how far that is tipped towards the fist, and how far it is rolled over
WAYS = {
    "rest": ((1, -44, 4, -8, 0, 0),),
    "charge": ((.5, -84, 3.5, -8.9, 35, 45), (.8, -54, 2.9, -11.9, 56, 72), (1, -74, 2.4, -16.4, 70, 90)),
    "stab": ((.05, 46, 4, -8, 0, 0), (.125, 16, 5.3, -9.7, 17.5, 0), (.2, -74, 3.4, -17.5, 70, 0), (.6, -74, 3.4, -17.5, 70, 0), (.8, -44, 4, -8, 0, 0)),
    "low": ((1, 0, 4, -8, 0, 0),), "upright": ((1, -80, 4, -8, 0, 0),),  # not in 26.3: the same grip on a hanging arm and on one that reaches forwards, as pictures of riding zombies show it
}
SPEARS = dict(wooden=(15, 13), stone=(14, 15), copper=(13, 17), iron=(12, 19), golden=(14, 19), diamond=(10, 21), netherite=(8, 23))  # ticks until it is level, and ticks of a stab


def _in_fist(who, side, middle, turn, size):
    """The keys of a thing in the fist: `middle` and `turn` as in FIST, for the right hand, the turn as a matrix."""
    mirror = np.diag((-1, 1, 1)) if side == "left" else np.eye(3)
    turn = mirror @ turn @ np.diag((1, np.linalg.det(mirror), 1))
    elbow = body_of(who)[1][f"{side}_arm"]["bend"]["offset"]  # what hangs on an arm counts from there
    spot = mirror @ middle - turn @ (0, 0, 8 * size[2]) - (0, 0, elbow)
    return {k: float(v) for k, v in zip(("pos_x", "pos_y", "pos_z", "rot_x", "rot_y", "rot_z", "sca_x", "sca_y", "sca_z"), (*spot, *_angles(turn), *size))}


def held(who, name, side="right", **item):
    """An item in the plain hand of a normal Minecraft arm, for a mob without `Hands`, as the game holds it: tools, spears, rods and sticks with bait, bows, crossbows, and small things like food. Returns the item.

    Not for a trident or a shield: they have a shape of their own in the hand.
    """
    kind = first if (first := name.split("_")[0]) in ("bow", "crossbow") else "rod" if name.endswith(("_on_a_stick", "fishing_rod")) else "tool" if name.endswith(TOOLS) else "spear" if name.endswith("_spear") else "flat"
    if kind == "spear":  # in the hand it has a longer picture of its own
        item.setdefault("image", assets_dir() / f"textures/item/{name}_in_hand.png")
    middle, turn, size = FIST[kind]
    thing = who.p.item(name, parent=who[f"{side}_arm"], **item).key(0, **_in_fist(who, side, middle, _turn(*turn), np.broadcast_to(size, 3)))
    if kind == "spear":
        thing.hold = who, side, SPEARS.get(first, SPEARS["iron"]), WAYS["rest"][0][2:]
    return thing


def wield(spear, frame, way):
    """The ways Minecraft holds a spear, for one from held(): "rest" points up at a slant, "charge" is level and points forwards, "stab" draws back, thrusts and comes to rest again; "low" is level beside the hip, on a hanging arm, "upright" stands on an arm that reaches forwards.

    It begins at `frame` and takes as long as in the game; at frame 0 he has it so from the start. Keys his arm, too. Returns the frame when he is there.
    """
    if way not in WAYS:
        raise ValueError(f"no way to hold a spear called {way!r}; there are {', '.join(WAYS)}")
    if not hasattr(spear, "hold"):
        raise ValueError("wield() takes a spear that held() put into a plain hand")
    (who, side, (level, stab), now), (_, turn, size) = spear.hold, FIST["spear"]
    arm, long = who[f"{side}_arm"], dict(charge=level, stab=stab).get(way, 5) * who.p.data["project"]["tempo"] / 20
    names, inwards = ("rot_x", "rot_y", "rot_z", "bend_angle_x"), (-10 if way == "upright" else 6) * (1 if side == "right" else -1)  # upright it would go through a rider's thigh
    steps = np.array([(0, *(arm.last.get(k.upper(), 0) for k in names), *now), *((part * long, x, 0, inwards, 0, *hold) for part, x, *hold in WAYS[way])])
    if frame == 0 and way != "stab":
        steps = steps[-1:]
        steps[0, 0] = 0
    for f in range(math.ceil(steps[-1, 0]) + 1):
        *angles, ahead, up, tip, roll = (float(np.interp(f, steps[:, 0], c)) for c in steps.T[1:])
        arm.key(frame + f, "linear", **dict(zip(names, angles)))
        spear.key(frame + f, "linear", **_in_fist(who, side, (0, ahead, up), _turn(tip, 0, 0) @ _turn(0, roll, 0) @ _turn(*turn), size))
    spear.hold = who, side, (level, stab), WAYS[way][-1][2:]
    return frame + f


class Hands:
    def __init__(self, mob, fingers=4, style="block", longer=0):
        if fingers not in LONG:
            raise ValueError(f"{fingers} fingers? There are hands with {', '.join(map(str, sorted(LONG)))}")
        if style not in SHAPES:
            raise ValueError(f"no hands in style {style!r}; there are {', '.join(SHAPES)}")
        if not isinstance(longer, (int, float)) or not 0 <= longer <= 4:
            raise ValueError(f"arms {longer!r} longer? From 0 to 4 pixels")
        self.shape, self.longer = SHAPES[style], longer
        self.p, self.mob, self.n, self.grip, self.weapon = mob.p, mob, fingers, {}, None
        self.trees = {}  # the pieces of each hand, as places() wants them
        self.arms = {}  # shoulder, how long down to the elbow and from there to the wrist, and how far the wrist is off the middle; as the body hangs, in the scene's directions
        self.hands = {side: self._make(side, *arm) for side, arm in _arms(mob).items()}
        self.now = dict.fromkeys(self.hands)
        self.pose(0, "relaxed", over=0)

    def _make(self, side, part, boxes, img, k):
        arm, m = boxes[0], 1 if side == "right" else -1  # m: which way the body is
        (x0, y0, z0), (x1, y1, z1), (thick, long, deep) = arm.low, arm.high, arm.size
        middle = (arm.low + arm.high) / 2
        c = self.shape
        t = min(max(c["wide"] * deep, 3.5), .45 * long) / 4  # a quarter of the hand: thin arms get big hands
        flat = min(1, thick / deep)  # an arm thinner than it is deep (alex, the golem) gets a hand as thin as itself, with shorter fingers
        wrist = y0 + round(3.3 * t)

        # the arm without its end, only on this arm
        source, bare = np.array(img), np.array(img)
        for box in boxes:
            for u, v, w, h, place in box.sides().values():
                for row in range(round(v * k), round((v + h) * k)):
                    for col in range(round(u * k), round((u + w) * k)):
                        if place((col + .5) / k - u, (row + .5) / k - v)[1] < wrist:
                            bare[row, col, 3] = 0
        limb = self.mob[f"{side}_arm"]
        limb.longer = self.longer  # for Stiff
        dress(limb, f"{side}_arm", bare)

        # the hand, in the colours of the end it replaces
        deep_in, first, tip = np.multiply(c["finger"], (t * flat, t * flat, t * (1 + flat) / 2))  # long enough to close around a handle
        palm, knuckle = c["palm"][-1][0] * t * flat, wrist - c["palm"][-1][2] * t - ("start" in c) * deep_in / 2  # where the fingers are
        back = middle[0] - m * 2 * t * flat  # its outer side
        scale = np.array([thick / (4 * t * flat), 1, deep / (4 * t)])

        def pixel(side_, at, seams=(), own=0):
            q = middle + (at - middle) * scale
            far = abs(at[1] - y0)  # what is longer than the arm was shows the same pixels again
            q[1] = y0 + (own - abs(far % (2 * own) - own) if own else far)
            c = colour(boxes, source, k, "bottom" if side_ == "top" else side_, q)  # the top is the shoulder, in the colour of the sleeve
            if side_ in ("right", "left", "bottom", "top") and any(0 <= at[2] - z < 1 / K for z in seams):
                c = c * .76 if c.sum() > 200 else c + 26  # a line between two fingers
            return tuple(int(v) for v in c)
        row = lambda n: np.mean([pixel(s, middle + (a, y0 + n + .5 - middle[1], a)) for s in ("front", "back", "right", "left") for a in (-1.5, -.5, .5, 1.5)], 0)
        own = next((n for n in (1, 2, 3) if abs(row(n) - row(0)).max() > 40), 4)  # so many rows are hand; above them a sleeve begins, or a piglin's leg above its hoof
        digit = lambda side_, at: pixel(side_, at, own=own)

        lined = lambda side_, at: pixel(side_, at, () if c["gap"] else [zb - 4 * t / self.n * (i + 1) for i in range(self.n - 1)], own)

        def block(a, b, low, high, front, end, look=pixel):
            return (min(a, b), low, front), (max(a, b), high, end), look
        joined = lambda axis, size, at=0: {"offset": at, "part": "lower", "axis": axis, "size": size, "detail": 2}
        fingers, wide, zb = [], 4 * t / self.n, middle[2] + 2 * t
        x = back + m * (c.get("start", 0) * t * flat + deep_in / 2)
        for i, much in enumerate(LONG[self.n]):
            f1 = zb - i * wide
            f0 = f1 - wide
            if c["gap"]:
                f0, f1 = f0 + c["gap"] * t / 2, f1 - c["gap"] * t / 2
            seams = () if c["gap"] or i == self.n - 1 else (f0,)  # one line between two fingers, none on the outside of the hand
            line = lambda side_, at, seams=seams: pixel(side_, at, seams, own)
            half, joint = deep_in / 2, knuckle - first * much
            half_way = (knuckle + joint) / 2  # one piece from the palm to here, one from here to its end: each bends in one place, so no corners stick out at the joints
            thin = .02 * (i + 1)  # no two faces in the same place, or they flicker
            fingers.append({"name": f"finger{i + 1}", "position": (x - middle[0], knuckle - wrist, (f0 + f1) / 2 - middle[2]), "bend": joined("z", deep_in),
                            "boxes": [block(x - half + thin, x + half + thin, half_way, knuckle + half, f0, f1, line)],
                            "parts": [{"name": f"tip{i + 1}", "position": (0, joint - knuckle, 0), "bend": joined("z", deep_in), "boxes": [block(x - half + thin, x + half + thin, joint - tip * much, half_way, f0, f1, line)]}]})
        fat, base, nail = (v * t for v in c["thumb"])
        root = np.array((back + m * c["root"][0] * t * flat, wrist - c["root"][1] * t, zb - c["root"][2] * t))  # in the side of the palm
        half = np.array((flat, 1, 1)) * fat / 2
        palms = [(far, up - 1.4 if thick < 3 * t * flat and down <= 1 else up, down) for far, up, down in c["palm"]]  # under a thin arm the hand needs a palm of its own
        hand = {"name": "hand", "position": (middle[0], wrist, middle[2]), "boxes": [],  # only what the fingers and the palm turn with
                "parts": [{"name": "palm", "position": (0, 0, 0), "boxes": [block(back, back + m * far * t * flat, wrist - down * t, wrist - up * t, zb - 4 * t + .01, zb - .01, lined if i else pixel) for i, (far, up, down) in enumerate(palms)]},
                          *fingers, *([{"name": "pad", "position": (0, 0, 0), "boxes": [block(back + m * .5 * t * flat, back + m * 2.4 * t * flat, wrist - 2.3 * t, wrist - .9 * t, zb - 4 * t + .03, zb - .03, digit)]}] if "full" in c else []), {"name": "thumb", "position": tuple(root - (middle[0], wrist, middle[2])), "bend": joined("x", fat, -base), "boxes": [(root - half - (0, base + nail, 0), root + half, digit)]}]}
        cap = {"name": "cap", "position": (0, 0, 0), "boxes": [((x0 - .01, wrist - .02, z0 - .01), (x1 + .01, wrist + .1 + self.longer, z1 + .01), lambda side_, at: pixel("front" if side_ in ("top", "bottom") else side_, (at[0], max(at[1] - self.longer, wrist - .99), at[2])))]}  # closes the cut, in the colours beside it; a longer arm goes on in the row under the cut, since the one above may be a cuff or a bracelet
        end = {"name": "end", "position": (middle[0], wrist, middle[2]), "boxes": [block(back, back + m * 4 * t * flat, y0, wrist, zb - 4 * t, zb)]}  # the arm goes on to its end without a hand: press()
        o = build(self.mob, f"{side} hand", [cap, end, hand], limb)
        o["end"].key(0, "instant", visible=False)
        self.trees[side], todo = {}, [(q, None, np.zeros(3)) for q in (cap, end, hand)]
        while todo:
            q, owner, origin = todo.pop(0)
            here = origin + q["position"]
            self.trees[side][q["name"]] = {**q, "owner": owner, "here": here}
            todo += [(r, q["name"], here) for r in q.get("parts", ())]
        elbow = part.get("bend", {}).get("offset", 0)
        o.at(0, 0, -elbow - self.longer)  # what hangs on a bent half counts from the bend; check.own_head() reads from here how long the arm is
        self.arms[side] = np.array(part["position"], float)[[0, 2, 1]], -elbow, elbow - wrist + self.longer, np.array((middle[0], middle[2], 0))
        out, up = c.get("grip", (.5 / t / flat, .8 + .5 / t))  # an item is one thick
        self.grip[side] = back + m * (palm + out * t * flat) - middle[0], knuckle + up * t - wrist
        return o

    def __getitem__(self, side):
        """The hand itself, to turn at the wrist or to hang something on: h["right"].key(0, rot_z=30)."""
        return self.hands[side]["hand"]

    def hold(self, side, item, tilt=0, size=1):
        """Close the hand around the handle of a sword or tool: blade square to the arm. `tilt` leans it forward, along the arm. `size`: food and other small things look right at .5. The hand closes at its last pose so far."""
        self.pose(max(map(int, self.hands[side]["finger1"].d["keyframes"])), "grip", side, over=0)
        x, z = self.grip[side]
        fist = self.p.folder("grip", self[side]).at(x, 0, z, rot_z=-90, rot_y=-tilt)
        item.d["parent"] = fist.id
        return item.at(1.3 * size, 0, -5.65 * size, rot_y=-45, sca_x=size, sca_y=size, sca_z=size)  # its handle runs from the lower left corner of the picture up to the right

    def both(self, item, until=None, at=(.7, -3.1)):
        """Hold a sword or tool in both hands. Returns the weapon to key; p.save() then turns arms and wrists so that both hands stay closed around it, up to the frame `until`.

        Its place counts from the ground under the mob, as if it stood upright, and goes along with its body: (0, 7, 18) with rot_x=-45 is a guard before the chest, clear of the face. rot_x: 0 points the blade forward, -90 up; rot_y=90 rolls it flat to the front, for a blade raised before the head.
        at: where on the handle the right and the left hand are.
        """
        body = body_of(self.mob)[1]["body"]
        self.pose(max(map(int, self.hands["right"]["finger1"].d["keyframes"])), "grip", over=0)
        self.foot = body["position"][1]
        foot = self.p.folder("both hands", self.mob["body"]).at(0, 0, -self.foot - body.get("bend", {}).get("offset", 0))
        self.weapon, self.until, self.on = self.p.folder("weapon", foot), until, dict(zip(("right", "left"), at))
        item.d["parent"] = self.p.folder("turned", self.weapon).at(0, 0, 0, rot_z=-90).id
        item.at(1.3, 0, -5.65, rot_y=-45)  # as in hold()
        temp = next(t for t in self.p.data["templates"] if t["id"] == item.d["temp"])
        own = next((path for path, id_ in self.p.files.values() if id_ and id_ == temp["item"]["tex"]), None)  # a picture of your own
        picture = Image.open(own or assets_dir() / f"textures/{temp['item']['name']}.png").convert("RGBA")
        columns, rows = next((r["item_sheet_size"] for r in self.p.data["resources"] if r["id"] == temp["item"]["tex"] and "item_sheet_size" in r), (1, 1))  # of a sheet, its first picture
        high, wide = np.nonzero(np.array(picture.crop((0, 0, picture.width // columns, picture.height // rows)).resize((16, 16), 0))[..., 3])
        flat = np.column_stack((wide - 7.5, 0 * wide, 15.5 - high)) @ _turn(0, -45, 0).T + (1.3, 0, -5.65)
        self.pixels = flat @ _turn(0, 0, -90).T  # of the weapon's picture, around the place where it is held
        self.p.worn.append(self)
        return self.weapon

    def press(self, side, first, last=None, over=4, turn=90):
        """The flat end of the arm against something, like a normal Minecraft arm, and the fingers up along it; from `last` on the hand hangs relaxed again.

        turn: 90 for an arm that points forwards, 0 for one that points out to the side. No palm and no thumb: they would stick out under the arm.
        """
        from .wear import _up
        m, o, tree = 1 if side == "right" else -1, self.hands[side], self.trees[side]
        low, high, *_ = tree["end"]["boxes"][0]
        thick, long, deep = np.subtract(high, low)
        up, half = ((0, 1, 0), deep / 2) if turn else ((-m, 0, 0), thick / 2)
        root = _up(tree["finger1"]["here"] - tree["hand"]["here"]) * (1, 0, 1)  # where the fingers begin, seen from the wrist
        there = np.array(up) * (half - .6) - (0, 0, long - 1.1)  # just under the upper side, one finger from the end
        shift = there - _turn(0, -90 * m, turn * m) @ root

        def swap(frame, on):  # shut, a relaxed hand looks like the end of the arm: nobody sees them change places
            for part in ("palm", "thumb", "end"):
                o[part].key(frame, "instant", visible=(part == "end") == on)
        swap(first, True)
        for frame, name, on in ((first, "press", 1), *(((last, "relaxed", 0),) if last is not None else ())):
            self.pose(frame, name, side, over)
            self[side].key(frame, "easeinoutsine").key(frame + over, rot_y=-90 * m * on, rot_z=turn * m * on, **dict(zip(("pos_x", "pos_y", "pos_z"), map(float, shift * on))))
        if last is not None:
            swap(last + over, False)
        return self

    def into(self, side, mob, part, frames):
        """How deep this hand, every finger of it, is inside a body part of another mob: (units, frame), the worst of all frames. Below 0 it is that far away. After p.save()."""
        from .wear import _up, places
        n, tree = frames[-1] + 1, self.trees[side]
        where, _ = places(self.hands[side], n, tree)
        rows, there = [], np.linspace(0, 1, 5)
        for name, q in tree.items():
            shown = sorted((int(f), k.get("VISIBLE", True)) for f, k in self.hands[side][name].d["keyframes"].items())
            gone = np.array([not next((v for g, v in reversed(shown) if g <= f), True) for f in range(n)])
            for low, high, *_ in q["boxes"]:
                for a, b, c in np.stack(np.meshgrid(there, there, there), -1).reshape(-1, 3):
                    at = _up(np.array(low) + (a, b, c) * np.subtract(high, low) - q["here"])
                    turn, spot = where[name + ("'" if "bend" in q and at[2] < q["bend"]["offset"] else "")]
                    rows.append(np.where(gone[:, None], 1e6, spot + turn @ at))
        _, parts, skin = body_of(mob)
        box, (where, size) = skin(parts[part])[0][0], places(mob, n)
        turn, at = where[part]
        q = np.einsum("fji,pfj->fpi", turn, np.array(rows) - at) / size[:, None, None]
        deep = np.minimum(q - np.array(box.low)[[0, 2, 1]], np.array(box.high)[[0, 2, 1]] - q).min(2).max(1)[frames[0]:]
        return float(deep.max()), frames[0] + int(deep.argmax())

    def inside(self, frames):
        """How deep the weapon is inside the head or the chest: (units, which, frame), the worst of all frames. Below 0 it is that far away."""
        from .wear import _spots, _turns, places
        n, ks = frames[-1] + 1, keys(self.weapon.d)
        where, size = places(self.mob, n)
        turn, at = where["body'"]
        points = np.einsum("fij,fpj->fpi", turn, np.einsum("fij,pj->fpi", _turns(ks, n), self.pixels) + (_spots(ks, n) - (0, 0, self.foot))[:, None]) + (at / size[:, None])[:, None]
        out, (_, parts, skin) = [], body_of(self.mob)
        for name, half in (("head", "head"), ("body", "body'")):
            box = skin(parts[name])[0][0]
            low, high = np.array(box.low, float)[[0, 2, 1]], np.array(box.high, float)[[0, 2, 1]]
            low[2] = max(low[2], parts[name].get("bend", {}).get("offset", low[2]))  # only what is above the waist
            turn, at = where[half]
            q = np.einsum("fji,fpj->fpi", turn, points - (at / size[:, None])[:, None])
            deep = np.minimum(q - low, high - q).min(2).max(1)[frames[0]:]
            out.append((float(deep.max()), name.replace("body", "chest"), frames[0] + int(deep.argmax())))
        return max(out)

    def swing(self):
        """Key both arms and wrists after the weapon; p.save() does this, when all acting is there."""
        from .wear import _spots, _turns  # here, because wear needs this file
        ks = keys(self.weapon.d)
        if not ks:
            raise ValueError("the weapon in both hands has no keys: say where it is, with rig.at(0, 7, 18, rot_x=-45)")
        last = self.until or last_frame(self.p)
        frames = range(ks[0][0], last + 1)
        spots, turns, worst = _spots(ks, last + 1), _turns(ks, last + 1), (0, "", 0)
        for side, (shoulder, upper, lower, off) in self.arms.items():
            arm, hand, m = self.mob[f"{side}_arm"], self[side], 1 if side == "right" else -1
            shoulder = shoulder + (0, 0, self.foot)
            x, z = self.grip[side]
            z += .6 * (side == "left")  # it closes around the knob at the end, which is thicker than the handle and would show between the fingers
            rows = []
            for f in frames:
                blade = turns[f] @ (0, 1, 0)
                grip = spots[f] + blade * self.on[side]
                elbow, along, shift = np.array((-m, -.3, -1.1)), grip - shoulder, np.zeros(3)
                for _ in range(8):  # the hand turns around the handle until it goes on from the arm
                    along = _unit(along - blade * (along @ blade))
                    palm = np.column_stack((np.cross(blade, -along), blade, -along))
                    wrist = grip - palm @ (x, 0, z)
                    turn, bend, over = bend_to(wrist - shoulder - shift - (palm @ off), elbow, upper, lower)
                    shift = _unit(wrist - shoulder) * min(2, max(0, over + np.linalg.norm(shift)))  # the shoulder gives a little
                    low = turn @ _turn(-bend, 0, 0)
                    along = -low[:, 2]
                worst = max(worst, (over, side, f))
                rows.append(([*_angles(turn), bend, *shift], _angles(low.T @ palm)))
            keep = {k: v for k, v in arm.last.items() if k == "TEXTURE_OBJ"}
            for o in (arm, hand):
                o.d["keyframes"] = {k: v for k, v in o.d["keyframes"].items() if not frames[0] <= int(k) <= frames[-1]}
            later, arm.d["keyframes"] = {k: v for k, v in arm.d["keyframes"].items() if int(k) > last}, {k: v for k, v in arm.d["keyframes"].items() if int(k) < frames[0]}
            arm.last = keep
            for i, (f, (a, w)) in enumerate(zip(frames, rows)):
                if 0 < i < len(rows) - 1 and rows[i - 1] == rows[i] == rows[i + 1]:
                    continue
                arm.key(f, "linear", **dict(zip(("rot_x", "rot_y", "rot_z", "bend_angle_x", "pos_x", "pos_y", "pos_z"), a)))
                hand.key(f, "linear", **dict(zip(("rot_x", "rot_y", "rot_z"), w)))
            arm.d["keyframes"].update(later)
        if worst[0] > .3:
            raise ValueError(f"at frame {worst[2]} the weapon is {worst[0]:.1f} units out of reach of the {worst[1]} hand: bring it nearer to the body")
        deep, part, f = self.inside(frames)
        if deep > 0:
            raise ValueError(f"at frame {f} the weapon is {deep:.1f} units inside the {part}: hold it further out or lower, or lean the blade forward")
        return self

    def pose(self, frame, name, side=None, over=4):
        """Reach a pose from HANDS `over` frames after `frame`, with one hand or both. Instead of a name also one of your own, written like those in HANDS."""
        want, full = HANDS.get(name) if isinstance(name, str) else name, False
        if want is None:
            raise ValueError(f"no hand {name!r}; there are {', '.join(HANDS)}")
        if isinstance(name, str) and name in self.shape["thumbs"]:
            full = name in self.shape.get("full", ())
            want = (*([c] * 4 if (c := self.shape.get("curls", {}).get(name)) else want[:4]), self.shape["thumbs"][name], want[5])
        for s in (side,) if side else self.hands:
            m, o = 1 if s == "right" else -1, self.hands[s]

            def put(f, pose, ease):
                for i in range(self.n):
                    curl, bend = pose[i if self.n > 1 else 1]
                    o[f"finger{i + 1}"].key(f, ease, bend_angle_y=m * curl, rot_x=(i - (self.n - 1) / 2) * 7 * pose[5])
                    o[f"tip{i + 1}"].key(f, ease, bend_angle_y=m * bend)
                away, front, across = pose[4]
                o["thumb"].key(f, ease, rot_x=away, rot_y=m * front, bend_angle_x=across)
            if over and self.now[s]:
                put(frame, self.now[s], "easeinoutquad")
            put(frame + over, want, "instant")  # and stay like that until the next move
            if "full" in self.shape:
                if over and self.now[s] != want:
                    o["pad"].key(frame, "instant", visible=False)  # out of the way of moving fingers
                o["pad"].key(frame + over, "instant", visible=full)
            self.now[s] = want
        return self
