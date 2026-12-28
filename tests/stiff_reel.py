"""Arms that reach and stay straight. python tests/stiff_reel.py [width height], then render "Stiff reel" """
import math
import sys

from mineimator import B, Hands, PaintedFace, Project, Stiff, act, walk
from mineimator.check import _turn
from mineimator.limbs import _angles
from own_cast import fenn, grubb

w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (960, 540)
p = Project("Stiff reel", w, h, 24, "balanced")
p.sky().key(0, bg_sky_time=-40, bg_sky_rotation=-25, bg_sunlight_strength=1.1, bg_ambient_color="#8090B0")
cam = p.camera()


def words(text, x, z):
    p.text(text).at(x, -14, z, sca_x=.5, sca_y=.5, sca_z=.5, rgb_mul="#202838")


def block(name, parent, x, y, z, wide, deep, high, color):
    return p.shape("cube", name, parent).at(x, y, z, sca_x=wide / 16, sca_y=deep / 16, sca_z=high / 16, mix_color=color, mix_percent=1)


# 1. A glowing ball goes the same way for both, nearer to the one who can bend
S1, S2, S3, END = 0, 96, 216, 312
for x, make, title, far in ((24, fenn, "bends", 7), (-16, grubb, "stays straight", 12)):
    m = make(p, title).at(x, 0, 0)
    words(title, x, 40)
    PaintedFace(m, depth=True).pose(0, "happy", over=0)
    Hands(m).pose(0, "relaxed", over=0)
    ball = p.shape("sphere", "ball").set(shadows=False).key(0, sca_x=.2, sca_y=.2, sca_z=.2, mix_color="#40E0C0", mix_percent=1, emissive=1)
    turn = lambda t: -.35 + 1.15 * math.sin(4 * math.pi * t)  # up and down beside the shoulder, and a little to the front
    ball.curve(0, S2 - 1, lambda t, x=x, far=far: dict(pos_x=x - 6 - far * .92 * math.cos(turn(t)), pos_y=far * .39, pos_z=22 + far * .92 * math.sin(turn(t))), 2)
    if make is fenn:
        m["right_arm"].key(0, ik_target=ball)
    else:
        Stiff(m, "right_arm", ball, 6, S2 - 1)
cam.look(S1, (0, 100, 26), (0, 0, 22), "linear", cam_fov=38).look(S2 - 1, (0, 94, 26), (0, 0, 22), "instant")

# 2. Grubb wants to get at Fenn, who keeps him off with one stiff arm on his forehead; then Fenn lets go
X = 60 * B
a, b = fenn(p).at(X - 10, 0, 0, rot_z=90), grubb(p).at(X + 14.1, 7.3, 0, rot_z=-90)
af, bf = PaintedFace(a, depth=True).pose(S2, "bored", over=0), PaintedFace(b, depth=True).pose(S2, "furious", over=0)
ah = Hands(a).press("right", S2 - 6, S2 + 86)  # an end that lies flat; the fingers of an open hand went into the forehead
Hands(b).pose(S2, "fist", over=0)
LET = S2 + 78
brow = p.folder("brow", b["head"]).at(-1.3, 4, 4.6)  # on the half away from the camera, or the hand covers the face
level = lambda x, z: dict(zip(("rot_x", "rot_y", "rot_z"), map(float, _angles(_turn(x, 0, z).T))))  # the head stays where it is held, the body works behind it
hold = Stiff(a, "right_arm", brow, S2 - 6, LET, over=5)  # already there at the cut
for f in range(S2, LET, 12):  # running on the spot, bent over like a bull, arms like a mill
    for side, d in (("right", 1), ("left", -1)):
        b[f"{side}_leg"].key(f, "easeinoutsine", rot_x=35 * d).key(f + 6, "easeinoutsine", rot_x=-35 * d)
    b["body"].key(f, "easeinoutsine", rot_x=53, rot_z=-1).key(f + 6, "easeinoutsine", rot_x=55, rot_z=1)
    b["head"].key(f, "easeinoutsine", **level(53, -1)).key(f + 6, "easeinoutsine", **level(55, 1))
