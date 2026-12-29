"""Painted faces for every mob with a box for a head: eyes of its own for each, or one of eight styles; 24 feelings, blinking and talking.

    f = PaintedFace(mob)            # its own face; PaintedFace(mob, "anime") for a style
    f.pose(24, "scared").pose(60, "relieved", gaze=(1, 0)).blink(80).say(90, "Get off my lawn!")

Python draws the picture and lays it on the front of the head, over the mob's own skin. In between two poses it draws the steps.
All measures are pixels of the head (the usual head is 8 wide and 8 high), x from the middle to screen right, y from the chin up.
"""
import colorsys
import copy
import io
import json
import math
import random
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .config import assets_dir
from .limbs import body_of, build, dress
from .scene import B, loudness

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

# x, y: middle of an eye. w, h: its size. round: 0 square, 1 oval. iris: its size, 0 none. line: thickness of outlines, rim: their colour. tilt: outer corner up, degrees.
# slot: shape of the pupil, dot: its colour. lid: colour of a lid one can see, droop: how far it always hangs. lashes: how many at the corner. glow: colour of a shine around the eye. facets: like an insect's. raised: brows are bars that stand out of the head
_BASE = dict(x=2, y=4, w=2, h=2, round=1, white="#FFFFFF", line=.16, lash=.3, iris=1.4, pupil=.7, shine=.34, tall=1, brow=.62, long=2.4, gap=.65, taper=.35,
             mouth=1.7, size=3.2, lips=.24, ink="#1A0F0C", inside="#5A1016", tongue="#E0686E", blush="#FF6F6F", grid=0, flat=False, visor=False, fangs=False,
             tilt=0, slot="round", dot=None, rim=None, lid=None, droop=0, lashes=0, glow=None, facets=None, core=None, mute=False, grim=0, shut=False, marks=None, kind="", raised=False)
STYLES = {k: {**_BASE, **v} for k, v in {
    "pixel": dict(grid=2, round=0, y=3.5, line=0, lash=0, iris=1, pupil=0, mouth=1.25, shine=0, brow=.5, long=2, taper=0, gap=.75, lips=.5, size=3),
    "cartoon": dict(w=2.4, h=2.7, iris=1.5, brow=.75, long=2.7, y=3.75, gap=.6, mouth=1.35),
    "block": dict(x=2.05, y=3.85, w=2.1, h=2.1, round=0, line=0, lash=.17, iris=0, pupil=1, slot="block", shine=0, brow=.55, long=2.5, gap=.42, taper=0, mouth=1.4, size=2.7, lips=.17, raised=True),
    "anime": dict(w=2.1, h=3, round=.75, y=3.5, iris=1.95, tall=1.45, pupil=.8, shine=.6, line=0, lash=.5, brow=.26, long=2, gap=.8, size=2, lips=.17, mouth=1.1, blush="#FF7A8A"),
    "comic": dict(x=1.4, w=2.8, h=2.9, y=4, iris=0, pupil=.75, shine=0, line=.2, lash=.22, brow=.5, long=2.4, taper=0, mouth=1.25, size=4.2),
    "dots": dict(x=2, y=3.6, w=1, h=1.6, white=None, line=0, lash=0, iris=0, pupil=0, shine=.34, brow=.28, long=1.4, gap=.7, size=1.9, lips=.24, mouth=1.9, blush="#FF8A8A"),
    "horror": dict(w=2.4, h=2.8, white="#0B0505", iris=0, pupil=.42, shine=0, line=.3, lash=.3, brow=0, size=6, lips=.2, mouth=1.6, inside="#160303", tongue="#160303", ink="#0B0505", fangs=True),
    "screen": dict(grid=3, x=1.8, y=4.7, w=1.5, h=2, round=0, white=None, line=0, lash=0, iris=0, pupil=0, shine=0, brow=0, size=3.4, lips=.4, mouth=2.4, ink="#46F0FF", flat=True, visor=True),
}.items()}
STYLES = {"own": STYLES["cartoon"], **STYLES}

