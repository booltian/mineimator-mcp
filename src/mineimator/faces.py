"""Painted faces for every mob with a box for a head: seven styles, 24 feelings, blinking and talking.

    f = PaintedFace(mob, "anime")
    f.pose(24, "scared").pose(60, "relieved", gaze=(1, 0)).blink(80).say(90, "Get off my lawn!")

Python draws the picture and lays it on the front of the head, over the mob's own skin. In between two poses it draws the steps.
All measures are pixels of the head (the usual head is 8 wide and 8 high), x from the middle to screen right, y from the chin up.
"""
import colorsys
import io
import json
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from .config import assets_dir
from .scene import B

S, M = 40, 2  # points per pixel of the head; room around the face, for brows and drops that stick out

NEUTRAL = dict(left=1, right=1, low=0, pupil=1, gaze=(0, 0), brow=0, lift=0, cock=0, smile=0, open=0, wide=1, skew=0, teeth="top", tongue=1,
               eyes="", blush=0, tear=0, sweat=0, vein=0, shade=0)
HELP = """left, right: how open the mob's own left and right eye is, 0 shut, 1 normal, 1.4 wide. low: lower lid up, 0 to 1. pupil: size.
gaze: (-1..1 to screen right, -1..1 up). brow: tilt in degrees, + angry, - worried. lift: brows up. cock: only the left one up.
smile: -1 to 1. open: mouth, 0 to 1. wide: mouth, 1 normal. skew: one corner up. teeth: "", "top", "clench" or "sharp". tongue: 0 or 1.
eyes: "" or in their place "happy", "squeeze", "cross", "heart", "star", "spiral", "line". blush, tear, sweat, vein, shade: 0 to 1."""

FEELINGS = {k: {**NEUTRAL, **v} for k, v in {
    "neutral": {},
    "happy": dict(smile=.8, low=.35, lift=.3, wide=1.1),
    "laugh": dict(eyes="happy", smile=1, open=.9, wide=1.25, lift=.6),
    "excited": dict(left=1.25, right=1.25, pupil=1.25, smile=1, open=.75, wide=1.2, lift=.8, blush=.6),
    "love": dict(eyes="heart", smile=.9, open=.45, lift=.5, blush=1),
    "proud": dict(left=.55, right=.55, smile=.7, lift=.5, gaze=(0, .3), wide=.9),
    "relieved": dict(eyes="line", smile=.45, open=.2, wide=.7, lift=.3, brow=-12, sweat=.6),
    "smug": dict(left=.5, right=.5, low=.25, smile=.5, skew=.8, cock=.9, wide=.9, gaze=(.5, 0)),
    "sly": dict(left=.45, right=.45, low=.3, brow=16, smile=.7, skew=.5, gaze=(.9, 0)),
    "evil": dict(left=.8, right=.8, low=.3, brow=26, smile=1, open=.5, wide=1.4, teeth="clench", pupil=.7, shade=.5),
    "sad": dict(left=.8, right=.8, brow=-22, smile=-.7, gaze=(0, -.5), wide=.8, lift=.2),
    "cry": dict(eyes="squeeze", brow=-26, smile=-1, open=.8, wide=1.15, tear=1),
    "worried": dict(brow=-18, smile=-.35, wide=.7, sweat=.7, gaze=(.4, 0), pupil=.85, lift=.4),
    "scared": dict(left=1.35, right=1.35, pupil=.45, brow=-20, smile=-.6, open=.5, wide=1.2, teeth="clench", sweat=1, lift=.7, shade=.6),
    "shocked": dict(left=1.45, right=1.45, pupil=.4, open=1, wide=.65, lift=1.3, teeth="", tongue=0),
    "surprised": dict(left=1.2, right=1.2, open=.45, wide=.5, lift=.9, teeth="", tongue=0),
    "angry": dict(left=.85, right=.85, brow=26, smile=-.6, wide=.9, pupil=.85, lift=-.3),
    "furious": dict(left=1, right=1, low=.2, brow=34, smile=-.8, open=.75, wide=1.3, teeth="clench", pupil=.6, vein=1, lift=-.4),
    "disgusted": dict(left=.6, right=.45, low=.4, brow=12, cock=.5, smile=-.8, skew=-.5, open=.25, wide=.9, gaze=(-.7, -.2)),
    "bored": dict(left=.42, right=.42, smile=-.1, wide=.9, gaze=(.5, -.1), lift=-.2),
    "sleepy": dict(left=.22, right=.3, smile=-.1, open=.35, wide=.55, teeth="", lift=.3, brow=-8),
    "thinking": dict(left=.8, right=1, gaze=(.7, .9), cock=.7, smile=-.15, skew=.4, wide=.6),
    "dizzy": dict(eyes="spiral", smile=-.3, open=.4, wide=.9, brow=-14, sweat=.5, skew=.4),
    "dead": dict(eyes="cross", smile=-.2, open=.4, wide=.8, teeth=""),
}.items()}