b["right_arm"].curve(S2, LET, lambda t: dict(rot_x=-360 * 6.5 * t), 1)
b["left_arm"].curve(S2, LET, lambda t: dict(rot_x=-45 - 45 * math.sin(2 * math.pi * 6.5 * t)), 1)  # the near one stays low, or it covers the arm this is about
a["head"].key(S2, "easeinoutsine", rot_z=-15).key(S2 + 22, "easeinoutsine").key(S2 + 32, rot_z=-62, rot_y=5).key(LET - 16, "easeinoutsine").key(LET - 8, rot_z=-20).key(LET + 12, "easeinoutsine").key(LET + 22, rot_z=-70, rot_x=10)
af.pose(LET - 6, "smug")
a.key(LET - 2, "easeoutquad").key(LET + 4, pos_y=-16)  # a step aside, and Grubb falls through the empty place
b["body"].key(LET, "easeoutquad").key(LET + 9, rot_x=0, rot_z=0)
b["head"].key(LET, "easeoutquad").key(LET + 9, rot_x=-10, rot_z=0)
b.key(LET, "easeinquad").key(LET + 9, "easeoutquad", pos_x=X - 14, rot_x=50, pos_z=2).key(LET + 15, pos_x=X - 20, rot_x=90, pos_z=2)
for side in ("right", "left"):
    b[f"{side}_arm"].key(LET + 10, rot_x=-150 - 360 * 6 * (side == "right")), b[f"{side}_leg"].key(LET, "easeoutquad").key(LET + 8, rot_x=0)
bf.pose(LET + 3, "shocked")
cam.look(S2, (X, 84, 24), (X, 0, 19), "linear", cam_fov=36).look(LET, (X - 3, 78, 24), (X - 1, 0, 18), "easeinoutsine").look(LET + 14, (X - 12, 84, 26), (X - 12, 0, 14), "linear").look(S3 - 1, (X - 12, 80, 25), (X - 12, 0, 14), "instant")

# 3. Both push a crate that does not want to: stiff arms, only the bodies work
Y = 120 * B
crate = p.folder("crate").at(Y - 16, 0, 0)
block("box", crate, 0, 0, 0, 22, 26, 22, "#8C5A32")
for z in (0, 19.5):
    block("trim", crate, 0, 0, z, 23, 27, 2.6, "#4B5D73")
for i, (make, y) in enumerate(((fenn, 7), (grubb, -7))):
    m = make(p, parent=None).at(Y + 8.6, y, 0, rot_z=-90)
    PaintedFace(m, depth=True).pose(S3, "disgusted" if i else "angry", over=0)
    Hands(m).pose(S3, "fist", over=0)
    for side, d in (("right", 1), ("left", -1)):
        Stiff(m, f"{side}_arm", p.folder("grip", crate).at(11, y - 5 * d, 17), S3 - 6)
        m[f"{side}_leg"].key(S3, "easeinoutsine", rot_x=30 * d)
    for n, f in enumerate(range(S3, END - 12, 16)):
        x = Y + 8.6 - 6 * n
        m.key(f, "easeinoutsine", pos_x=x).key(f + 16, pos_x=x - 6)
        m["body"].key(f, "easeinoutsine", rot_x=16).key(f + 8, "easeinoutsine", rot_x=27)
        m["head"].key(f, "easeinoutsine", rot_x=-6).key(f + 8, "easeinoutsine", rot_x=-14)
        for side, d in (("right", 1), ("left", -1)):
            m[f"{side}_leg"].key(f + 16, "easeinoutsine", rot_x=30 * d * (-1) ** (n + 1))
for n, f in enumerate(range(S3, END - 12, 16)):
    crate.key(f + 4, "easeoutquad", pos_x=Y - 16 - 6 * n).key(f + 15, "linear", pos_x=Y - 22 - 6 * n)
cam.look(S3, (Y - 6, 92, 42), (Y - 4, 0, 13), "linear", cam_fov=36).look(END, (Y - 34, 88, 40), (Y - 28, 0, 13), "instant")
print(p.save(), END, "frames")
for s in p.worn:
    if isinstance(s, Stiff):
        f = range(s.first + s.over, (s.last or END) + 1)
        print(s.name, f"from {s.first}: the hand misses by {min(s.miss[g] for g in f):.1f} to {max(s.miss[g] for g in f):.1f}")
print("the hand in the face:", ah.into("right", b, "head", range(S2, LET)))