# style "own": every mob its own eyes. The rule, taken from what people draw: keep the place, colours and shape the mob has in the game, and exaggerate them. Never give it what it doesn't have.
# eyes: (side, x, y, size) of each, None for the usual place. core: a brighter middle. mute: no mouth unless it opens. grim: its mouth hangs. shut: only fear and anger open its eyes. marks: old tears.
_BEAD = dict(iris=0, pupil=0, line=0, lash=0, brow=0)  # one dark spot with a shine
_LAMP = dict(iris=0, pupil=0, shine=0, line=0, lash=0, brow=0)  # one light without a pupil
EYES = {
    "chicken": dict(_BEAD, x=2.55, w=1.75, h=2, white="#1B1410", shine=.68),
    "cow": dict(x=2.5, w=2.7, h=2.3, white="#F3E9DC", iris=2.1, iris_color="#4A2A17", pupil=1.2, shine=.6, lid="#4B3A2A", droop=.3, lashes=3, lash=.3, brow=0),
    "sheep": dict(x=2.5, w=2.2, h=1.9, white="#E3B23C", iris=0, pupil=1, slot="bar", shine=.3, line=.18, lash=.22, brow=.95, long=2.2, gap=.35, taper=0, brow_color="#F6F3EC"),
    "pig": dict(x=2.8, w=1.6, h=1.5, iris=1.15, iris_color="#6CA6CF", pupil=.55, shine=.28, rim="#A8505A", line=.2, lash=.2, lid="#E58C92", droop=.12, brow=0),
    "wolf": dict(x=2.5, w=2.4, h=1.7, tilt=16, white="#FFF4D6", iris=1.75, iris_color="#E09A1A", pupil=.6, line=.26, lash=.42, brow=.5, long=1.7, gap=.35, brow_color="#77706B"),
    "cat": dict(x=2.5, w=2.6, h=2.4, tilt=8, white="#A9D13F", iris=0, pupil=1.1, slot="slit", shine=.42, line=.24, lash=.34, brow=0),
    "fox": dict(x=2.6, w=2.5, h=1.5, tilt=20, white="#FFB52E", iris=0, pupil=.8, slot="slit", shine=.26, line=.26, lash=.5, brow=.35, long=1.4, gap=.4),
    "polar_bear": dict(_BEAD, x=2.2, w=1.15, h=1.25, white="#15171C", shine=.38, brow=.5, long=1.7, gap=.45, taper=0, brow_color="#C3C8BE"),
    "panda": dict(_BEAD, x=2.1, w=1.7, h=1.9, white="#08080B", shine=.62, line=.13, rim="#DCDCE6"),
    "rabbit": dict(_BEAD, x=2.4, w=1.9, h=2.7, white="#3B1712", shine=.66, line=.2, rim="#E8A3A3"),
    "axolotl": dict(_BEAD, x=4.6, w=1.15, h=1.15, white="#2D0B45", shine=.34),
    "bat": dict(x=2.6, w=2.5, h=2.5, iris=0, pupil=1.6, shine=.5, line=0, lash=0, brow=0),
    "bee": dict(_BEAD, x=2.6, w=2.2, h=3.3, round=.6, white="#1A1A28", core="#262B42", shine=.75, facets="#34425E", line=.1),
    "squid": dict(x=2.4, w=2.3, h=2.2, white="#EEF3F5", iris=0, pupil=1.45, shine=.5, line=.18, lash=.3, lid="#2F4A5E", droop=.3, brow=0),
    "turtle": dict(w=2.3, h=2, white="#EDE7BE", iris=1.5, iris_color="#5A3A1E", pupil=1, shine=.4, rim="#1C4F22", line=.24, lid="#2E7D32", droop=.35, brow=0),
    "dolphin": dict(_BEAD, w=1.4, h=1.05, white="#12162A", shine=.36, line=.2, rim="#C9D8E8"),
    "piglin": dict(x=2.6, w=1.7, h=1.3, iris=0, pupil=.5, shine=0, rim="#4A2010", line=.22, lash=.3, brow=1, long=2.6, gap=.12, taper=.1),
    "phantom": dict(_LAMP, x=5.2, w=3.3, h=2.7, tilt=18, white="#5BEA2E", core="#E4FFC2", glow="#2FA51E"),
    "endermite": dict(_LAMP, x=0, y=5.7, w=3.6, h=1.8, round=.4, white="#E0203C", core="#FF9A9A", glow="#8E1030", eyes=((0, 0, None, 1),)),
    "ravager": dict(x=2.3, w=2.1, h=1.3, white="#E9EDD8", iris=1.1, iris_color="#3F9A52", pupil=.4, shine=0, line=.25, lash=.3, brow=1.1, long=3, gap=.05, taper=.1, brow_color="#1F1B19"),
    "ender_dragon": dict(x=2.2, w=2.9, h=1.7, tilt=18, white="#D95CFF", iris=0, pupil=.9, slot="slit", dot="#25002F", shine=0, line=0, lash=0, glow="#9A1FE0", brow=.55, long=2.8, gap=.35, brow_color="#3C3C44"),
    "guardian": dict(w=2.3, h=2.3, iris=1.7, iris_color="#E8641B", pupil=.6, line=.2),
    "wandering_trader": dict(x=1.9, w=2, h=1.7, iris=1.1, iris_color="#2A9A3A", lid="#8E6350", droop=.2, brow=.5, long=2.2, gap=.4, brow_color="#4A3626"),
    "villager": dict(x=1.9, w=2.1, h=1.8, iris=1.1, iris_color="#2A9A3A", pupil=.5, lid="#A8765C", droop=.14, brow=.85, long=3.7, gap=.3, taper=0, brow_color="#3B2A1C"),
    "zombie_villager": dict(white="#EDE9C2", iris=.9, iris_color="#A81E1E", pupil=.35, shine=0, line=.28, rim="#2C3A1A", brow=.8, long=3.4, gap=.3, eyes=((-1, None, None, 1), (1, None, None, .78))),
    "illager": dict(x=1.9, w=2.2, h=1.4, tilt=8, iris=.95, iris_color="#2F7A48", pupil=.4, shine=0, lash=.35, brow=1.05, long=2.9, gap=.1, brow_color="#2B2B2B"),
    "witch": dict(x=1.9, w=2.2, h=1.8, iris=1.2, iris_color="#8A3FB0", pupil=.45, lid="#6F5A78", droop=.3, lashes=2, brow=.32, long=2.4, gap=.8, brow_color="#3A2B20", eyes=((-1, None, None, .82), (1, None, None, 1))),
    "zombie": dict(x=2, w=2.3, h=2.3, white="#E9E8C9", iris=0, pupil=.5, shine=0, rim="#1F331A", line=.34, lash=.3, droop=.1, brow=.6, long=2.2, eyes=((-1, None, None, 1.05), (1, None, None, .74))),
    "skeleton": dict(x=2, w=2.5, h=2, round=.3, white="#101014", iris=0, pupil=.42, dot="#EAF6FF", shine=0, line=0, lash=0, brow=.4, long=2.5, gap=.2, brow_color="#8D8D8D", size=3.4, lips=.32),
    "creeper": dict(_BEAD, x=2, y=5.3, w=2.3, h=2.2, round=.1, white="#0A100A", shine=.66, ink="#0A100A", kind="creeper"),
    "enderman": dict(x=2.3, w=3.2, h=1.15, round=.4, tilt=5, white="#EBC2FF", iris=0, pupil=0, core="#C81FF5", shine=0, line=0, lash=0, glow="#8E1FD0", brow=0, mute=True),
    "slime": dict(_BEAD, x=1.9, w=1.9, h=2.2, round=.2, white="#1C3D18", shine=.6, size=1.5),
    "sulfur_cube": dict(_BEAD, x=2.6, w=1.3, h=1.7, round=.2, white="#3E3226", shine=.36),
    "iron_golem": dict(x=1.9, w=1.9, h=1.7, round=.1, white="#1D070D", iris=0, pupil=.85, slot="square", dot="#E0223F", shine=0, line=0, lash=0, brow=.75, long=3.8, gap=.1, taper=0, brow_color="#6A4A33", mute=True),
    "snow_golem": dict(_BEAD, x=2, w=1.8, h=1.7, round=.35, white="#17171C", shine=.26, brow=.24, long=2.3, gap=.7, taper=0, brow_color="#5B3C22", kind="coal"),
    "blaze": dict(x=2, w=2.4, h=1.7, tilt=14, white="#FFF9D0", iris=0, pupil=.75, dot="#3A0E02", shine=.25, line=0, lash=0, glow="#FF9A1F", brow=0, mute=True),
    "ghast": dict(x=2, w=2.1, h=1.8, white="#D8262E", iris=0, pupil=.7, dot="#3A0508", shine=0, line=.16, rim="#8E8E8E", lash=.6, brow=0, ink="#707070", shut=True, marks="#C9BFBF", grim=-.35, size=2.2),
    "happy_ghast": dict(_BEAD, x=2.3, w=1.6, h=1.9, white="#2A2A33", shine=.6, size=2),
    "shulker": dict(x=2.2, w=1.9, h=1.4, round=0, iris=0, pupil=1, slot="square", dot="#2B1233", shine=0, line=0, lash=0, brow=.5, long=2.6, gap=.1, taper=0, brow_color="#A8A06E"),
    "strider": dict(x=3, w=1.3, h=1.3, iris=0, pupil=.5, shine=0, line=.12, lash=0, brow=.3, long=1.7, gap=.5, grim=-.55, size=6, lips=.42),
    "allay": dict(_LAMP, x=1.6, w=1.3, h=2.7, white="#FFFFFF", glow="#C8FAFF", mute=True),
    "vex": dict(x=1.9, w=2.4, h=1.5, tilt=16, white="#F6FBFF", iris=0, pupil=.5, dot="#B3202A", shine=0, line=0, lash=0, brow=.6, long=2.2, gap=.15, brow_color="#4A5666"),
    "warden": dict(eyes=(), size=5.4, mouth=3, lips=.55, ink="#12777A", inside="#04060A", grim=-.95, kind="arch"),
    "breeze": dict(x=2.8, y=2.7, w=2.3, h=1.4, mouth=.7, size=1.8, round=.35, white="#FFD75C", iris=0, pupil=.8, slot="square", dot="#23274A", shine=0, line=0, lash=0, glow="#FFE9A0", brow=.55, long=2.6, gap=.1, brow_color="#8E7CC8", mute=True),
    "creaking": dict(_LAMP, w=2.8, h=1.2, round=.5, white="#FF8A1E", core="#FFE08A", glow="#D8560A", eyes=((-1, 2, 10, .9), (1, 1.9, 7.4, 1), (-1, .7, 4.6, .75)), mute=True),
    "copper_golem": dict(x=2.6, w=2.3, h=2.1, round=.25, white="#2A110A", iris=0, pupil=1, slot="square", dot="#7DF2D2", shine=0, line=0, lash=0, brow=0),
}
EYES["pillager"] = EYES["illager"]

# Mobs that keep their own face; only their eyes are painted. rows, cols: where the skin has its eyes (rows from the top, columns from each side); there the pixels unlike `tone` are filled in.
# side: the same for the sides of the head, columns from the front; with eye=(column, row) that is where the eyes are painted, and not in front.
# mouth: "jaw" is a small jaw that opens under the snout or chin, "painted" one like people have, another name is a part of the mob that opens, "" none.
_ANIMAL = dict(rows=(), cols=(0, 2), tone=None, side=None, mouth="jaw", iris="#3B2314", fangs=False, eyes=None, white=None, ink=None)
OWN = {k: {**_ANIMAL, **v} for k, v in {
    "chicken": dict(rows=(1, 1), cols=(0, 1)), "cow": dict(rows=(2, 3), cols=(0, 3)), "sheep": dict(rows=(2, 2)), "pig": dict(rows=(3, 3)),
    "wolf": dict(rows=(2, 2), fangs=True), "cat": dict(rows=(1, 1), iris="#2F8F3C", fangs=True), "fox": dict(rows=(3, 3), fangs=True, side=dict(rows=(3, 3), cols=(0, 1))),
    "polar_bear": dict(rows=(3, 3), cols=(1, 3), fangs=True), "rabbit": dict(rows=(1, 2), cols=(1, 2)),
    "panda": dict(rows=(4, 4), cols=(2, 5), tone="#1B1C22", ink="#A9A9B8"), "axolotl": dict(rows=(2, 2), cols=(0, 1), side=dict(rows=(2, 2), cols=(0, 1))),
    "bat": dict(rows=(1, 1), cols=(0, 1), fangs=True, side=dict(rows=(1, 1), cols=(0, 1))), "piglin": dict(rows=(3, 3), cols=(2, 3)),
    "phantom": dict(rows=(1, 1), iris="#4FBF1F"), "endermite": dict(mouth=""), "bee": dict(rows=(1, 5), side=dict(rows=(3, 5), cols=(0, 1)), mouth=""), "squid": dict(rows=(6, 7), cols=(2, 4), mouth=""),
    "turtle": dict(side=dict(rows=(2, 2), cols=(1, 3), eye=(2.1, 2.4))), "dolphin": dict(side=dict(rows=(4, 4), cols=(2, 4), eye=(3, 3.9))),
    "ravager": dict(rows=(11, 13), cols=(1, 8), mouth="mouth"), "ender_dragon": dict(rows=(4, 5), cols=(1, 6), mouth="mouth_lower", iris="#CC2BFF"),
    "guardian": dict(rows=(5, 7), cols=(3, 6), mouth="", iris="#C4561E", eyes=((0, 0, 0, 1.5),)),
    "spider": dict(rows=(0, 4), cols=(0, 4), side=dict(rows=(1, 4), cols=(0, 2)), mouth="fangs", white="#D21B1B", eyes=((-1, 1.25, 3.7, .8), (1, 1.25, 3.7, .8), (-1, 3.05, 4.6, .45), (1, 3.05, 4.6, .45), (-1, 1.5, 5.75, .4), (1, 1.5, 5.75, .4), (-1, 2.75, 6.5, .33), (1, 2.75, 6.5, .33))),
    "wandering_trader": dict(rows=(5, 8), cols=(1, 4), tone="#B07B62", mouth="painted", iris="#1C9A1C"),
}.items()}
_SIDEWAYS = "goat hoglin frog sniffer armadillo nautilus".split()  # their eyes are on top, or on the sides of a tilted head; what is in front is the nose

