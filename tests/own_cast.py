"""Our own two figures and their blade for the test reels, all drawn here: Fenn, a plum-coloured one with long ears, and Grubb, a sandy one with horns."""
import random
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

DIR = Path(tempfile.mkdtemp())


def _skin(name, fur, belly, cloth, trim, boots):
    """A player skin, 64 x 64, without a face: PaintedFace draws that."""
    rnd, im = random.Random(name), Image.new("RGBA", (64, 64))
    d = ImageDraw.Draw(im)
    for box, color in (((0, 0, 31, 15), fur), ((16, 16, 39, 31), cloth), ((40, 16, 55, 31), fur), ((32, 48, 47, 63), fur), ((0, 16, 15, 31), fur), ((16, 48, 31, 63), fur),
                       ((8, 9, 15, 15), belly), ((16, 20, 39, 21), trim), ((16, 29, 39, 29), trim), ((22, 22, 25, 28), belly),
                       ((40, 20, 55, 23), cloth), ((32, 52, 47, 55), cloth), ((0, 28, 15, 31), boots), ((16, 60, 31, 63), boots), ((8, 16, 11, 19), boots), ((24, 48, 27, 51), boots)):
        d.rectangle(box, color)
    px = im.load()
    for x in range(64):
        for y in range(64):
            if px[x, y][3] and not (8 <= x < 16 and 9 <= y < 16):  # the face stays one plain colour
                k = rnd.choice((.92, .97, 1, 1, 1.05))
                px[x, y] = (*(min(255, round(c * k)) for c in px[x, y][:3]), 255)
    im.save(DIR / f"{name}.png")
    return DIR / f"{name}.png"


def blade():
    """Ember, a leaf-shaped copper blade: the handle in the lower left corner, the point in the upper right one."""
    im = Image.new("RGBA", (16, 16))
    px = im.load()
    for i in range(16):
        for x, y, c in ((i, 15 - i, "#5B3A6B" if i < 4 else "#FFD79A"), *(((i + 1, 15 - i, "#E8793A"), (i, 14 - i, "#B8482C")) if i >= 4 else ()),
                        *(((i + 2, 15 - i, "#7A2A24"), (i, 13 - i, "#7A2A24")) if 7 <= i <= 11 else ())):
            if 0 <= x < 16 and 0 <= y < 16:
                px[x, y] = (*bytes.fromhex(c[1:]), 255)
    for x, y in ((3, 10), (4, 10), (5, 12), (5, 11)):  # a short guard
        px[x, y] = (*bytes.fromhex("3E8E7E"), 255)
    im.save(DIR / "ember.png")
    return DIR / "ember.png"


def _bits(p, parent, color, *cubes):
    for x, y, z, wide, deep, high, turn in cubes:
        p.shape("cube", "bit", parent).at(x, y, z, sca_x=wide / 16, sca_y=deep / 16, sca_z=high / 16, mix_color=color, mix_percent=1, **turn)


def fenn(p, label="Fenn", parent=None):
    m = p.char("human", label, parent, skin=_skin("fenn", "#7A4A8C", "#F2DDC0", "#D9A441", "#8C5A1E", "#3B2A4A"))
    _bits(p, m["head"], "#8E5AA2", (-5, 0, 5, 1.6, 3, 7, {"rot_y": 14}), (5, 0, 5, 1.6, 3, 7, {"rot_y": -14}))
    _bits(p, m["head"], "#F2DDC0", (0, -1, 7.8, 3, 4, 2, {}))
    return m


def grubb(p, label="Grubb", parent=None):
    m = p.char("human", label, parent, skin=_skin("grubb", "#C9A26B", "#EAD9B0", "#4B5D73", "#2C3746", "#5A4128"))
    _bits(p, m["head"], "#F4EBD6", (-3, 1, 7.4, 1.6, 1.6, 5, {"rot_y": -25}), (3, 1, 7.4, 1.6, 1.6, 5, {"rot_y": 25}))
    _bits(p, m["head"], "#8A6A3E", (0, -1, 7.8, 2, 6, 2, {}))
    return m