# x, y: middle of an eye. w, h: its size. round: 0 square, 1 oval. iris: its size, 0 none. line: thickness of outlines
_BASE = dict(x=2, y=4, w=2, h=2, round=1, white="#FFFFFF", line=.16, lash=.3, iris=1.4, pupil=.7, shine=.34, tall=1, brow=.62, long=2.4, gap=.65, taper=.35,
             mouth=1.7, size=3.2, lips=.24, ink="#1A0F0C", inside="#5A1016", tongue="#E0686E", blush="#FF6F6F", grid=0, flat=False, visor=False, fangs=False)
STYLES = {k: {**_BASE, **v} for k, v in {
    "pixel": dict(grid=2, round=0, y=3.5, line=0, lash=0, iris=1, pupil=0, mouth=1.25, shine=0, brow=.5, long=2, taper=0, gap=.75, lips=.5, size=3),
    "cartoon": dict(w=2.4, h=2.7, iris=1.5, brow=.75, long=2.7, y=3.75, gap=.6, mouth=1.35),
    "anime": dict(w=2.1, h=3, round=.75, y=3.5, iris=1.95, tall=1.45, pupil=.8, shine=.6, line=0, lash=.5, brow=.26, long=2, gap=.8, size=2, lips=.17, mouth=1.1, blush="#FF7A8A"),
    "comic": dict(x=1.4, w=2.8, h=2.9, y=4, iris=0, pupil=.75, shine=0, line=.2, lash=.22, brow=.5, long=2.4, taper=0, mouth=1.25, size=4.2),
    "dots": dict(x=2, y=3.6, w=1, h=1.6, white=None, line=0, lash=0, iris=0, pupil=0, shine=.34, brow=.28, long=1.4, gap=.7, size=1.9, lips=.24, mouth=1.9, blush="#FF8A8A"),
    "horror": dict(w=2.4, h=2.8, white="#0B0505", iris=0, pupil=.42, shine=0, line=.3, lash=.3, brow=0, size=6, lips=.2, mouth=1.6, inside="#160303", tongue="#160303", ink="#0B0505", fangs=True),
    "screen": dict(grid=3, x=1.8, y=4.7, w=1.5, h=2, round=0, white=None, line=0, lash=0, iris=0, pupil=0, shine=0, brow=0, size=3.4, lips=.4, mouth=2.4, ink="#46F0FF", flat=True, visor=True),
}.items()}

# letters to mouth shapes: (open, wide, teeth)
_SOUNDS = {**dict.fromkeys("mbp", (0, .8, "")), **dict.fromkeys("ah", (.8, 1.05, "top")), **dict.fromkeys("ei", (.4, 1.3, "top")), **dict.fromkeys("oqw", (.65, .6, "")), "u": (.35, .5, ""),
           **dict.fromkeys("fv", (.14, .9, "top")), **dict.fromkeys("lnt", (.35, .95, "top")), **dict.fromkeys("sczxjdgkry", (.25, 1.05, "clench"))}


def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(c, str) else tuple(int(v) for v in c)


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(_rgb(a), _rgb(b)))