_PEOPLE = "human zombie skeleton villager zombie_villager witch illager pillager wandering_trader".split()  # whose chin can go down; the others have a snout, a beak or no jaw
_DEEP = [*_PEOPLE, "piglin"]  # whose eyes can lie in the head

# letters to mouth shapes: (open, wide, teeth)
_SOUNDS = {**dict.fromkeys("mbp", (0, .8, "")), **dict.fromkeys("ah", (.8, 1.05, "top")), **dict.fromkeys("ei", (.4, 1.3, "top")), **dict.fromkeys("oqw", (.65, .6, "")), "u": (.35, .5, ""),
           **dict.fromkeys("fv", (.14, .9, "top")), **dict.fromkeys("lnt", (.35, .95, "top")), **dict.fromkeys("sczxjdgkry", (.25, 1.05, "clench"))}


DEEP = {"": 0, "teeth": .15, "eyes": .3, "mouth": .6}  # how far behind the face each picture of a face with depth lies


def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(c, str) else tuple(int(v) for v in c)


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(_rgb(a), _rgb(b)))


def head_of(mob):
    """The mob's head: its part, size (w, h, d), place of the front (x, y, z), pictures of the front and sides cut out of its texture, and `noses`, what sticks out: (left, right, bottom, top, front, colour of its lower edge)."""
    p = mob.p
    temp = next(t for t in p.data["templates"] if t["id"] == mob.d["temp"])
    from .scene import _find, _model_file, _picture_of
    asset = _find("characters", temp["model"]["name"])
    model = json.loads((assets_dir() / "models/character" / _model_file(asset, temp["model"]["state"])).read_text(encoding="utf-8-sig"))

    def find(parts, name):
        for part in parts:
            if part["name"] == name or (got := find(part.get("parts", []), name)):
                return part if part["name"] == name else got
    part = find(model["parts"], "head") or find(model["parts"], "body")
    state = temp["model"]["state"]
    hidden = {d for k, options in asset.get("states", {}).items() for o in options if isinstance(o, dict) and o["value"] == state.get(k) for d in (*o.get("shape_hide", ()), *o.get("hide", ()))}
    seen = lambda q: [s for s in q.get("shapes", []) if s.get("description") not in hidden]
    if any(s.get("description") == "pumpkin" for s in seen(part or {})):
        raise ValueError(f"the pumpkin hides the head: make it with p.char({temp['model']['name']!r}, pumpkin='false')")

    def place(s, more=(0, 0, 0), grow=0):
        """Its two corners in the head."""
        return ([a + b + c + d * grow for a, b, c in zip(s[side], s.get("position", (0, 0, 0)), more)] for side, d in (("from", -1), ("to", 1)))
    box = part and next((s for s in seen(part) if s["type"] == "block" and not s.get("texture")), None)
    if not box or min(box["to"][0] - box["from"][0], box["to"][1] - box["from"][1]) < 3:
        raise ValueError(f"a {temp['model']['name']} has no head with room for a face")
    (x0, y0, z0), (x1, y1, z1) = place(box, grow=box.get("inflate", 0))  # but a skin's second layer is not: the face belongs under the hair
    W, H, D = (b - a for a, b in zip(box["from"], box["to"]))
    u, v = box["uv"]
    file = p.files and next((f for f, (_, i) in p.files.items() if i == temp["model_tex"]), None)
    source = p.files[file][0] if file else _picture_of(box, model, asset, state)

    def cut(source, u=u, v=v, w=W, h=H):
        img = Image.open(io.BytesIO(source) if isinstance(source, bytes) else source).convert("RGBA")
        k = img.width / model["texture_size"][0]
        return img.crop([round(c * k) for c in (u, v, u + w, v + h)])

    outer = lambda s: "_outer_layer" in s.get("texture", "") and cut(assets_dir() / "textures" / f"{s['texture']}.png", *s["uv"]).getextrema()[3][1] > 0
    layers = [s for q in (part, *part.get("parts", [])) for s in seen(q) if outer(s) or s.get("texture", "").endswith("_eyes") and s["uv"] == box["uv"]]  # glowing eyes and the outer skin of a drowned are pictures of their own

    def face(u, w):
        img = cut(source, u, v, w)
        for s in layers:
            img.alpha_composite(cut(assets_dir() / "textures" / f"{s['texture']}.png", s["uv"][0] + u - box["uv"][0], s["uv"][1], w).resize(img.size, Image.NEAREST))
        return img.resize((round(w), round(H)), Image.NEAREST)
    mid, out, z2 = (x0 + x1) / 2, [], z1
    for shapes, (dx, dy, dz) in [(seen(part), (0, 0, 0)), *((seen(q), q.get("position", (0, 0, 0))) for q in part.get("parts", []) if q["name"] not in hidden)]:
        for s in shapes:
            (l, b, _), (r, h, z) = place(s, (dx, dy, dz), s.get("inflate", 0) if outer(s) else 0)  # the face goes on top of an outer skin
            if s["type"] != "block" or z <= z1 or not l < mid < r or any(s.get("rotation", ())):
                continue
            if r - l <= x1 - x0:  # a nose, beak or snout
                if z < z1 + 1:
                    continue
                edge = np.array(cut(source, s["uv"][0], s["uv"][1] + s["to"][1] - s["from"][1] - 1, s["to"][0] - s["from"][0], 1).convert("RGB")).reshape(-1, 3).mean(0) if not s.get("texture") else (90, 90, 90)
                out.append((l - mid, r - mid, b - y0, h - y0, z, edge))
            elif b <= (y0 + y1) / 2 <= h:  # a slime's jelly, a breeze's mask: the face goes on the outside
                z2 = max(z2, z)
    if part["name"] == "body" and any(top > y1 - y0 + 2 for _, _, _, top, *_ in out):  # a horse: the neck and head are no part of their own
        raise ValueError(f"a {temp['model']['name']} has its head in its body part: no place for a face")
    k = part.get("scale", [1])[0] * model.get("scale", [1])[0]  # an enderman's head is drawn bigger than its box, a ghast all of it
    return SimpleNamespace(part=part["name"], w=(x1 - x0) * k, h=(y1 - y0) * k, d=(z1 - z0) * k, x=mid * k, y=z2 * k, z=y0 * k, front=face(u, W),
                           sides={-1: face(u - D, D), 1: face(u + W, D)}, noses=[(*(v * k for v in n[:5]), n[5]) for n in out])


