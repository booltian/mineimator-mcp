"""Moving test of the calm poses: each is reached from standing, and kept alive with a small movement. python tests/poses_reel.py [width height] [plain], then render "Poses reel"; plain: Minecraft's own arms, without fingers, as "Poses reel plain" """
import math
import sys

from mineimator import B, Hands, PaintedFace, Project, act, climb, place, walk

plain = "plain" in sys.argv
w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
p = Project("Poses reel plain" if plain else "Poses reel", w, h, 24, "balanced")
p.sky().key(0, bg_sky_time=-40, bg_sky_rotation=-25, bg_sunlight_strength=1.1, bg_ambient_color="#8090B0")
cam = p.camera()
f = i = 0


class NoHands:
    """In the place of Hands: does nothing."""
    pose = lambda self, *a, **k: self


def shot(title, long, src=(24, 84, 25), dst=(0, 0, 17), mob="human", skin=None, feel="neutral", then=None):
    """Next place, next stretch of film, with a mob in it. Returns the mob, its hands, its x and the first frame."""
    global f, i
    x, start = i * 100 * B, f
    near = tuple(d + (s - d) * .93 for s, d in zip(src, dst))
    cam.look(start, (x + src[0], *src[1:]), (x + dst[0], *dst[1:]), "linear", cam_fov=34).look(start + long - 1, (x + near[0], *near[1:]), (x + dst[0], *dst[1:]), "instant")
    away = [(d - s) / math.dist(src[:2], dst[:2]) for s, d in zip(src[:2], dst[:2])]  # the words stand behind the mob and face the camera
    p.text(title.replace("_", " ")).at(x + dst[0] + 30 * away[0], dst[1] + 30 * away[1], dst[2] + 23, rot_z=math.degrees(math.atan2(-away[0], -away[1])), sca_x=.55, sca_y=.55, sca_z=.55, rgb_mul="#202838")
    m = p.char(mob, title.replace("_", " ").title(), **({"skin": skin} if skin else {})).at(x, 0, 0)
    face, hands = PaintedFace(m).pose(start, feel, over=0), NoHands() if plain else Hands(m).pose(start, "relaxed", over=0)
    if then:
        face.pose(start + 6, then)
    f, i = f + long, i + 1
    return m, hands, x, start


m, hands, x, s = shot("wave", 50, feel="happy", then="excited")
act(m, s + 10, "wave")
hands.pose(s + 4, "open", "right")
for j in range(7):
    m["right_arm"].key(s + 13 + 5 * j, "easeinoutsine", bend_angle_x=(60, 14)[j % 2])

m, hands, x, s = shot("point", 40, (-84, 40, 24), mob="zombie", then="surprised")
hands.pose(s + 5, "point", "right")
act(m, s + 12, "point")

m, hands, x, s = shot("think", 48, then="thinking")
hands.pose(s + 4, "fist", "right")
act(m, s + 12, "think")
m["head"].key(s + 24, "easeinoutsine").key(s + 32, rot_z=6, rot_y=-3)

m, hands, x, s = shot("scratch", 48, then="worried")
act(m, s + 12, "scratch")
for j in range(7):
    m["right_arm"].key(s + 14 + 4 * j, "easeinoutsine", bend_angle_x=(66, 56)[j % 2])

m, hands, x, s = shot("look_up", 44, (-24, 84, 20), then="surprised")
hands.pose(s + 5, "open", "right")
act(m, s + 12, "look_up")

m, hands, x, s = shot("shrug", 44, mob="skeleton", then="bored")
hands.pose(s + 6, "open")
act(m, s + 12, "shrug"), act(m, s + 38, "stand")

m, hands, x, s = shot("hips", 48, then="proud")
act(m, s + 12, "hips")
m["head"].key(s + 22, "easeinoutsine").key(s + 32, rot_z=-12, rot_y=-3)

m, hands, x, s = shot("behind_head", 48, (-34, 80, 26), (0, 0, 19), feel="relieved")
act(m, s + 14, "behind_head")
m["body"].key(s + 22, "easeinoutsine").key(s + 34, rot_x=-10)

