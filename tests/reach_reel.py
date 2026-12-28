"""Moving test of arms that reach: where the elbow points, a move in two layers, both hands on one sword. python tests/reach_reel.py [width height], then render "Reach reel" """
import math
import sys

from mineimator import B, Hands, PaintedFace, Project, act

w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
p = Project("Reach reel", w, h, 24, "balanced")
p.sky().key(0, bg_sky_time=-40, bg_sky_rotation=-25, bg_sunlight_strength=1.1, bg_ambient_color="#8090B0")
cam = p.camera()
f = i = 0


def shot(long, src, dst, near=.95, fov=34):
    """Next place, next stretch of film. Returns its x and its first frame."""
    global f, i
    x, start = (0, 2, 1)[i] * 100 * B, f  # the second one looks along the row, past nobody
    close = tuple(d + (s - d) * near for s, d in zip(src, dst))
    cam.look(start, (x + src[0], *src[1:]), (x + dst[0], *dst[1:]), "linear", cam_fov=fov).look(start + long - 1, (x + close[0], *close[1:]), (x + dst[0], *dst[1:]), "instant")
    f, i = f + long, i + 1
    return x, start


def words(text, x, y, z, turn=0):
    p.text(text).at(x, y, z, rot_z=turn, sca_x=.5, sca_y=.5, sca_z=.5, rgb_mul="#202838")


def dot(name, parent, color):
    return p.shape("cube", name, parent).set(shadows=False).at(0, 0, 0, sca_x=.09, sca_y=.09, sca_z=.09, mix_color=color, mix_percent=1, emissive=.6)


# 1. Both hands go the same way twice, on the right with a point for each elbow: hands on the hips, behind the head, down again
x, s = shot(104, (0, 90, 26), (0, 0, 20.5))
for far, title in ((-20, "hands only"), (20, "hands and elbows")):
    m = p.char("human", title).at(x + far, 0, 0)
    words(title, x + far, -14, 38)
    PaintedFace(m).pose(s, "happy", over=0)
    Hands(m).pose(s, "relaxed", over=0)
    for side, d in (("right", -1), ("left", 1)):
        hand = p.folder(f"{side} hand", m).at(6 * d, 1, 11, frame=s)
        dot("dot", hand, "#FF2020")
        for start, end, ease, way in ((6, 18, "easeinoutsine", (6.5 * d, .5, 14.5)), (40, 47, "easeinsine", (12 * d, 1, 24)), (47, 54, "easeoutsine", (4.5 * d, -5.5, 28)),
                                      (78, 86, "easeinsine", (12 * d, 2, 22)), (86, 96, "easeoutsine", (6 * d, 1, 11))):  # out to the side on the way, or the hand goes through the head
            hand.key(s + start, ease).key(s + end, **dict(zip(("pos_x", "pos_y", "pos_z"), way)))
        m[f"{side}_arm"].key(0, ik_target=hand)
        if far > 0:
            elbow = p.folder(f"{side} elbow", m).at(30 * d, -6, 18, frame=s).key(s + 40, "easeinoutsine").key(s + 54, pos_y=0, pos_z=26).key(s + 78, "easeinoutsine").key(s + 96, pos_y=-6, pos_z=18)
            dot("dot", elbow, "#2050FF")
            m[f"{side}_arm"].key(0, ik_target_angle=elbow)

# 2. The same three keys twice; on the right a second folder inside the first adds the wind-up, the arc and the overshoot
x, s = shot(120, (-90, 0, 26), (0, 2, 20.5))
for far, title in ((-22, "one layer"), (22, "two layers")):
    m = p.char("human", title).at(x, far, 0)
    words(title, x + 14, far, 38, -90)
    Hands(m).pose(s, "relaxed", over=0)
    hand = p.folder("hand", m).at(-6, 3, 13, frame=s)
    life = p.folder("life", hand).at(0, 0, 0, frame=s)
    dot("dot", life, "#FF2020")
    elbow = p.folder("elbow", m).at(-14, -10, 8, frame=s)
    m["right_arm"].key(0, ik_target=life, ik_target_angle=elbow)
    for go in (s + 16, s + 70):
        hand.key(go, "easeinoutquad").key(go + 9, pos_y=12, pos_z=25).key(go + 30, pos_y=12, pos_z=25).key(go + 42, pos_y=3, pos_z=13)
        if far > 0:
            life.key(go - 7, "easeinoutsine", pos_y=0, pos_z=0).key(go, "easeinquad", pos_y=-5, pos_z=-1).key(go + 5, "easeoutquad", pos_y=-1, pos_z=4).key(go + 9, "easeoutsine", pos_y=1.5, pos_z=2)
            life.key(go + 15, "easeinoutsine", pos_y=0, pos_z=-.8).key(go + 20, pos_y=0, pos_z=0).key(go + 36, pos_y=2, pos_z=-3).key(go + 44, pos_y=0, pos_z=0)

# 3. Both hands on one sword: only the sword is keyed, both arms follow points on its handle. The body does a "slam"
x, s = shot(98, (-60, 62, 24), (0, 6, 19))
m = p.char("human", "both hands").at(x, 0, 0)
words("one sword, both hands", x + 14, -16, 42, -44)
PaintedFace(m).pose(s, "angry", over=0)
Hands(m).pose(s, "grip", over=0)
sword = p.folder("sword", m["body"]).at(0, 9, -1, frame=s, rot_x=-70)  # counted from the bend in the middle of the body, 18 above the ground; 0 points the blade forward, -90 up
p.item("diamond_sword", parent=p.folder("turned", sword).at(0, 0, 0, rot_z=-90)).at(1.3, 0, -5.65, rot_y=-45)
for side, d in (("right", -1), ("left", 1)):
    grip = p.folder(f"{side} grip", sword).at(0, -2 * d, 0)
    elbow = p.folder(f"{side} elbow", m["body"]).at(20 * d, -2, -10)
    m[f"{side}_arm"].key(0, ik_target=grip, ik_target_angle=elbow)
act(m, s + 1, "guard")
for blow in (s + 30, s + 72):
    act(m, blow, "slam")
    sword.key(blow - 20, "easeinoutsine").key(blow - 9, "easeinoutsine", pos_y=6.5, pos_z=12, rot_x=-130).key(blow - 3, "easeinquad", rot_x=-142)
    sword.key(blow, "easeoutsine", pos_y=9.5, pos_z=-2, rot_x=-42).key(blow + 3, rot_x=-48).key(blow + 9, "easeinoutsine").key(blow + 20, pos_y=9, pos_z=-1, rot_x=-70)

cam.key(f, "instant")
p.save()
