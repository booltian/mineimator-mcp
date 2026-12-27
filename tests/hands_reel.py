"""Moving test of hands and jaws: poses, three kinds of hands, things to hold, a chin that moves. python tests/hands_reel.py [width height], then render "Hands reel" """
import math
import sys

from mineimator import B, Hands, PaintedFace, Project

w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
p = Project("Hands reel", w, h, 24, "balanced")
p.sky().key(0, bg_sky_time=-40, bg_sky_rotation=-25, bg_sunlight_strength=1.1, bg_ambient_color="#8090B0")
cam = p.camera()
f, i, marks = 0, 0, []


def shot(long, src, dst, fov=35, close=.93, sign=None):
    """Next place, next stretch of film. Returns its x and its first frame."""
    global f, i
    x, start = i * 100 * B, f
    at = lambda q: (x + q[0], q[1], q[2])
    near = tuple(d + (s - d) * close for s, d in zip(src, dst))
    cam.look(start, at(src), at(dst), "linear", cam_fov=fov).look(start + long - 1, at(near), at(dst), "instant")
    if sign:
        words, sx, sy, sz, turn, size = sign
        p.text(words).at(x + sx, sy, sz, rot_z=turn, sca_x=size, sca_y=size, sca_z=size)
    marks.extend((start + long // 3, start + 2 * long // 3))
    f, i = f + long, i + 1
    return x, start


# 1 waving, with a jaw
x, s = shot(60, (4, 62, 27), (-3, 0, 22))
steve = p.char("human", "Steve").at(x, 0, 0)
hands = Hands(steve)
hands["right"].key(s, rot_z=0).key(s + 10, rot_z=-90)  # the palm to the front
face = PaintedFace(steve, jaw=True).pose(s, "happy", over=0)
steve["right_arm"].key(s, rot_y=0)
hands.pose(s, "relaxed", over=0).pose(s + 4, "open", "right", over=8)
for j in range(6):
    steve["right_arm"].key(s + 12 + 8 * j, "easeinoutsine", rot_y=-150 - 24 * (j % 2))
steve["head"].key(s).key(s + 12, rot_y=-8)
face.say(s + 14, "hello there!")

# 2 three kinds of hands
for n, words in ((4, "4 FINGERS"), (3, "3 FINGERS"), (1, "MITTEN")):
    x, s = shot(74, (15, 38, 28), (-6, 11, 22), 27, .95, (words, -13, 8, 26, 38, .3))
    steve = p.char("human", words).at(x, 0, 0)
    steve["right_arm"].key(s, rot_x=-55, bend_angle_x=40)
    steve["left_arm"].key(s, rot_y=8)
    PaintedFace(steve).pose(s, over=0).pose(s + 56, "proud")
    hands = Hands(steve, n).pose(s, "relaxed", over=0)
    for j, pose in enumerate(("open", "fist", "point", "two", "thumbs_up")):
        hands.pose(s + 6 + 13 * j, pose, "right", over=5)
    steve["right_arm"].key(s + 30).key(s + 35, rot_x=-62).key(s + 40, rot_x=-55)

# 3 a sword swing
x, s = shot(48, (-46, 46, 32), (-2, 8, 20), 38)
steve = p.char("human", "Fighter").at(x, 0, 0)
hands = Hands(steve)
hands.hold("right", p.item("diamond_sword"), 15)
hands.hold("left", p.item("iron_axe"), 0)
PaintedFace(steve, jaw=True).pose(s, "angry", over=0).pose(s + 18, "furious").pose(s + 34, "angry")
steve["left_arm"].key(s, rot_x=-25, rot_y=12, bend_angle_x=50)
steve["body"].key(s).key(s + 14, "easeincubic", rot_z=-18).key(s + 20, "easeoutquad", rot_z=16, rot_x=8).key(s + 40, rot_z=0, rot_x=0)
steve["right_arm"].key(s, rot_x=-40, bend_angle_x=30).key(s + 14, "easeincubic", rot_x=-165, bend_angle_x=35).key(s + 20, "easeoutquad", rot_x=-45, bend_angle_x=5).key(s + 40, rot_x=-40, bend_angle_x=30)
p.sound("minecraft:entity/player/attack/sweep1", s + 16, .6)

# 4 other bodies
x, s = shot(56, (12, 46, 30), (0, 6, 23), 38)
zombie = p.char("zombie").at(x, 0, 0)
hands = Hands(zombie).pose(s, "claw", over=0)
face = PaintedFace(zombie, jaw=True).pose(s, over=0)
end = face.voice(s + 6, "minecraft:mob/zombie/say1", .8)
for side, m in (("right", 1), ("left", -1)):
    zombie[f"{side}_arm"].key(s, rot_x=-80, rot_z=6 * m).key(s + 16, rot_x=-98).key(s + 32, rot_x=-82).key(s + 48, rot_x=-96)
for j, pose in enumerate(("fist", "claw", "fist", "claw")):
    hands.pose(s + 10 + 10 * j, pose, over=6)
zombie["head"].key(s).key(s + 10, rot_y=10).key(s + 36, rot_y=-6)

x, s = shot(44, (20, 38, 28), (-3, 7, 23), 30)
bones = p.char("skeleton").at(x, 0, 0)
hands = Hands(bones).pose(s, "relaxed", over=0).pose(s + 8, "point", "right", over=5)
bones["right_arm"].key(s, rot_x=-10).key(s + 6).key(s + 13, "easeoutback", rot_x=-80, rot_z=10).key(s + 40)
face = PaintedFace(bones, jaw=True).pose(s, over=0).pose(s + 8, "surprised")
face.voice(s + 16, "minecraft:mob/skeleton/say1", .8)

x, s = shot(56, (-20, 38, 28), (0, 8, 22), 36)
piglin = p.char("piglin").at(x, 0, 0)
hands = Hands(piglin).pose(s, "fist", over=0).pose(s + 8, "thumbs_up", "right", over=4)
hands.hold("left", p.item("golden_sword"))
piglin["left_arm"].key(s, rot_x=-35, bend_angle_x=45).key(s + 24).key(s + 32, "easeoutback", rot_x=-60).key(s + 50)
piglin["right_arm"].key(s, rot_x=-20, bend_angle_x=20).key(s + 8, "easeoutback", rot_x=-55, bend_angle_x=45).key(s + 30)
PaintedFace(piglin).pose(s, over=0).pose(s + 8, "smug")
p.sound("minecraft:mob/piglin/idle1", s + 8, .7)

# 5 how a hand holds: from the open hand to the closed one, then with a handle in it
x, s = shot(60, (10, 32, 27), (-6, 11, 20), 27)
steve = p.char("human", "Holder").at(x, 0, 0)
steve["right_arm"].key(s, rot_x=-50, bend_angle_x=40)
PaintedFace(steve).pose(s, over=0)
Hands(steve).pose(s, "open", over=0).pose(s + 8, "grip", "right", over=10).pose(s + 34, "open", "right", over=8)
x, s = shot(60, (14, 44, 29), (-5, 10, 23), 34)
steve = p.char("human", "Holder 2").at(x, 0, 0)
steve["right_arm"].key(s, rot_x=-50, bend_angle_x=40).key(s + 20, rot_x=-65).key(s + 40, rot_x=-50)
PaintedFace(steve).pose(s, "proud", over=0)
Hands(steve).hold("right", p.item("iron_pickaxe"))

# 6 the same words with and without a chin that goes down
for jaw, words in ((False, "CHIN STAYS"), (True, "CHIN MOVES")):
    x, s = shot(66, (-16, 34, 29), (0, 0, 27), 36, .92, (words, 0, 0, 34.5, -25, .4))
    steve = p.char("human", words).at(x, 0, 0)
    face = PaintedFace(steve, jaw=jaw).pose(s, over=0)
    end = face.say(s + 5, "who ate all my cookies?")
    face.pose(max(end, s + 46), "laugh", over=4)
    steve["head"].key(s).key(s + 14, rot_z=-10).key(s + 30, rot_z=8, rot_x=4).key(s + 46, rot_z=0, rot_x=0).key(s + 52, rot_x=-10)
x, s = shot(44, (14, 36, 29), (0, 0, 27.5), 36)
villager = p.char("villager").at(x, 0, 0)
face = PaintedFace(villager, jaw=True).pose(s, over=0)
face.pose(face.voice(s + 6, "minecraft:mob/villager/haggle1", .8), "smug")
cam.key(f)
print(p.save(), f, "frames;", *marks)