m, hands, x, s = shot("cheer", 48, then="laugh")
hands.pose(s + 4, "fist")
act(m, s + 10, "cheer")
for j in range(3):  # small jumps
    m.key(s + 12 + 10 * j, "easeoutquad", pos_z=-.2).key(s + 17 + 10 * j, "easeinquad", pos_z=6).key(s + 22 + 10 * j, "instant", pos_z=-.2)

m, hands, x, s = shot("dance", 74, feel="happy", then="proud")
for j in range(6):
    act(m, s + 10 + 11 * j, "dance", ("right", "left")[j % 2])

m, hands, x, s = shot("push", 48, (76, 40, 24), (0, 10, 13), then="furious")
hands.pose(s + 4, "open")
p.block("cobblestone", size=(1, 1, 2), label="Too heavy").at(x, 27, 0)
act(m, s + 12, "push")
for j in range(14):
    m["body"].key(s + 16 + 2 * j, "linear", rot_z=(-1, 1)[j % 2])

m, hands, x, s = shot("carry", 70, (96, 88, 28), (0, 28, 15), then="proud")
act(m, s, "carry")
p.special("chest", parent=m["body"], label="Load").at(0, 10.5, -1.5, sca_x=.62, sca_y=.62, sca_z=.62)
walk(m, s + 8, (x, 52), free=("right_arm", "left_arm"), home="carry", on="grass")

m, hands, x, s = shot("sit", 48, (40, 74, 24), (0, 0, 13), mob="zombie", then="relieved")
p.block("slab", label="Bench", variant="oak").at(x, -10, 0)
act(m, s + 12, "sit")

m, hands, x, s = shot("sit_floor", 60, (40, 74, 24), (0, 6, 10), then="relieved")
p.block("campfire", label="Fire", lit=True).at(x, 34, 0)
act(m, s + 16, "sit_floor")
m["head"].key(s + 28, "easeinoutsine").key(s + 42, rot_z=-10, rot_x=2)

m, hands, x, s = shot("open", 48, (70, 62, 26), (0, 8, 11), then="excited")
chest = p.special("chest", label="Loot").at(x, 17, 0, rot_z=180)
act(m, s + 12, "open")
for part in ("top", "lock"):
    chest[part].key(s).key(s + 16, "easeoutback", rot_x=0).key(s + 26, rot_x=-70)
for side, m1 in (("right", 1), ("left", -1)):  # the hands go up with the lid
    m[f"{side}_arm"].key(s + 16, "easeoutback").key(s + 25, rot_x=-62, bend_angle_x=66)
m["body"].key(s + 26, "easeinoutsine").key(s + 38, rot_x=46)

m, hands, x, s = shot("torch", 48, (-40, 76, 25), then="worried")
hands.pose(s, "grip", "right", over=0)
p.block("torch", parent=m["right_arm"], label="Light").at(0, -3, -8.6, rot_x=90)
act(m, s + 12, "torch")
m["head"].key(s + 18, "easeinoutsine").key(s + 28, rot_z=-34).key(s + 34, "easeinoutsine").key(s + 44, rot_z=30)

m, hands, x, s = shot("sleep", 48, (70, 46, 34), (0, -12, 10), feel="sleepy")
p.block("bed", label="Bed", color="red", part="head").at(x, -24, 0)
place(m, s, (x, 0), pose="sleep")
for j in range(4):  # he breathes
    m["right_arm"].key(s + 2 + 11 * j, "easeinoutsine", rot_x=(-4, -10)[j % 2])

m, hands, x, s = shot("climb", 60, (-84, -30, 30), (0, 4, 30))
p.block("cobblestone", label="Wall", size=(1, 1, 5)).at(x, 16, 0)
p.block("ladder", label="Ladder", size=(1, 1, 5), facing="east").at(x, 0, 0)
hands.pose(s, "grip", over=0)
climb(m, s + 4, 40)

cam.key(f)
print(p.save(), f, "frames")