def head_of(mob):
    """The mob's head: its part, size and place of the front (x, y, z), the front cut out of its texture, and what sticks out of it: (left, right, bottom, top)."""
    p = mob.p
    temp = next(t for t in p.data["templates"] if t["id"] == mob.d["temp"])
    from .scene import _find, _model_file
    asset = _find("characters", temp["model"]["name"])
    model = json.loads((assets_dir() / "models/character" / _model_file(asset, temp["model"]["state"])).read_text(encoding="utf-8-sig"))

    def find(parts, name):
        for part in parts:
            if part["name"] == name or (got := find(part.get("parts", []), name)):
                return part if part["name"] == name else got
    part = find(model["parts"], "head") or find(model["parts"], "body")
    box = part and next((s for s in part["shapes"] if s["type"] == "block" and not s.get("texture")), None)
    if not box or min(box["to"][0] - box["from"][0], box["to"][1] - box["from"][1]) < 3:
        raise ValueError(f"a {temp['model']['name']} has no head with room for a face")
    (x0, y0, _), (x1, y1, z1) = box["from"], box["to"]
    u, v = box["uv"]
    file = p.files and next((f for f, (_, i) in p.files.items() if i == temp["model_tex"]), None)
    source = p.files[file][0] if file else assets_dir() / "textures" / f"{model['texture']}.png"

    def cut(source):
        img = Image.open(io.BytesIO(source) if isinstance(source, bytes) else source).convert("RGBA")
        k = img.width / model["texture_size"][0]
        return img.crop([round(c * k) for c in (u, v, u + x1 - x0, v + y1 - y0)])
    front = cut(source)
    for s in part["shapes"]:  # glowing eyes are a picture of their own
        if s.get("texture", "").endswith("_eyes") and s["uv"] == [u, v]:
            front.alpha_composite(cut(assets_dir() / "textures" / f"{s['texture']}.png").resize(front.size, Image.NEAREST))
    mid, out, z2 = (x0 + x1) / 2, [], z1
    for shapes, (dx, dy, dz) in [(part["shapes"], (0, 0, 0)), *((q.get("shapes", []), q.get("position", (0, 0, 0))) for q in part.get("parts", []))]:
        for s in shapes:
            (l, b, _), (r, h, z) = [[c + d for c, d in zip(s[e], (dx, dy, dz))] for e in ("from", "to")]
            if s["type"] != "block" or z < z1 + 1 or not l < mid < r or any(s.get("rotation", ())):
                continue
            if r - l <= x1 - x0:  # a nose, beak or snout
                out.append((l - mid, r - mid, b - y0, h - y0))
            elif b <= y0 and h >= y1:  # a slime's jelly, a pumpkin on the head: the face goes on the outside
                z2 = max(z2, z)
    if part["name"] == "body" and any(top > y1 - y0 + 2 for *_, top in out):  # a horse: the neck and head are no part of their own
        raise ValueError(f"a {temp['model']['name']} has its head in its body part: no place for a face")
    k = part.get("scale", [1])[0]  # an enderman's head is drawn bigger than its box
    return part["name"], ((x1 - x0) * k, (y1 - y0) * k), (mid * k, z2 * k, y0 * k), front.resize((round(x1 - x0), round(y1 - y0)), Image.NEAREST), [tuple(v * k for v in n) for n in out]


