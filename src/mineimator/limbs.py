"""Hands for every body with arms: the end of the arm is cut off its skin and comes back as a palm with fingers, in the skin's own pixels.

    h = Hands(steve)                     # the end of the arm cut into four fingers; shut, it is the arm's own square with a hole for a handle. fingers=3, or 1 for a mitten
    h = Hands(steve, style="spread")     # grown out of the arm and as wide as it: fingers with gaps, that fold into the end of the arm
    h.pose(24, "point", "right").pose(60, "fist")
    h.hold("right", p.item("diamond_sword"))
"""
import io
import json

import numpy as np
from PIL import Image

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
}
# in quarters of the hand's width: its boxes (thick to, from, to, counted down from the wrist), how thick a finger is, how long up to its middle and from there, gap between
# two fingers, and the thumb: thick, long up to its joint and from there, where it begins (from the outer side, down from the wrist, back from the front edge). thumbs, curls: where they differ
# from HANDS. start: the fingers begin below the end of the hand, so far from its outer side. grip: where a handle lies, from the palm out and up from the knuckles
SHAPES = {
    "spread": dict(wide=1.04, palm=((3.98, -.3, 1.9), (1.7, 1.8, 4.1)), finger=(1.12, 1.95, 1.5), gap=.2, thumb=(1.12, 1.6, 1.0), root=(3.42, 1.3, .5),
                   thumbs={"relaxed": (-34, 0, 18), "open": (-72, 0, 8), "fist": (24, 0, 50), "point": (24, 0, 50), "two": (24, 0, 50), "grip": (18, 0, 46), "claw": (-52, 0, 34)}),
    "block": dict(wide=1, palm=((4, 0, 1), (1, .9, 2)), finger=(1, 2, 1.5), gap=0, start=0, grip=(.5, 1), thumb=(1, 1, 2), root=(3.49, 1.5, .51),
                  thumbs={"relaxed": (-28, 0, 24), "open": (-55, 0, 20), "claw": (-50, 0, 60), **dict.fromkeys(("fist", "point", "two", "grip"), (12, 0, 78))}, curls=dict.fromkeys(("fist", "grip"), (90, 90))),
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
    b = io.BytesIO()
    Image.fromarray(picture).save(b, "PNG")
    limb.last["TEXTURE_OBJ"] = limb.p._made(f"{name}_{limb.id[:8].lower()}.png", b.getvalue(), "skin")  # a body part ignores any other type, without a word
    for key in limb.d["keyframes"].values():
        key["TEXTURE_OBJ"] = limb.last["TEXTURE_OBJ"]
    if not limb.d["keyframes"]:
        limb.key(0, "instant")  # it only carries the picture, so no slow move from here to the first pose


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

    def skin(part, more=()):
        boxes, img, k = [], None, 1
        for s in sorted((s for s in (*part.get("shapes", []), *more) if s["type"] == "block" and s.get("description") not in hidden), key=lambda s: s.get("inflate", 0)):
            source = given or _picture_of(s, model, asset, state)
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


class Hands:
    def __init__(self, mob, fingers=4, style="block"):
        if fingers not in LONG:
            raise ValueError(f"{fingers} fingers? There are hands with {', '.join(map(str, sorted(LONG)))}")
        if style not in SHAPES:
            raise ValueError(f"no hands in style {style!r}; there are {', '.join(SHAPES)}")
        self.shape = SHAPES[style]
        self.p, self.mob, self.n, self.grip = mob.p, mob, fingers, {}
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
        hand = {"name": "hand", "position": (middle[0], wrist, middle[2]), "boxes": [block(back, back + m * far * t * flat, wrist - down * t, wrist - up * t, zb - 4 * t + .01, zb - .01, lined if i else pixel) for i, (far, up, down) in enumerate(palms)],
                "parts": [*fingers, {"name": "thumb", "position": tuple(root - (middle[0], wrist, middle[2])), "bend": joined("x", fat, -base), "boxes": [(root - half - (0, base + nail, 0), root + half, digit)]}]}
        cap = {"name": "cap", "position": (0, 0, 0), "boxes": [((x0 - .01, wrist - .02, z0 - .01), (x1 + .01, wrist + .1, z1 + .01), lambda side_, at: pixel("front" if side_ in ("top", "bottom") else side_, at))]}  # closes the cut, in the colours beside it
        o = build(self.mob, f"{side} hand", [cap, hand], limb)
        o.at(0, 0, -part.get("bend", {}).get("offset", 0))  # what hangs on a bent half counts from the bend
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

    def pose(self, frame, name, side=None, over=4):
        """Reach a pose from HANDS `over` frames after `frame`, with one hand or both. Instead of a name also one of your own, written like those in HANDS."""
        want = HANDS.get(name) if isinstance(name, str) else name
        if want is None:
            raise ValueError(f"no hand {name!r}; there are {', '.join(HANDS)}")
        if isinstance(name, str) and name in self.shape["thumbs"]:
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
            self.now[s] = want
        return self
