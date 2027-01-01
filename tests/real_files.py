"""Other people's files in one short scene: a goose takes over a class. Nothing of theirs is in this repository.

Put these into packs/ of your work folder first (each keeps its author's license):
  packs/duck-mod/*.jar       Untitled Duck Mod (only its code is MIT) https://modrinth.com/mod/untitled-duck-mod
  packs/cozy-home/*.jar      Lucky's Cozy Home, MIT           https://modrinth.com/mod/cozy-home
  packs/citygen/region/*.mca Minecraft CityGen, Apache 2.0    https://github.com/chengmarc/minecraft-citygen (src/citygen/data/default_world)
Optional: a player skin of your own as packs/<name>.png; it gets the seat in the middle.
Shots: 0-71 the class in a player-built street; 72-143 the goose and its ducklings; 144-215 the lesson.
"""
import math
from pathlib import Path

from mineimator import B, Project
from mineimator.config import work
from mineimator.world_map import Land

PACKS = work() / "packs"
DUCKS, HOME = (next((PACKS / d).glob("*.jar")) for d in ("duck-mod", "cozy-home"))
p = Project("Real files", 1920, 1080, 24, "balanced")
city = Land(PACKS / "citygen/region")  # its maker marks every building with ore blocks and striped edges for a city generator; a film doesn't want them
city.swap(emerald_block="air", gold_block="air", diamond_block="air", lime_wool="stone_bricks", white_wool="stone_bricks")
city.save(work() / "worlds/real-city/region")
p.world(work() / "worlds/real-city/region", (-240, 60, -448), (0, 140, -300), origin=(-100, 64, -340))
p.sky().key(0, bg_ground_show=False, bg_sky_time=-35, bg_sky_rotation=35, bg_sunlight_strength=1.2, bg_ambient_color="#8A8FA8", bg_fog_distance=5200, bg_fog_size=3500)

NAMES = ("alex", "zuri", "noor", "kai", "steve", "sunny", "makena", "efe", "ari")
SLIM = ("alex", "noor", "makena", "efe")  # Steve is known for wide arms, Alex for thin ones
mine, class_ = next(PACKS.glob("*.png"), None), []
for i, name in enumerate(NAMES):
    x, y = (i % 5 - 2) * 2.2 if i < 5 else (i - 5 - 1.5) * 2.2, -4 if i < 5 else -6.6
    who = {"skin": mine} if i == 2 and mine else {"variant": name, "type": "slim" if name in SLIM else "wide"}
    m = p.char("human", "Own skin" if "skin" in who else name.title(), **who).at(x * B, y * B, 0, sca_x=.9375, sca_y=.9375, sca_z=.9375)
    for part in m.parts.values():
        part.key(0, rot_x=0)
    for arm in ("right_arm", "left_arm"):  # forearms flat on the desk, whose top is 16 units high
        m[arm].key(1, rot_x=-60, bend_angle_x=30)
    class_.append((m, x, y))
    p.mod_block(HOME, f"cozyhome:{('oak', 'spruce', 'birch')[i % 3]}_desk", (x - .5, y + .3, 0), facing="north", horizontal_connection="single")
p.mod_block(HOME, "cozyhome:dark_oak_desk", (-.5, 1.2, 0), "Teacher's desk", facing="south", horizontal_connection="single")
for x in (-6.8, 6):
    p.mod_block(HOME, "cozyhome:oak_lamp", (x, -3.6, 0), facing="south", lit="true", vertical_connection="single")


def bird(kind, picture, label, size):
    m = p.model((DUCKS, f"assets/untitledduckmod/geo/entity/{kind}.geo.json"), f"assets/untitledduckmod/textures/entity/{picture}.png", label)
    m.key(0, pos_x=-20 * B, pos_y=-1 * B, pos_z=0, rot_z=90, sca_x=size, sca_y=size, sca_z=size)
    return m


def waddle(m, f0, f1, x0, x1, y, step=4):
    m.key(f0 - 1, "instant")
    n = (f1 - f0) // step
    for i in range(n + 1):
        side = 1 if i % 2 else -1
        m.key(f0 + i * step, "linear", pos_x=(x0 + (x1 - x0) * i / n) * B, pos_y=y * B, rot_z=90 if x1 > x0 else -90, rot_y=7 * side)
        m["leg"].key(f0 + i * step, "linear", rot_x=32 * side), m["leg2"].key(f0 + i * step, "linear", rot_x=-32 * side)
    m.key(f0 + n * step + 2, rot_y=0), m["leg"].key(f0 + n * step + 2, rot_x=0), m["leg2"].key(f0 + n * step + 2, rot_x=0)


goose = bird("goose", "goose", "Goose", 1)
young = [bird("duck", "duckling", f"Duckling {i}", .6) for i in range(4)]
waddle(goose, 72, 136, -6, -1.6, -.6)
for i, m in enumerate(young):
    waddle(m, 72, 136, -7.4 - i * .9, -3 - i * .9, -.6, 4 if i % 2 else 2)
for m, x, y in class_:  # every head follows the goose
    m["head"].key(0, "instant", rot_x=0, rot_z=0)
    for f in range(72, 137, 8):
        gx = -6 + 4.4 * (f - 72) / 64
        m["head"].key(f, "linear", rot_z=max(-70, min(70, math.degrees(math.atan2(gx - x, -.6 - y)))), rot_x=15)
    m["head"].key(143, "instant").key(144, rot_z=max(-60, min(60, math.degrees(math.atan2(-x, 1.6 - y)))), rot_x=0)

goose.key(143, "instant").key(144, pos_x=0, pos_y=1.7 * B, pos_z=B, rot_z=180, rot_y=0)  # on the teacher's desk, facing the class
for i, m in enumerate(young):
    m.key(143, "instant").key(144, pos_x=(-3.4 + i * 1) * B if i < 2 else (i * 1 + .4) * B, pos_y=1.6 * B, pos_z=0, rot_z=180, rot_y=0)
for side, wing in ((-1, "wing"), (1, "wing2")):
    goose[wing].key(164).key(168, rot_y=0)
    for f in range(168, 192, 4):
        goose[wing].key(f, rot_y=80 * side).key(f + 2, rot_y=10 * side)
    goose[wing].key(196, rot_y=0)
goose["neck"].key(160).key(168, rot_x=-25).key(192).key(198, rot_x=0)
for i, (m, x, y) in enumerate(class_):  # they all jump
    m.key(168 + i % 3, "easeoutquad").key(172 + i % 3, "easeinquad", pos_z=9).key(177 + i % 3, pos_z=0)
    for arm, s in (("right_arm", 1), ("left_arm", -1)):
        m[arm].key(168 + i % 3).key(172 + i % 3, rot_x=-165, bend_angle_x=0).key(196).key(204, rot_x=-60, bend_angle_x=30)

s = lambda *q: [c * B for c in q]
cam = p.camera().look(0, s(-13, 13, 9), s(0, -8, 3)).look(71, s(-3, 9.5, 3.6), s(0, -7, 2), "instant")
cam.look(72, s(-3.5, 4.2, 1.1), s(-4, -2, .9)).look(143, s(-1.5, 3.4, 1.2), s(-2, -2, .9), "instant")
cam.look(144, s(4.6, 6.4, 3), s(-.4, -2, 1.2)).look(215, s(3.8, 5.8, 2.8), s(-.4, -2, 1.2))
print(p.save())