class PaintedFace:
    __doc__ = "A painted face; see FEELINGS and STYLES. clean=False keeps the face of the skin below, for a beard. skin='#C08A6A' when a mask or hood is taken for skin.\n`look` changes a style: iris_color, brow_color, x, y (place of the eyes), mouth (its height), or any other measure of it.\n\n" + HELP

    def __init__(self, mob, style="cartoon", clean=True, skin=None, **look):
        if style not in STYLES:
            raise ValueError(f"no style {style!r}; there are {', '.join(STYLES)}")
        self.p, self.mob, self.style = mob.p, mob, {**STYLES[style]}
        part, (w, h), (x, y, z), front, noses = head_of(mob)
        unit = min(w / 8, h / 7)  # every face is painted for a head at least 8 wide and 7 high, and the card brings it to size
        self.w, self.h = w / unit, h / unit
        self.skin, colors = self._skin(front, clean, skin)
        self.colors = {**colors, **{k: look.pop(k) for k in ("iris_color", "brow_color") if k in look}}
        if unknown := look.keys() - self.style.keys():
            raise ValueError(f"a face has no {sorted(unknown)}; it has iris_color, brow_color, {', '.join(self.style)}")
        self.style["y"] += (self.h - 8) * .55  # longer heads, as a villager's: eyes above the nose
        for left, right, low, top in ([v / unit for v in n] for n in noses):  # make room around it
            s = self.style
            if right > s["x"] - s["w"] / 2 and low < s["y"] < top + s["h"] / 2:
                s["y"] = min(top + s["h"] / 2, self.h - s["h"] / 2)
            if low < s["mouth"] + .5 and top > s["mouth"] - .5:
                if low > .8:
                    s["mouth"] = low - .4
                else:
                    s["size"] = max(s["size"], min(right - left + 2.6, self.w - .8))
        self.style.update(look)
        self.now, self.last, self.made = dict(NEUTRAL), None, {}
        size = dict(sca_x=(self.w + 2 * M) * unit / B, sca_z=(self.h + 2 * M) * unit / B)
        self.card = mob.p.shape("surface", "face", mob[part]).set(shadows=False, ssao=False, backfaces=False)
        self.card.key(0, "instant", pos_x=x, pos_y=y + .05, pos_z=z - M * unit, texture_obj=self._picture(self.now), **size)
        if self.style["flat"]:
            self.card.key(0, "instant", emissive=1)

    # skin
    def _skin(self, front, clean, skin):
        """The front of the head without the face painted on it, and the colours of eyes and hair."""
        a = np.array(front.convert("RGB")).astype(float)
        h, w, _ = a.shape
        low = a[h // 4:, 1:-1].reshape(-1, 3)
        bright = low.sum(1)
        skin = np.array(_rgb(skin), float) if skin else np.median(low[(bright >= np.percentile(bright, 25)) & (bright <= np.percentile(bright, 92))], 0)
        near = np.abs(a - skin).sum(2) < max(60, .22 * skin.sum())
        rows = np.arange(h) >= h // 4
        good = a[near & rows[:, None]]
        hsv = lambda c: colorsys.rgb_to_hsv(*c / 255)
        away = lambda c: abs((hsv(c)[0] - hsv(skin)[0] + .5) % 1 - .5) * hsv(c)[1]  # another colour than the skin, not just darker
        eye = max(a[h // 4 + 1:max(h // 4 + 2, h - 2), 1:-1].reshape(-1, 3), key=away)
        eye = eye if away(eye) > .06 else (58, 110, 165)
        top = a[0].mean(0)
        hair = top * .85 if top.sum() < skin.sum() * .75 else skin * .35
        if skin.sum() < 120:  # black lines on a black head
            hair, self.style["ink"] = skin * .5 + 90, self.style["ink"] if self.style["flat"] else "#A78BC8"
        if clean and len(good):
            rnd = random.Random(3)
            for yy in range(h // 4, h):
                for xx in range(w):
                    if not near[yy, xx]:
                        a[yy, xx] = good[rnd.randrange(len(good))]
        self.tone = tuple(skin.round())
        return Image.fromarray(a.clip(0, 255).astype(np.uint8)), dict(iris_color=tuple(int(v) for v in eye), brow_color=tuple(int(v) for v in hair))

    # painting
    def _picture(self, st):
        key = json.dumps(st, sort_keys=True)
        if key not in self.made:
            b = io.BytesIO()
            self.paint(st).save(b, "PNG")
            self.made[key] = self.p._made(f"face_{self.mob.id[:6].lower()}_{len(self.made)}.png", b.getvalue(), "texture")
        return self.made[key]

    def paint(self, st):
        """The face as a picture, with M pixels of empty room around it."""
        y, k = self.style, 2 * S
        W, H = round((self.w + 2 * M) * k), round((self.h + 2 * M) * k)
        at = lambda px, py: ((px + self.w / 2 + M) * k, (self.h + M - py) * k)
        img = Image.new("RGBA", (W, H))
        if not y["flat"]:
            img.paste(self.skin.resize((round(self.w * k), round(self.h * k)), Image.NEAREST), (M * k, M * k))
        face = Image.new("L", (W, H))
        ImageDraw.Draw(face).rectangle((M * k, M * k, W - M * k - 1, H - M * k - 1), fill=255)
        ink, tone = _rgb(y["ink"]), self.tone

        def layer(fill, mask, strength=1.0):
            if box := mask.getbbox():
                mask = mask.crop(box)
                img.paste((*_rgb(fill), 255), box, mask.point(lambda v: round(v * strength)) if strength < 1 else mask)

        def shape(*polys, ovals=()):
            m = Image.new("L", (W, H))
            d = ImageDraw.Draw(m)
            for q in polys:
                d.polygon([at(*c) for c in q], fill=255)
            for cx, cy, rx, ry in ovals:
                (l, t), (r, b) = at(cx - rx, cy + ry), at(cx + rx, cy - ry)
                d.ellipse((l, t, r, b), fill=255)
            return m

        def stroke(points, width, fill, inside=None):
            m = Image.new("L", (W, H))
            d, q, r = ImageDraw.Draw(m), [at(*c) for c in points], width * k / 2
            d.line(q, fill=255, width=max(1, round(width * k)), joint="curve")
            for a, b in (q[0], q[-1]):
                d.ellipse((a - r, b - r, a + r, b + r), fill=255)
            layer(fill, ImageChops.multiply(m, inside) if inside else m)

        if y["visor"]:
            layer("#0A1016", shape([(-3.6, 1), (3.6, 1), (3.6, self.h - 1), (-3.6, self.h - 1)]))
        if st["shade"]:
            m = Image.new("L", (W, H))
            m.paste(Image.linear_gradient("L").rotate(180).resize((W, round(self.h * k * .8))), (0, M * k))
            layer((30, 24, 70), ImageChops.multiply(m, face), .75 * st["shade"])
        ex, ey, grow = y["x"], y["y"], y["h"] / 2
        if st["blush"]:
            for s in (-1, 1):
                layer(y["blush"], shape(ovals=[(s * (ex + .7), ey - grow - .3, .95, .5)]), .55 * st["blush"])
                if y["lash"] >= .5:
                    for i in (-.35, 0, .35):
                        stroke([(s * (ex + .7) + i - .1, ey - grow - .55), (s * (ex + .7) + i + .1, ey - grow - .1)], .08, _mix(y["blush"], (160, 20, 40), .5))

        for s, much in ((-1, st["right"]), (1, st["left"])):
            cx = s * ex
            rw, rh = y["w"] / 2 * (1 + .12 * max(0, much - 1)), grow * max(1, .55 + .45 * much)
            if st["eyes"]:
                self._sign(st["eyes"], cx, ey, s, stroke, shape, layer, ink)
            else:
                gx, gy = st["gaze"]
                if not y["white"]:  # the whole eye wanders
                    cx, cyy = cx + gx * .5, ey + gy * .4
                else:
                    cyy = ey
                n = 2 + 8 * (1 - y["round"])
                pts = [(cx + rw * math.copysign(abs(math.cos(t)) ** (2 / n), math.cos(t)), cyy + rh * math.copysign(abs(math.sin(t)) ** (2 / n), math.sin(t))) for t in np.linspace(0, 2 * math.pi, 72)]
                slant = math.tan(math.radians(st["brow"])) * .55 * s  # an angry lid falls towards the nose
                top = lambda px: min(cyy + rh, cyy - rh + 2 * rh * min(1, much) + slant * (px - cx) - (abs(slant) * rw if st["brow"] > 0 else 0))
                low = lambda px: cyy - rh + st["low"] * rh * (1 - .35 * ((px - cx) / rw) ** 2)
                xs = np.linspace(cx - rw * 1.4, cx + rw * 1.4, 30)
                if much < .12:
                    stroke([(px, cyy - rh * .35 - .28 * (1 - ((px - cx) / rw) ** 2)) for px in np.linspace(cx - rw, cx + rw, 16)], max(.5 if y["grid"] else .22, y["lash"] * .8), ink)
                else:
                    eye = shape(pts)
                    if much < 1 or st["brow"] > 0:
                        eye = ImageChops.subtract(eye, shape([(px, top(px)) for px in xs] + [(xs[-1], 20), (xs[0], 20)]))
                    if st["low"]:
                        eye = ImageChops.subtract(eye, shape([(px, low(px)) for px in xs] + [(xs[-1], -9), (xs[0], -9)]))
                    if y["line"]:  # an outline all round: the same eye a bit bigger, behind it
                        big = shape([(cx + (a - cx) * (1 + y["line"] / rw), cyy + (b - cyy) * (1 + y["line"] / rh)) for a, b in pts])
                        if much < 1 or st["brow"] > 0:
                            big = ImageChops.subtract(big, shape([(px, top(px) + y["line"]) for px in xs] + [(xs[-1] + 1, 20), (xs[0] - 1, 20)]))
                        if st["low"]:
                            big = ImageChops.subtract(big, shape([(px, low(px) - y["line"]) for px in xs] + [(xs[-1] + 1, -9), (xs[0] - 1, -9)]))
                        layer(ink, big)
                    layer(y["white"] or ink, eye)
                    if y["white"]:
                        ir = max(y["iris"], y["pupil"] * 1.2) / 2
                        ix, iy = cx + gx * max(0, rw - ir * .8), cyy + gy * max(0, rh - ir * y["tall"] * .8)
                        if y["iris"]:
                            r = ir * (.72 + .28 * st["pupil"])
                            color = self.colors["iris_color"]
                            if y["grid"]:
                                layer(color, ImageChops.multiply(eye, shape([(ix - r, iy - r), (ix + r, iy - r), (ix + r, iy + r), (ix - r, iy + r)])))
                            else:
                                layer(_mix(color, (0, 0, 0), .45), ImageChops.multiply(eye, shape(ovals=[(ix, iy, r, r * y["tall"])])))
                                layer(_mix(color, (255, 255, 255), .12), ImageChops.multiply(eye, shape(ovals=[(ix, iy - r * .12 * y["tall"], r * .84, r * .8 * y["tall"])])))
                                if y["tall"] > 1:
                                    layer(_mix(color, (255, 255, 255), .5), ImageChops.multiply(eye, shape(ovals=[(ix, iy - r * .6 * y["tall"], r * .6, r * .34 * y["tall"])])))
                                    layer(_mix(color, (0, 0, 0), .6), ImageChops.multiply(eye, shape(ovals=[(ix, iy + r * .75 * y["tall"], r * .95, r * .5 * y["tall"])])))
                        if y["pupil"]:
                            r = y["pupil"] / 2 * st["pupil"]
                            layer("#FFF4E0" if y["fangs"] else _BASE["ink"], ImageChops.multiply(eye, shape(ovals=[(ix, iy, r, r * y["tall"])])))
                        if y["shine"]:
                            r = y["shine"] / 2 * (.6 + .4 * st["pupil"])
                            layer("#FFFFFF", ImageChops.multiply(eye, shape(ovals=[(ix - ir * .4, iy + ir * .45 * y["tall"], r, r * 1.15), (ix + ir * .42, iy - ir * .45 * y["tall"], r * .5, r * .5)])))
                    elif y["shine"]:
                        layer("#FFFFFF", ImageChops.multiply(eye, shape(ovals=[(cx - .16, cyy + rh * .45, y["shine"] / 2, y["shine"] / 2)])))
                    if y["lash"]:
                        lid = [(px, min(top(px), cyy + rh * max(0, 1 - abs((px - cx) / rw) ** n) ** (1 / n))) for px in np.linspace(cx - rw, cx + rw, 30)]
                        stroke(lid, y["lash"], ink)
                        if y["lash"] >= .5:  # a lash outwards
                            a, b = lid[-1 if s > 0 else 0]
                            stroke([(a, b), (a + s * .35, b + .25)], .24, ink)
            if y["brow"]:
                top_y = ey + grow * max(1, .55 + .45 * much) + y["gap"] + st["lift"] + (st["cock"] if s > 0 else 0)
                tilt, half = math.radians(st["brow"]) * s, y["long"] / 2
                q = lambda u, v: (s * ex + u * math.cos(tilt) - v * math.sin(tilt), top_y + u * math.sin(tilt) + v * math.cos(tilt))
                ts = np.linspace(-1, 1, 14)
                bend = .16 if not y["grid"] else 0
                thick = lambda t: y["brow"] / 2 * (1 - y["taper"] * (t * s + 1) / 2)
                hair = self.colors["brow_color"]
                for more, color in ((.09, _mix(hair, tone, .55)), (0, hair)) if not y["grid"] else ((0, hair),):  # a light rim, or it is lost in front of the hair
                    layer(color, shape([q(t * (half + more), bend * (1 - t * t) + thick(t) + more) for t in ts] + [q(t * (half + more), bend * (1 - t * t) - thick(t) - more) for t in ts[::-1]]))
            if st["tear"] and not y["flat"]:
                end = ey - grow - st["tear"] * (ey - grow + .2)
                layer("#7FD0FF", ImageChops.multiply(face, shape([(s * ex - .55, ey - grow * .4), (s * ex + .55, ey - grow * .4), (s * ex + .7, end), (s * ex - .7, end)])), .85)
                layer("#D8F3FF", ImageChops.multiply(face, shape([(s * ex - .3, ey - grow * .5), (s * ex - .05, ey - grow * .5), (s * ex - .05, end), (s * ex - .35, end)])))
        self._mouth(st, shape, stroke, layer, ink)
        if st["sweat"] and not y["flat"]:
            sx, sy, r = self.w / 2 - .6, self.h - 1.6 - st["sweat"], .5
            layer("#7FD0FF", shape([(sx - r * .93, sy + .15), (sx, sy + 1.5), (sx + r * .93, sy + .15)], ovals=[(sx, sy, r, r)]))
            layer("#FFFFFF", shape(ovals=[(sx - .16, sy, .12, .2)]))
        if st["vein"] and not y["flat"]:
            vx, vy = self.w / 2 - .9, self.h - 1
            for a, b in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                stroke([(vx + a * .2, vy + b * .75), (vx + a * .24, vy + b * .24), (vx + a * .75, vy + b * .2)], .2, "#D01818")
        if y["grid"]:  # only as many points as Minecraft has
            g = y["grid"]
            img = img.resize((W * g // k, H * g // k), Image.NEAREST).resize((W, H), Image.NEAREST)
        out = img.resize((W // 2, H // 2), Image.NEAREST if y["grid"] else Image.LANCZOS)
        out.putalpha(out.getchannel("A").point(lambda v: 255 if v > 127 else 0))  # half see-through edges would show the sky
        return out

    def _sign(self, kind, cx, cy, s, stroke, shape, layer, ink):
        r, t = min(1.15, self.style["w"] / 2 + .35), max(.5 if self.style["grid"] else .3, self.style["lash"])
        arc = lambda up: [(cx + r * u, cy + up * .75 * (1 - u * u) - up * .3) for u in np.linspace(-1, 1, 20)]
        if kind == "happy":
            stroke(arc(1), t, ink)
        elif kind == "line":
            stroke(arc(-.6), t, ink)
        elif kind == "squeeze":
            stroke([(cx + s * r, cy + .75), (cx - s * r * .7, cy), (cx + s * r, cy - .75)], t, ink)
        elif kind == "cross":
            for a in (1, -1):
                stroke([(cx - .8, cy - a * .8), (cx + .8, cy + a * .8)], t * 1.1, ink)
        elif kind == "spiral":
            stroke([(cx + r * u * math.cos(s * u * 15), cy + r * u * math.sin(u * 15)) for u in np.linspace(.05, 1, 60)], t * .6, ink)
        elif kind == "heart":
            f = lambda k: [(cx + k * 16 * math.sin(a) ** 3, cy + k * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))) for a in np.linspace(0, 2 * math.pi, 60)]
            layer("#8E1030", shape(f(.092))), layer("#FF3B62", shape(f(.078)))
            layer("#FFFFFF", shape(ovals=[(cx - .5, cy + .5, .16, .2)]))
        elif kind == "star":
            f = lambda k: [(cx + k * (1 if i % 2 == 0 else .45) * math.sin(i * math.pi / 5), cy + k * (1 if i % 2 == 0 else .45) * math.cos(i * math.pi / 5)) for i in range(10)]
            layer("#8A5A00", shape(f(1.5))), layer("#FFD23B", shape(f(1.2)))
        else:
            raise ValueError(f"no eyes {kind!r}")

    def _mouth(self, st, shape, stroke, layer, ink):
        y = self.style
        half, smile, o = y["size"] / 2 * st["wide"], st["smile"], st["open"]
        scale = y["size"] / 3.2
        ts = np.linspace(-1, 1, 33)
        mid = {t: y["mouth"] + smile * (.95 * t * t - .4) * min(1.2, .5 + scale / 2) + st["skew"] * .45 * t for t in ts}
        if o < .07:
            return stroke([(t * half, mid[t]) for t in ts], y["lips"], ink)
        tall = o * 2.3 * min(1.15, .45 + scale / 2)
        up = .5 - .38 * smile  # a smile opens downwards, a cry upwards
        edge = lambda t: max(0, 1 - abs(t) ** 2.4) ** .55
        top, low = [(t * half, mid[t] + tall * up * edge(t)) for t in ts], [(t * half, mid[t] - tall * (1 - up) * edge(t)) for t in ts]
        rise = max(0, (1.3 if y["visor"] else .4) - min(b for _, b in low))  # it stays on the head
        top, low = [(a, b + rise) for a, b in top], [(a, b + rise) for a, b in low]
        inside = shape(top + low[::-1])
        if y["flat"]:
            return layer(ink, inside)
        layer(y["inside"], inside)
        teeth = "sharp" if y["fangs"] else st["teeth"]
        if st["tongue"] and teeth in ("", "top") and o > .3:
            layer(y["tongue"], ImageChops.multiply(inside, shape(ovals=[(0, low[16][1] + tall * .02, half * .62, tall * .36)])))
        if teeth == "top" and o > .1:
            layer("#FFFFFF", ImageChops.multiply(inside, shape(top + [(a, b - min(.55, tall * .32)) for a, b in top[::-1]])))
        elif teeth == "clench":
            layer("#FFFFFF", inside)
            stroke([(t * half, (a[1] + b[1]) / 2) for t, a, b in zip(ts, top, low)], .1, ink, inside)
            for t in np.linspace(-1, 1, max(4, round(half * 2.2) + 1))[1:-1]:
                stroke([(t * half, 20), (t * half, -9)], .09, ink, inside)
        elif teeth == "sharp":
            n = max(5, round(half * 3))
            for i in range(n):
                a, b = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
                near = lambda row, t: row[int(np.argmin(np.abs(ts - t)))]
                (x0, u0), (x1, u1), (_, l0), (_, l1) = near(top, a), near(top, b), near(low, a), near(low, b)
                c = (x0 + x1) / 2
                layer("#EFE6CF", ImageChops.multiply(inside, shape([(x0, u0 + 1), (x0, u0 - .1), (c, u0 - tall * .62), (x1, u1 - .1), (x1, u1 + 1)])))
                layer("#EFE6CF", ImageChops.multiply(inside, shape([(c, l0 - 1), (c, l0 + .1), (x1, l1 + tall * .5), (x1 + (x1 - c), l1 + .1), (x1 + (x1 - c), l1 - 1)])))
        if y["lips"]:
            stroke(top + low[::-1] + top[:1], y["lips"] * .7, ink)

    # acting
    def pose(self, frame, feeling=None, over=4, **changes):
        """Reach a feeling, or only some changed values, `over` frames after `frame`. over=0: at once."""
        if feeling and feeling not in FEELINGS:
            raise ValueError(f"no feeling {feeling!r}; there are {', '.join(FEELINGS)}")
        if unknown := changes.keys() - NEUTRAL.keys():
            raise ValueError(f"a face has no {sorted(unknown)}; it has {', '.join(NEUTRAL)}")
        old, new = self.now, {**(FEELINGS[feeling] if feeling else self.now), **changes}
        steps = range(2, over, 2) if over else ()  # a new picture every second frame: smooth enough, and the way cartoons do it
        for i in steps:
            t = i / over
            t = t * t * (3 - 2 * t)
            mix = lambda a, b: tuple(mix(p, q) for p, q in zip(a, b)) if isinstance(a, tuple) else round(a + (b - a) * t, 3) if not isinstance(a, str) else (a if t < .5 else b)
            self._show(frame + i - 2 if frame + i - 2 > (self.last or -1) else frame + i, {k: mix(old[k], new[k]) for k in NEUTRAL})
        self._show(frame + over, new)
        self.now = new
        return self

    def _show(self, frame, st):
        if self.last is not None and frame < self.last:
            raise ValueError(f"the face already changes at frame {self.last}; {frame} comes too late")
        self.last = frame
        self.card.key(frame, "instant", texture_obj=self._picture(st))

    def blink(self, frame):
        """Shut and open again in 6 frames."""
        st = self.now
        for d, k in ((0, .4), (1, 0), (3, .5), (5, 1)):
            self._show(frame + d, {**st, "left": st["left"] * k, "right": st["right"] * k} if not st["eyes"] else st)
        return self

    def say(self, frame, words, step=2):
        """Mouth shapes for words, `step` frames for each sound. Returns the frame after the last one."""
        st, before = self.now, None
        for c in words.lower():
            got = _SOUNDS.get(c, (0, .85, "") if c in " ,.!?" else None)
            if got and got != before:
                self._show(frame, {**st, "open": got[0], "wide": got[1] * (.8 + .2 * st["wide"]), "teeth": got[2]})
                frame, before = frame + step * (2 if c in ",.!?" else 1), got
        self._show(frame, st)
        return frame