class PaintedFace:
    __doc__ = "A painted face; see FEELINGS and STYLES. clean=False keeps the face of the skin below, for a beard. skin='#C08A6A' when a mask or hood is taken for skin.\n`look` changes a style: iris_color, brow_color, x, y (place of the eyes), mouth (its height), or any other measure of it.\njaw=True lets the chin of a person, zombie, skeleton or villager go down with the mouth. depth=True, for the same ones and piglins: eyes and mouth are holes in the head, lids stand out, and the eyes are square.\n\n" + HELP

    def __init__(self, mob, style="own", clean=True, skin=None, jaw=False, depth=False, **look):
        if style not in STYLES:
            raise ValueError(f"no style {style!r}; there are {', '.join(STYLES)}")
        self.p, self.mob, self.style = mob.p, mob, {**STYLES[style]}
        name = next(t for t in self.p.data["templates"] if t["id"] == mob.d["temp"])["model"]["name"]
        if name in _SIDEWAYS:
            raise ValueError(f"a {name} has its eyes on the sides or on top of its head: a painted front looks wrong")
        if jaw and (name not in _PEOPLE or self.style["flat"]):
            raise ValueError(f"no jaw for {name} in this style; people, zombies, skeletons, villagers and their kin have one, in every style but screen")
        if depth and (name not in _DEEP or self.style["flat"] or jaw):
            raise ValueError(f"no depth for {name} in this style; people, zombies, skeletons, piglins, villagers and their kin can have it, in every style but screen and without jaw=True")
        self.deep = depth
        self.own, mine = OWN.get(name), {**EYES.get(name, {})} if style == "own" else {}
        eyes = mine.pop("eyes", self.own and self.own["eyes"])
        colors = {k: mine.pop(k) for k in ("iris_color", "brow_color") if k in mine}
        self.style.update(mine)
        if depth and self.style["round"] > .3:  # round eyes look wrong in a hole with a square lid: a mob keeps its colours, places and sizes, anybody else gets the blocky face
            self.style.update({k: STYLES["block"][k] for k in ("round", "line", "lash", "iris", "pupil", "slot", "shine", "raised")} if mine else STYLES["block"])
        head = head_of(mob)
        part, w, h, x, y, z, front, noses = head.part, head.w, head.h, head.x, head.y, head.z, head.front, head.noses
        unit = min(w / 8, h / 7)  # every face is painted for a head at least 8 wide and 7 high, and the card brings it to size
        self.w, self.h = w / unit, h / unit
        self.skin, found = self._skin(front, clean, skin)
        self.colors = {**found, **colors, **{k: look.pop(k) for k in ("iris_color", "brow_color") if k in look}}
        if unknown := look.keys() - self.style.keys():
            raise ValueError(f"a face has no {sorted(unknown)}; it has iris_color, brow_color, {', '.join(self.style)}")
        s = self.style
        s["y"] += (self.h - 8) * .55  # longer heads, as a villager's: eyes above the nose
        if own := self.own:
            if own["white"] and s["white"] == _BASE["white"]:
                s.update(white=own["white"], iris=0)
            if own["rows"] and own["mouth"] != "painted":
                s["y"], s["x"] = (h - (own["rows"][0] + own["rows"][1] + 1) / 2 * h / len(self.pixels)) / unit, s["x"] + .5 * ("x" not in mine)
            elif own["rows"]:
                s["y"] -= .7
        side, eyes = own and own["side"], [(-1, None, None, 1), (1, None, None, 1)] if eyes is None else eyes
        self.eyes = [] if side and "eye" in side else [(0, 0, s["y"], e[3]) if not e[0] else e for e in eyes]
        self.roof = self.h  # no mouth goes above this
        for left, right, low, top in ([v / unit for v in n[:4]] for n in noses):  # make room around it
            if low < s["mouth"] + .5:
                self.roof = min(self.roof, (low if low > .8 else top) - .3)  # under a nose, or behind one that hangs down to the chin
            if own:
                if right > s["x"] - s["w"] / 2 + .5 and own["mouth"] != "painted":
                    s["y"] = max(s["y"], top + s["h"] / 2 - .5)
                continue
            if right > s["x"] - s["w"] / 2 and low < s["y"] < top + s["h"] / 2:
                s["y"] = min(top + s["h"] / 2, self.h - s["h"] / 2)
            if low < s["mouth"] + .5 and top > s["mouth"] - .5:
                if low > .8:
                    s["mouth"] = low - .4
                else:
                    s["size"] = max(s["size"], min(right - left + 2.6, self.w - .8))
        self.style.update(look)
        self.now, self.last, self.made = dict(NEUTRAL), None, {}
        self.jaw = self.fangs = None
        self.feelers = [(s, mob[n]) for s, n in ((-1, "right_tendril"), (1, "left_tendril"))] if name == "warden" else []
        if own and own["mouth"] == "jaw":
            snout = max(noses, key=lambda n: (n[4], n[1] - n[0]), default=None)
            if not snout:
                snout = (-.27 * w, .27 * w, 0, .4 * h, y, np.array(front.convert("RGB"))[-1, 1:-1].reshape(-1, 3).mean(0))
            self._make_jaw(mob[part], x, y, z, snout, own["fangs"])
        elif own and own["mouth"] == "fangs":
            self._make_fangs(mob[part], x, y, z, unit)
        elif name == "guardian":
            mob["eye"].key(0, visible=False)
        elif own and own["mouth"] not in ("", "painted"):
            self.jaw, self.gape = mob[own["mouth"]], 28
        self.below, self.chin = 2 if jaw else 0, None  # room on the picture for a chin that goes down
        if jaw:
            low, size = np.array((x - w / 2, z, y - head.d)), np.array((w, h, head.d))

            def pixel(side, at):
                a, b, c = (at - low) / size
                pic, across = {"right": (head.sides[-1], c), "left": (head.sides[1], 1 - c)}.get(side, (self.skin, a))
                return pic.convert("RGB").getpixel((min(int(across * pic.width), pic.width - 1), min(int((1 - b) * pic.height), pic.height - 1)))
            block = ((x - w / 2 + .03, z + .03, y - head.d * .7), (x + w / 2 - .03, z + 2 * unit, y - .02), pixel)
            self.chin = build(mob, "chin", [{"name": "chin", "position": (0, 0, 0), "boxes": [block]}], mob[part])
        self.rim = rim = 0 if own else M  # from far away a see-through rim eats into the edge, and the old eyes show at the corner; .16 wider for the same reason
        self.cards, self.tag = [self] if self.eyes or not own else [], ""
        for s in (-1, 1) if side else ():
            c = copy.copy(self)
            c.w, c.made, c.tag, c.turn = head.d / unit, {}, f"side{s}_", s
            c.skin = self._wipe(np.array(head.sides[s].convert("RGB")).astype(float), side["rows"], side["cols"], None, -s)
            c.eyes = [(s, (side["eye"][0] - head.d / 2) / unit, (h - side["eye"][1]) / unit, 1)] if "eye" in side else []
            self.cards.append(c)
        self.unit = unit
        self.bars, self.lids = [], []
        if self.style["raised"] and self.style["brow"] and not (own and own["eyes"]):
            hair = "#%02X%02X%02X" % tuple(map(int, _mix(self.colors["brow_color"], self.tone, .14)))  # or it is lost in front of the hair
            self.bars = [(eye, self._cube(mob[part], "brow", hair, x, y + .27, z, self.style["long"] * unit, .5, self.style["brow"] * unit).set(shadows=True)) for eye in self.eyes]
            self.foot = x, z
            self._lift(0, self.now)
        if depth:
            boxes, img, k = body_of(mob)[2](body_of(mob)[1][part])
            img, k = img.resize((img.width * 8, img.height * 8), Image.NEAREST), k * 8
            bare, (u, v, wide, high, _) = np.array(img), boxes[0].sides()["front"]
            bare[round((v + .25) * k):round((v + high - .25) * k), round((u + .25) * k):round((u + wide - .25) * k), 3] = 0  # the head is open in front, or nothing could lie in it; without the rim light shows at the edges
            dress(mob[part], part, bare)
            skin = "#%02X%02X%02X" % _mix(self.tone, (0, 0, 0), .2)  # darker than the face, or one sees only their corners
            for eye in self.eyes:
                self.lids.append((eye, *(self._cube(mob[part], name, skin, x, y + .2, z, (self.style["w"] * eye[3] + .16) * unit, .3, unit).set(shadows=True) for name in ("lid", "lower lid"))))
            self.foot = x, z
            self._lift(0, self.now)
        for c in self.cards:
            s, c.sheets = getattr(c, "turn", 0), {}
            for layer, picture in c._pictures(self.now).items():
                c.sheets[layer] = mob.p.shape("surface", "face", mob[part]).set(shadows=self.deep, ssao=False, backfaces=False)  # the head itself is open and casts none
                c.sheets[layer].key(0, "instant", pos_x=x + s * (w / 2 + .05), pos_y=y + .05 - DEEP[layer] * unit - (head.d / 2 if s else 0), pos_z=z - (rim + c.below) * unit, rot_z=90 * s, texture_obj=picture,
                                    sca_x=((c.w + 2 * rim) * unit + .16) / B, sca_z=(c.h + 2 * rim + c.below) * unit / B, **(dict(emissive=1) if self.style["flat"] and c.eyes else {}))
            c.card = c.sheets[""]

    # skin
    def _skin(self, front, clean, skin):
        """The front of the head without the face painted on it, and the colours of eyes and hair."""
        a = np.array(front.convert("RGB")).astype(float)
        h, w, _ = a.shape
        self.pixels = a
        low = a[h // 4:, 1:-1].reshape(-1, 3)
        bright = low.sum(1)
        skin = np.array(_rgb(skin), float) if skin else np.median(low[(bright >= np.percentile(bright, 25)) & (bright <= np.percentile(bright, 92))], 0)
        near = np.abs(a - skin).sum(2) < max(60, .22 * skin.sum())
        rows = np.arange(h) >= h // 4
        good = a[near & rows[:, None]]
        hsv = lambda c: colorsys.rgb_to_hsv(*c / 255)
        away = lambda c: abs((hsv(c)[0] - hsv(skin)[0] + .5) % 1 - .5) * hsv(c)[1]  # another colour than the skin, not just darker
        eye = max(a[h // 4 + 1:max(h // 4 + 2, h - 2), 1:-1].reshape(-1, 3), key=away)
        eye = eye if away(eye) > .06 else (74, 74, 82) if self.style["slot"] == "block" else (58, 110, 165)  # black eyes stay black there
        top = a[0].mean(0)
        hair = top * .85 if top.sum() < skin.sum() * .75 else skin * .35
        if skin.sum() < 120:  # black lines on a black head
            hair, self.style["ink"] = skin * .5 + 90, self.style["ink"] if self.style["flat"] or self.style["ink"] != _BASE["ink"] else "#A78BC8"
        if self.own:
            a, eye = a.copy(), self.own["iris"]
            if self.own["ink"] and not self.style["flat"]:
                self.style["ink"] = self.own["ink"]
            if self.own["rows"]:
                a = np.array(self._wipe(a, self.own["rows"], self.own["cols"], self.own["tone"], 0)).astype(float)
        elif clean and len(good):
            rnd = random.Random(3)
            for yy in range(1 if self.style["kind"] == "coal" else h // 4, h):  # a snow golem's coal goes higher
                for xx in range(w):
                    if not near[yy, xx]:
                        a[yy, xx] = good[rnd.randrange(len(good))]
        self.tone = tuple(skin.round())
        return Image.fromarray(a.clip(0, 255).astype(np.uint8)), dict(iris_color=eye if isinstance(eye, str) else tuple(int(v) for v in eye), brow_color=tuple(int(v) for v in hair))

    def _wipe(self, a, rows, cols, tone, side):
        """Fill in the old eyes with pixels from around them. side: 0 both, -1 at the left edge of the picture, 1 at the right."""
        a, rnd, (r0, r1), (c0, c1), w = a.copy(), random.Random(3), rows, cols, a.shape[1]
        for left in ((True,), (True, False), (False,))[1 if not side else 0 if side < 0 else 2]:
            span = lambda more: slice(max(0, c0 - more), c1 + more) if left else slice(max(0, w - c1 - more), w - c0 + more if w - c0 + more < w else w)
            around = a[max(0, r0 - 2):r1 + 3, span(2)].reshape(-1, 3)
            middle = np.array(_rgb(tone), float) if tone else np.median(around, 0)
            good = around[np.abs(around - middle).sum(1) < 50]
            part = a[r0:r1 + 1, span(0)]
            for i in zip(*np.where(np.abs(part - middle).sum(2) >= 50)) if len(good) else ():
                part[i] = good[rnd.randrange(len(good))]
        return Image.fromarray(a.clip(0, 255).astype(np.uint8))

    # jaws and fangs, real little cubes
    def _cube(self, parent, name, color, x, y, z, w, d, h):
        return self.p.shape("cube", name, parent).set(shadows=False, ssao=False).key(0, mix_color=color, mix_percent=1, pos_x=x, pos_y=y, pos_z=z, sca_x=w / B, sca_y=d / B, sca_z=h / B)

    def _make_jaw(self, head, x, y, z, snout, fangs):
        """A jaw inside the snout, on a hinge in the head. Shut it can't be seen."""
        left, right, low, top, front, color = snout
        w, tall, back = right - left, top - low, y - 2.5
        d, lip = front - back - .15, min(.9, .35 * tall)
        self.jaw = self.p.folder("jaw", head).key(0, pos_x=x + (left + right) / 2, pos_y=back, pos_z=z + low + .05)
        self.gape = math.degrees(math.asin(min(.6, min(1.7, .75 * tall) / d)))
        deep = lambda high: math.sqrt(max(.5, (d - .1) ** 2 - high ** 2))  # so far forward and no more, or its upper edge comes through the snout when the jaw tips
        inner = min(1.5, tall - lip - .2)
        self._cube(self.jaw, "jaw lower", "#%02X%02X%02X" % tuple(int(v * .93) for v in color), 0, d / 2, 0, w - .1, d, lip)
        self._cube(self.jaw, "jaw inside", self.style["inside"], 0, deep(lip + inner) / 2, lip - .05, w - .3, deep(lip + inner), inner)
        self._cube(self.jaw, "jaw floor", self.style["inside"], 0, deep(lip + .1) / 2, lip - .05, w - .3, deep(lip + .1), .1)
        self._cube(self.jaw, "tongue", self.style["tongue"], 0, deep(lip + .3) / 2 - .1, lip - .05, w * .5, deep(lip + .3) - .2, .25)
        for s in (-1, 1) if fangs else ():
            self._cube(self.jaw, "fang", "#F4EEE0", s * (w / 2 - .4), deep(lip + .8) - .2, lip - .05, .45, .3, .8)

    def _make_fangs(self, head, x, y, z, unit):
        self.fangs = []
        for s in (-1, 1):
            f = self.p.folder("fang", head).key(0, pos_x=x + s * 1.1 * unit, pos_y=y + .35, pos_z=z + 1.7 * unit)
            self._cube(f, "fang", "#5A4638", 0, 0, -1.8 * unit, 1.2 * unit, 1, 2 * unit)
            self._cube(f, "fang tip", "#E6DAC0", 0, 0, -3.1 * unit, .7 * unit, .6, 1.4 * unit)
            self.fangs.append((s, f))

    def _open(self, frame, st, ease="instant"):
        if self.jaw:
            self.jaw.key(frame, ease, rot_x=self.gape * st["open"])
        for s, f in self.feelers:
            f.key(frame, ease, rot_y=s * (16 * min(1, st["lift"]) + 26 * min(0, st["smile"]) * (st["open"] < .3) + 18 * st["open"]))
        for s, f in self.fangs or ():
            f.key(frame, ease, rot_y=s * 24 * st["open"])

    # painting
    def _brow(self, st, s, x, y, size):
        """Where the middle of the brow over an eye is, and how it leans."""
        k = self.style
        much = (st["right"] if s < 0 else st["left"]) * (1 - k["droop"])
        up = (k["y"] if y is None else y) + k["h"] / 2 * size * max(1, .55 + .45 * much) + k["gap"] + st["lift"] + (st["cock"] if s > 0 else 0)
        return s * (k["x"] if x is None else x), min(up, self.h - .3) if self.own else up, math.radians(st["brow"]) * s

    def _pictures(self, st):
        """The face as a picture in the project, and with depth what lies behind it, as in DEEP."""
        if self.own and self.own["mouth"] != "painted":  # the mouth is no part of the picture
            st = {**st, **{k: NEUTRAL[k] for k in ("smile", "open", "wide", "skew", "teeth", "tongue")}}
        if self.tag:  # a side of the head: its eye looks a little forward
            st = {**st, "gaze": (-.4 * self.turn, st["gaze"][1]), **dict.fromkeys(("blush", "sweat", "vein", "shade"), 0)} if self.eyes else NEUTRAL
        key = json.dumps(st, sort_keys=True)
        if key not in self.made:
            behind, self.made[key] = {}, {}
            for layer, picture in {"": self.paint(st, behind), **behind}.items():
                b = io.BytesIO()
                picture.save(b, "PNG")
                same = b.getvalue()
                if same not in self.made:  # the teeth of two shut mouths are the same picture
                    self.made[same] = self.p._made(f"face_{self.mob.id[:6].lower()}_{self.tag}{len(self.made)}.png", same, "texture")
                self.made[key][layer] = self.made[same]
        return self.made[key]

    def paint(self, st, behind=None):
        """The face as a picture, with some empty room around it. With depth it has holes, and the pictures for `behind` it go in there."""
        y, k, rim = self.style, 2 * S, self.rim
        W, H, fall = round((self.w + 2 * rim) * k), round((self.h + 2 * rim + self.below) * k), self._fall(st)
        at = lambda px, py: ((px + self.w / 2 + rim) * k, (self.h + rim - py) * k)
        img = Image.new("RGBA", (W, H))
        blank = self.tag and not self.eyes  # a side of the head that only covers old eyes
        if not y["flat"] or blank:
            skin = self.skin.resize((round(self.w * k), round(self.h * k)), Image.NEAREST)
            img.paste(skin, (rim * k, rim * k))
            if fall:  # the lowest two rows go down, the row above them fills the gap
                top = skin.height - 2 * k
                img.paste(skin.crop((0, top - k, skin.width, top)).resize((skin.width, k + round(fall * k))), (rim * k, rim * k + top - k))
                img.paste(skin.crop((0, top, skin.width, skin.height)), (rim * k, rim * k + top + round(fall * k)))
        face = Image.new("L", (W, H))
        ImageDraw.Draw(face).rectangle((rim * k, rim * k, W - rim * k - 1, round((rim + self.h + fall) * k) - 1), fill=255)
        ink, tone = _rgb(y["ink"]), self.tone
        holes, planes = Image.new("L", (W, H)), {k: Image.new("RGBA", (W, H)) for k in DEEP if k}

        def sink(name, mask):
            """What shows inside `mask` lies deeper than the face."""
            nonlocal holes
            if self.deep:
                planes[name].paste(img, (0, 0), mask)
                if name == "mouth":  # the wall round the eyes is nearer than the mouth and must not show in it
                    wide, eyes = (m.resize((W // 8, H // 8)).filter(ImageFilter.MaxFilter(n)).resize((W, H)) for m, n in ((mask, 9), (holes, 5)))
                    planes["eyes"].putalpha(ImageChops.subtract(planes["eyes"].getchannel("A"), ImageChops.subtract(wide, eyes)))
                holes = ImageChops.lighter(holes, mask)

        eyes, looking = Image.new("L", (W, H)), False  # all of the eyes as they are painted, for the mouth to keep clear of

        def layer(fill, mask, strength=1.0):
            nonlocal holes, eyes
            if looking and strength == 1:  # a soft glow is no part of the eye
                eyes = ImageChops.lighter(eyes, mask)
            if self.deep:
                holes = ImageChops.subtract(holes, mask)  # what is painted later lies on the face again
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

        if y["visor"] and not blank:
            a, b = (self.w / 2, 0) if self.own else (3.6, 1)  # all of an animal's front, or its own eyes show beside it
            layer("#0A1016", shape([(-a, b), (a, b), (a, self.h - b), (-a, self.h - b)]))
        if st["shade"]:
            m = Image.new("L", (W, H))
            m.paste(Image.linear_gradient("L").rotate(180).resize((W, round(self.h * k * .8))), (0, rim * k))
            layer((30, 24, 70), ImageChops.multiply(m, face), .75 * st["shade"])
        ex, ey, grow = y["x"], y["y"], y["h"] / 2
        if st["blush"]:
            for s in (-1, 1):
                layer(y["blush"], shape(ovals=[(s * (ex + .7), ey - grow - .3, .95, .5)]), .55 * st["blush"])
                if y["lash"] >= .5:
                    for i in (-.35, 0, .35):
                        stroke([(s * (ex + .7) + i - .1, ey - grow - .55), (s * (ex + .7) + i + .1, ey - grow - .1)], .08, _mix(y["blush"], (160, 20, 40), .5))

        first, main = y, (ex, ey, grow)
        for s, x_, y_, size in self.eyes:
            much = st["right"] if s < 0 else st["left"]
            ex, ey, grow = main[0] if x_ is None else x_, main[1] if y_ is None else y_, main[2] * size
            y = first if size == 1 else {**first, **{k: first[k] * size for k in ("w", "h", "iris", "pupil", "shine")}, **{k: first[k] * max(.6, min(size, 1)) for k in ("line", "lash")}}
            cx = s * ex
            rw, rh = y["w"] / 2 * (1 + .12 * max(0, much - 1)), grow * max(1, .55 + .45 * much)
            much *= 1 - y["droop"]
            if y["shut"]:
                much = max(1, much) if much > 1.3 or st["brow"] > 20 else 0
            if y["marks"] and not st["eyes"]:
                for a, long in ((-.45, 1.5), (.35, .9)):
                    layer(y["marks"], shape([(cx + a - .22, ey - grow * .5), (cx + a + .22, ey - grow * .5), (cx + a + .22, ey - grow * .5 - long), (cx + a - .22, ey - grow * .5 - long)]))
            edge, turn = y["rim"] or ink, math.radians(y["tilt"]) * s
            spin = lambda a, b, mx=cx, my=ey, u=math.cos(turn), v=math.sin(turn): (mx + (a - mx) * u - (b - my) * v, my + (a - mx) * v + (b - my) * u)
            part = lambda *polys, ovals=(): shape(*[[spin(*c) for c in q] for q in polys], ovals=[(*spin(a, b), *size) for a, b, *size in ovals])
            line = lambda points, *more: stroke([spin(*c) for c in points], *more)
            looking = True
            if st["eyes"]:
                self._sign(st["eyes"], cx, ey, s or 1, size, stroke, shape, layer, ink)
            else:
                gx, gy = st["gaze"]
                sees = y["iris"] or y["pupil"]
                if not sees:  # the whole eye wanders
                    cx, cyy = cx + gx * .5, ey + gy * .4
                else:
                    cyy = ey
                n = 2 + 8 * (1 - y["round"])
                pts = [(cx + rw * math.copysign(abs(math.cos(t)) ** (2 / n), math.cos(t)), cyy + rh * math.copysign(abs(math.sin(t)) ** (2 / n), math.sin(t))) for t in np.linspace(0, 2 * math.pi, 72)]
                grown = lambda more: part([(cx + (a - cx) * (1 + more / rw), cyy + (b - cyy) * (1 + more / rh)) for a, b in pts])
                slant = math.tan(math.radians(st["brow"])) * .55 * s  # an angry lid falls towards the nose
                top = lambda px: min(cyy + rh, cyy - rh + 2 * rh * min(1, much) + slant * (px - cx) - (abs(slant) * rw if cuts else 0))
                cuts = st["brow"] > 0 or st["brow"] < 0 and not y["brow"]  # without a brow the lid shows sadness too
                low = lambda px: cyy - rh + st["low"] * rh * (1 - .35 * ((px - cx) / rw) ** 2)
                xs = np.linspace(cx - rw * 1.4, cx + rw * 1.4, 30)
                if y["lid"] and (much < 1 or cuts):  # the lid itself, behind what is open
                    layer(edge, grown(y["line"]))
                    layer(y["lid"], grown(0))
                if much < .12:
                    line([(px, cyy - rh * .35 - .28 * (1 - ((px - cx) / rw) ** 2)) for px in np.linspace(cx - rw, cx + rw, 16)], max(.5 if y["grid"] else .22, y["lash"] * .8), ink)
                else:
                    def cut(eye, more=0):
                        if much < 1 or cuts:
                            eye = ImageChops.subtract(eye, part([(px, top(px) + more) for px in xs] + [(xs[-1] + 1, 20), (xs[0] - 1, 20)]))
                        if st["low"]:
                            eye = ImageChops.subtract(eye, part([(px, low(px) - more) for px in xs] + [(xs[-1] + 1, -9), (xs[0] - 1, -9)]))
                        return eye
                    eye = cut(grown(0))
                    inside = lambda *polys, ovals=(): ImageChops.multiply(eye, part(*polys, ovals=ovals))
                    if y["glow"]:
                        for more, strong in ((.75, .3), (.35, .55)):
                            layer(y["glow"], ImageChops.multiply(face, cut(grown(more), more)), strong)
                    if y["line"] and not y["lid"]:  # an outline all round: the same eye a bit bigger, behind it
                        layer(edge, cut(grown(y["line"]), y["line"]))
                    layer(y["white"] or ink, eye)
                    if y["core"]:
                        ox, oy = cx + gx * rw * .2, cyy + gy * rh * .2
                        layer(y["core"], ImageChops.multiply(eye, part([(ox + (a - cx) * .5, oy + (b - cyy) * .5) for a, b in pts])))
                    if y["facets"]:
                        layer(y["facets"], inside(ovals=[(cx + .46 * i + .23 * (j % 2), cyy + .4 * j, .15, .15) for i in range(-6, 7) for j in range(-8, 9)]))
                    if sees:
                        ir = max(y["iris"], y["pupil"] * 1.2) / 2
                        ix, iy = cx + gx * max(0, rw - ir * .8), cyy + gy * max(0, rh - ir * y["tall"] * .8)
                        if y["iris"]:
                            r = ir * (.72 + .28 * st["pupil"])
                            color = self.colors["iris_color"]
                            if y["grid"]:
                                layer(color, inside([(ix - r, iy - r), (ix + r, iy - r), (ix + r, iy + r), (ix - r, iy + r)]))
                            else:
                                layer(_mix(color, (0, 0, 0), .45), inside(ovals=[(ix, iy, r, r * y["tall"])]))
                                layer(_mix(color, (255, 255, 255), .12), inside(ovals=[(ix, iy - r * .12 * y["tall"], r * .84, r * .8 * y["tall"])]))
                                if y["tall"] > 1:
                                    layer(_mix(color, (255, 255, 255), .5), inside(ovals=[(ix, iy - r * .6 * y["tall"], r * .6, r * .34 * y["tall"])]))
                                    layer(_mix(color, (0, 0, 0), .6), inside(ovals=[(ix, iy + r * .75 * y["tall"], r * .95, r * .5 * y["tall"])]))
                        if y["pupil"]:
                            r, dot, wide = y["pupil"] / 2 * st["pupil"], y["dot"] or ("#FFF4E0" if y["fangs"] else _BASE["ink"]), st["pupil"]
                            if y["slot"] == "slit":  # thin in fright, nearly round for something it loves
                                thin = max(.09, r * (.1 + .42 * wide ** 2))
                                layer(dot, inside(ovals=[(ix, iy, thin, max(thin, rh * .84))]))
                            elif y["slot"] == "bar":
                                u, v = min(rw * .72, r * 1.5), r * .5
                                layer(dot, inside([(ix - u, iy - v * .6), (ix - u * .85, iy - v), (ix + u * .85, iy - v), (ix + u, iy - v * .6), (ix + u, iy + v * .6), (ix + u * .85, iy + v), (ix - u * .85, iy + v), (ix - u, iy + v * .6)]))
                            elif y["slot"] == "block":  # as high as the eye and near the nose, one colour; small in fright
                                r, high, color = r ** .6 * .5 ** .4, rh * min(1, .3 + .7 * wide) * (1 - .22 * abs(gy)), self.colors["iris_color"]
                                bx, by = cx + max(-1, min(1, 1.6 * gx - s)) * (rw - r), cyy + gy * (rh - high)
                                box = lambda low, up: inside([(bx - r, by + low * high), (bx + r, by + low * high), (bx + r, by + up * high), (bx - r, by + up * high)])
                                layer(_mix(color, (0, 0, 0), .25), box(-1, 1))
                            elif y["slot"] == "square":
                                layer(dot, inside([(ix - r, iy - r), (ix + r, iy - r), (ix + r, iy + r), (ix - r, iy + r)]))
                            elif y["slot"] == "wave":
                                stroke([spin(ix + r * u, iy - r * .42 * math.cos(u * 2 * math.pi)) for u in np.linspace(-1.1, 1.1, 40)], r * .5, dot, eye)
                            else:
                                layer(dot, inside(ovals=[(ix, iy, r, r * y["tall"])]))
                        if y["shine"]:
                            r = y["shine"] / 2 * (.6 + .4 * st["pupil"])
                            layer("#FFFFFF", inside(ovals=[(ix - ir * .4, iy + ir * .45 * y["tall"], r, r * 1.15), (ix + ir * .42, iy - ir * .45 * y["tall"], r * .5, r * .5)]))
                    elif y["shine"]:
                        layer("#FFFFFF", inside(ovals=[(cx - .16 * max(1, rw), cyy + rh * .4, y["shine"] / 2, y["shine"] / 2), *([(cx + rw * .35, cyy - rh * .35, y["shine"] / 5, y["shine"] / 5)] if y["shine"] > .5 else [])]))
                    if self.deep:  # the wall of the hole, for who looks in from the side
                        planes["eyes"].paste((*_mix(tone, (0, 0, 0), .45), 255), (0, 0), grown(.6))
                    sink("eyes", eye)
                    if y["lash"]:
                        lid = [(px, min(top(px), cyy + rh * max(0, 1 - abs((px - cx) / rw) ** n) ** (1 / n))) for px in np.linspace(cx - rw, cx + rw, 30)]
                        line(lid, y["lash"], ink)
                        for i in range(max(y["lashes"], y["lash"] >= .5)):  # lashes outwards
                            a, b = lid[29 - 4 * i if s > 0 else 4 * i]
                            line([(a, b), (a + s * (.42 - .1 * i), b + .28 + .12 * i)], .2, ink)
            looking = False
            if y["brow"] and not y["raised"] and not (self.own and self.own["eyes"]):
                _, top_y, tilt = self._brow(st, s, x_, y_, size)
                half = y["long"] / 2
                q = lambda u, v: (s * ex + u * math.cos(tilt) - v * math.sin(tilt), top_y + u * math.sin(tilt) + v * math.cos(tilt))
                ts = np.linspace(-1, 1, 14)
                bend = .16 if not y["grid"] else 0
                thick = lambda t: y["brow"] / 2 * (1 - y["taper"] * (t * s + 1) / 2)
                hair = self.colors["brow_color"]
                for more, color in ((.09, _mix(hair, tone, .55)), (0, hair)) if not y["grid"] else ((0, hair),):  # a light rim, or it is lost in front of the hair
                    layer(color, shape([q(t * (half + more), bend * (1 - t * t) + thick(t) + more) for t in ts] + [q(t * (half + more), bend * (1 - t * t) - thick(t) - more) for t in ts[::-1]]))
            if st["tear"] and not y["flat"] and size > .7:
                end = ey - grow - st["tear"] * (ey - grow + .2)
                layer("#7FD0FF", ImageChops.multiply(face, shape([(s * ex - .55, ey - grow * .4), (s * ex + .55, ey - grow * .4), (s * ex + .7, end), (s * ex - .7, end)])), .85)
                layer("#D8F3FF", ImageChops.multiply(face, shape([(s * ex - .3, ey - grow * .5), (s * ex - .05, ey - grow * .5), (s * ex - .05, end), (s * ex - .35, end)])))
        if not self.own or self.own["mouth"] == "painted":
            if y["grid"]:
                eyes = eyes.resize((W * y["grid"] // k, H * y["grid"] // k), Image.NEAREST).resize((W, H), Image.NEAREST)
            self._mouth(st, shape, stroke, layer, sink, ink, eyes)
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

        def done(img):
            out = img.resize((W // 2, H // 2), Image.NEAREST if y["grid"] else Image.LANCZOS)
            out.putalpha(out.getchannel("A").point(lambda v: 255 if v > 127 else 0))  # half see-through edges would show the sky
            return out
        if self.deep:
            img.putalpha(ImageChops.subtract(img.getchannel("A"), holes))
            back = Image.new("RGBA", (W, H))
            back.paste((*_mix(_rgb(y["inside"]), (0, 0, 0), .35), 255), (round((rim + .3) * k), round((rim + .3) * k), W - round((rim + .3) * k), H - round(rim * k)))
            back.alpha_composite(planes["mouth"])
            behind.update({name: done(p) for name, p in {**planes, "mouth": back}.items()})
        return done(img)

    def _sign(self, kind, cx, cy, s, size, stroke, shape, layer, ink):
        r, t = min(1.15, self.style["w"] / 2 + .35) * size, size * max(.5 if self.style["grid"] else .3, self.style["lash"])
        arc = lambda up: [(cx + r * u, cy + size * up * (.75 * (1 - u * u) - .3)) for u in np.linspace(-1, 1, 20)]
        if kind == "happy":
            stroke(arc(1), t, ink)
        elif kind == "line":
            stroke(arc(-.6), t, ink)
        elif kind == "squeeze":
            stroke([(cx + s * r, cy + .75 * size), (cx - s * r * .7, cy), (cx + s * r, cy - .75 * size)], t, ink)
        elif kind == "cross":
            for a in (1, -1):
                stroke([(cx - .8 * size, cy - a * .8 * size), (cx + .8 * size, cy + a * .8 * size)], t * 1.1, ink)
        elif kind == "spiral":
            stroke([(cx + r * u * math.cos(s * u * 15), cy + r * u * math.sin(u * 15)) for u in np.linspace(.05, 1, 60)], t * .6, ink)
        elif kind == "heart":
            f = lambda k: [(cx + k * 16 * math.sin(a) ** 3, cy + k * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))) for a in np.linspace(0, 2 * math.pi, 60)]
            layer("#8E1030", shape(f(.092 * size))), layer("#FF3B62", shape(f(.078 * size)))
            layer("#FFFFFF", shape(ovals=[(cx - .5 * size, cy + .5 * size, .16 * size, .2 * size)]))
        elif kind == "star":
            f = lambda k: [(cx + k * (1 if i % 2 == 0 else .45) * math.sin(i * math.pi / 5), cy + k * (1 if i % 2 == 0 else .45) * math.cos(i * math.pi / 5)) for i in range(10)]
            layer("#8A5A00", shape(f(1.5 * size))), layer("#FFD23B", shape(f(1.2 * size)))
        else:
            raise ValueError(f"no eyes {kind!r}")

    def _sills(self, st):
        """For every open eye how near to the middle it comes, and how high a mouth under it may go."""
        k = self.style
        for s, x, y, size in self.eyes if not st["eyes"] else ():
            much = st["right"] if s < 0 else st["left"]
            yield abs(k["x"] if x is None else x) - k["w"] / 2 * size * (1 + .12 * max(0, much - 1)), (k["y"] if y is None else y) - k["h"] / 2 * size * max(1, .55 + .45 * much) - (.3 if self.deep else 0)  # between two holes there is some face

    def _mouth(self, st, shape, stroke, layer, sink, ink, eyes):
        y = self.style
        half, smile, o = y["size"] / 2 * st["wide"], st["smile"], st["open"]
        scale = y["size"] / 3.2
        smile = max(-1, smile + y["grim"])
        if y["kind"] == "creeper":  # its own mouth: the sides go up when it is glad, the middle drops when it opens
            glad, u = max(0, smile), .8 + .2 * st["wide"]
            up, down, high, deep = .1 + glad, -1.9 + 1.7 * glad, 1.1 - 1.2 * glad, -1 - .6 * glad - .9 * o
            return layer(ink, shape([(a * u, 2.9 + b) for a, b in ((-1, high), (1, high), (1, up), (2, up), (2, down), (1, down), (1, deep), (-1, deep), (-1, down), (-2, down), (-2, up), (-1, up))]))
        if y["kind"] == "coal":
            if o > .07:
                spots = [(half * .6 * math.cos(a), 1.6 + (.3 + .8 * o) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)[:-1]]
            else:
                spots = [(half * 1.25 * v, 1.3 + smile * (.9 * v * v - .3) + st["skew"] * .4 * v) for v in np.linspace(-1, 1, 5)]
            return layer(ink, shape(*[[(a - .3, b - .3), (a + .3, b - .3), (a + .3, b + .3), (a - .3, b + .3)] for a, b in spots]))
        if y["kind"] == "arch":  # always a dark hole under an arch, taller when it roars
            tall, edge = min(2 + 2 * o, self.roof - 1.6), lambda v: max(0, 1 - abs(v) ** 2.6) ** .5
            arch = lambda more: [(v * (half + more), 1.6 + (tall + more) * edge(v)) for v in np.linspace(-1, 1, 41)] + [(v * (half + more), 1.6 - more + .75 * (1 - o) * edge(v)) for v in np.linspace(1, -1, 41)]
            layer(ink, shape(arch(y["lips"]))), layer(y["inside"], shape(arch(0)))
            if o > .3:
                hole = shape(arch(0))
                for v in np.linspace(-.7, .7, 5):
                    b = 1.6 + tall * edge(v)
                    layer("#CFE6D8", ImageChops.multiply(hole, shape([(v * half - .3, b + .3), (v * half + .3, b + .3), (v * half, b - .8)])))
            return
        if y["mute"] and o < .07:
            return
        ts = np.linspace(-1, 1, 33)
        mid = {t: y["mouth"] + smile * (.95 * t * t - .4) * min(1.2, .5 + scale / 2) + st["skew"] * .45 * t for t in ts}
        k = 2 * S
        rows, column = np.asarray(eyes)[::-1] > 127, lambda x: max(0, round((x + self.w / 2 + self.rim) * k))
        sills = np.where(rows.any(0), rows.argmax(0) / k - self.rim - self.below, 99)  # where the eyes end as they are drawn, with their outline

        def below(line, lips):
            """(height, how far it has to go down) for every point of the line without a strip of skin under the eyes."""
            lips += (.6 if y["flat"] else .45) / y["grid"] if y["grid"] else .1
            edge = [(b, b + lips - sills[column(a - lips):column(a + lips) + 1].min(initial=99)) for a in np.linspace(-half, half, 129) for b in [np.interp(a, *zip(*line))]]
            return [(b, over + (.2 if y["grid"] else min(over, .15))) for b, over in edge if over > 0]

        if o < .07:
            drop = max(0, max(mid.values()) - self.roof)
            line = [(t * half, mid[t] - drop) for t in ts]
            down = min(max((n for _, n in below(line, y["lips"] / 2)), default=0), max(0, min(b for _, b in line) - .4))
            return stroke([(a, b - down) for a, b in line], y["lips"], ink)
        tall = o * 2.3 * min(1.15, .45 + scale / 2)
        up = .5 - .38 * smile  # a smile opens downwards, a cry upwards
        edge = lambda t: max(0, 1 - abs(t) ** 2.4) ** .55
        top, low = [(t * half, mid[t] + tall * up * edge(t)) for t in ts], [(t * half, mid[t] - tall * (1 - up) * edge(t)) for t in ts]
        fall = self._fall(st)
        low = [(a, b - fall * edge(t)) for t, (a, b) in zip(ts, low)]
        rise = max(0, (1.3 if y["visor"] else .4) - fall - min(b for _, b in low))  # it stays on the head
        top, low = [(a, b + rise) for a, b in top], [(a, b + rise) for a, b in low]
        floor, peak = min(b for _, b in low), max(b for _, b in top)
        flat = min(1, (self.roof - floor) / (peak - floor))  # flatter, not lower: it stays on the head too
        sill = min((b for a, b in self._sills(st) if a < half * .8), default=peak + 1) - .35 * y["lips"]
        flat = min(flat, max((sill - floor) / (peak - floor), .5 if self.deep else .8))  # and out of the eyes, but not squashed
        if flat < 1:
            top, low = ([(a, floor + (b - floor) * flat) for a, b in row] for row in (top, low))
        if need := below(top, y["lips"] * .35 * (not y["flat"])):  # lower, and flatter where the chin leaves no room
            floor = min(b for _, b in low)
            down = min(max(n for _, n in need), max(0, floor + fall - (1.3 if y["visor"] else .4)))
            flat = max(.3, min([1] + [(b - n - floor + down) / (b - floor) for b, n in need if b > floor]))
            top, low = ([(a, floor - down + (b - floor) * flat) for a, b in row] for row in (top, low))
            tall *= flat
        inside = shape(top + low[::-1])
        if y["flat"]:
            return layer(ink, inside)
        layer(y["inside"], inside)
        teeth = "sharp" if y["fangs"] else st["teeth"]
        if st["tongue"] and teeth in ("", "top") and o > .3:
            layer(y["tongue"], ImageChops.multiply(inside, shape(ovals=[(0, low[16][1] + tall * .02, half * .62, tall * .36)])))
        sink("mouth", inside)
        if teeth == "top" and o > .1:
            layer("#FFFFFF", row := ImageChops.multiply(inside, shape(top + [(a, b - min(.55, tall * .32)) for a, b in top[::-1]])))
            sink("teeth", row)
        elif teeth == "clench":
            layer("#FFFFFF", inside)
            stroke([(t * half, (a[1] + b[1]) / 2) for t, a, b in zip(ts, top, low)], .1, ink, inside)
            for t in np.linspace(-1, 1, max(4, round(half * 2.2) + 1))[1:-1]:
                stroke([(t * half, 20), (t * half, -9)], .09, ink, inside)
            sink("teeth", inside)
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
        if over:
            self._open(frame, old, "easeinoutquad")
        self._open(frame + over, new)
        self.now = new
        return self

    def _fall(self, st):
        """How far down a chin that moves is."""
        return 1.7 * min(1, st["open"]) if self.below else 0

    def _lift(self, frame, st):
        for eye, bar in self.bars:
            across, up, tilt = self._brow(st, *eye)
            half = self.style["brow"] / 2  # a cube stands on its lower side
            bar.key(frame, "instant", pos_x=self.foot[0] + (across + half * math.sin(tilt)) * self.unit, pos_z=self.foot[1] + (up - half * math.cos(tilt)) * self.unit, rot_y=math.degrees(tilt))

        k = self.style
        for (s, x, y, size), upper, lower in self.lids:  # the same lines as in paint()
            much = st["right"] if s < 0 else st["left"]
            high = k["h"] / 2 * size * max(1, .55 + .45 * much)
            much *= 1 - k["droop"]
            middle, lean = k["y"] if y is None else y, math.tan(math.radians(st["brow"])) * .55 * s
            cuts = st["brow"] > 0 or st["brow"] < 0 and not k["brow"]
            top = middle - .3 * high if much < .12 else middle - high + 2 * high * min(1, much) - abs(lean) * k["w"] / 2 * size * cuts
            for bar, low, up, turn in ((upper, top, middle + high + .22, lean * (much >= .12) * cuts), (lower, middle - high - .1, middle - high * (1 - st["low"]), 0)):
                bar.key(frame, "instant", pos_x=self.foot[0] + s * (k["x"] if x is None else x) * self.unit, pos_z=self.foot[1] + low * self.unit, rot_y=math.degrees(math.atan(turn)), sca_z=(up - low) * self.unit / B, visible=not st["eyes"] and (bar is upper or st["low"] > 0))

    def _show(self, frame, st):
        if self.last is not None and frame < self.last:
            raise ValueError(f"the face already changes at frame {self.last}; {frame} comes too late")
        self.last = frame
        for c in self.cards:
            if c.eyes or not c.tag:
                for layer, picture in c._pictures(st).items():
                    c.sheets[layer].key(frame, "instant", texture_obj=picture)
        self._lift(frame, st)
        if self.chin:
            self.chin.key(frame, "instant", pos_z=-self._fall(st) * self.unit)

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
                self._open(frame, {**st, "open": got[0], "teeth": ""}, "linear")
                frame, before = frame + step * (2 if c in ",.!?" else 1), got
        self._show(frame, st)
        self._open(frame, st)
        return frame

    def voice(self, frame, sound, volume=1.0, pitch=1.0, start=0, length=None):
        """Play a sound, your own or "minecraft:mob/cow/say1", and open the mouth as far as it is loud. For animals, and for recorded speech. Returns the frame when it falls silent."""
        self.p.sound(sound, frame, volume, pitch, start, length)
        st, last = self.now, None
        fps = self.p.data["project"]["tempo"]
        heard = loudness(sound, 2 / fps * pitch, start, length)
        for i, loud in enumerate(heard[:max(np.flatnonzero(heard > .08), default=0) + 1]):  # many files end in silence
            much = round(min(1, loud ** .8 * 1.15) * 5) / 5  # five sizes are enough, and few pictures
            self._open(frame + 2 * i, {**st, "open": much, "teeth": ""}, "linear")
            if much != last:
                self._show(frame + 2 * i, {**st, "open": much, "wide": 1, "teeth": "top" if much > .3 else ""})
                last = much
        end = frame + 2 * i + 2
        self._show(end, st)
        self._open(end, st)
        return end
