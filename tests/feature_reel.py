"""One short shot per feature, to see what each setting really does. Export "Claude feature reel" and compare with docs/.

usage: python tests/feature_reel.py <a .ogg sound>
"""
import sys

from mineimator import B, Project, look

LEN = 12
p = Project("Claude feature reel", 854, 480, 30)
cam = p.camera()
n = 0


def shot(title, src=(0, 110, 40), dst=(0, 0, 14), **extra):
    """New station 2000 units along X; returns (parent folder, first frame)."""
    global n
    f0, x = n * LEN, n * 2000
    n += 1
    s, d = ([q[0] + x, *q[1:]] for q in (src, dst))
    cam.key(f0, "linear", **look(s, d), **extra)
    cam.key(f0 + LEN - 1, "instant")
    for k in extra:
        cam.last.pop(k.upper())
    print(f"{n:2} f{f0:3} {title}")
    st = p.folder(title).at(x)
    p.text(str(n), parent=st, face_camera=True).at(-60, 0, 50, sca_x=2, sca_y=2, sca_z=2)
    return st, f0


def steve(st, x, **state):
    return p.char("human", parent=st, **state).at(x)


st, f = shot("Blocks: red at origin, blue +2 X, green +2 Y, yellow box 3x2x1 at x -5, slab, Steve at 0,0,2", (90, 190, 110), (0, 0, 0))
for c, at, size in (("red", (0, 0, 0), (1, 1, 1)), ("blue", (2, 0, 0), (1, 1, 1)), ("green", (0, 2, 0), (1, 1, 1)), ("yellow", (-5, 0, 0), (3, 2, 1))):
    p.block("wool", at, size, parent=st, color=c)
p.block("slab", (2, 2, 0), parent=st)
steve(st, 8).at(8, 8, 16)

st, f = shot("Fences: left east/west, right north/south; stairs facing each way behind", (0, 150, 90))
p.block("fence", (-4, 0, 0), (3, 1, 1), parent=st, east=True, west=True)
p.block("fence", (1, -1, 0), (1, 3, 1), parent=st, north=True, south=True)
for i, d in enumerate(("north", "south", "east", "west")):
    p.block("stairs", (-3 + 2 * i, -4, 0), parent=st, facing=d)

st, f = shot("Mobs 1", (0, 190, 50), (0, 0, 20))
for i, m in enumerate(("zombie", "skeleton", "creeper", "enderman", "witch", "villager", "piglin")):
    p.char(m, parent=st).at(-90 + 30 * i)
st, f = shot("Mobs 2: spider, slime, chicken, wolf, iron golem, ghast scaled 0.2", (0, 190, 50), (0, 0, 20))
p.char("spider", parent=st).at(-80)
p.char("slime", parent=st).at(-40)
p.char("chicken", parent=st).at(-15)
p.char("wolf", parent=st).at(15)
p.char("iron_golem", parent=st).at(50)
p.char("ghast", parent=st).at(95, 0, 10, sca_x=.2, sca_y=.2, sca_z=.2)

st, f = shot("Right arm: ROT_X -90 | ROT_X 90 | ROT_Y -90 | ROT_Z 90 with ROT_X -90", (30, 140, 40), (0, 0, 18))
for i, v in enumerate(({"rot_x": -90}, {"rot_x": 90}, {"rot_y": -90}, {"rot_x": -90, "rot_z": 90})):
    steve(st, 60 - 40 * i)["right_arm"].key(0, **v)
st, f = shot("Bends: arm +90 | arm -90 | right leg ROT_X -60 bend 90 | body bend 40 | body ROT_X 30", (120, 100, 40), (0, 0, 16))
for i, (part, v) in enumerate((("right_arm", {"bend_angle_x": 90}), ("right_arm", {"bend_angle_x": -90}),
                               ("right_leg", {"rot_x": -60, "bend_angle_x": 90}), ("body", {"bend_angle_x": 40}), ("body", {"rot_x": 30}))):
    steve(st, 70 - 35 * i)[part].key(0, **v)
st, f = shot("Head: ROT_X 30 | ROT_X -30 | ROT_Z 45 | ROT_Y 25 | whole body ROT_Z 45", (0, 150, 40), (0, 0, 20))
for i, v in enumerate(({"rot_x": 30}, {"rot_x": -30}, {"rot_z": 45}, {"rot_y": 25})):
    steve(st, 70 - 35 * i)["head"].key(0, **v)
steve(st, -70).at(-70, rot_z=45)

st, f = shot("Held: sword on arm, moved to the hand | loose items | chest, bell, sign", (0, 130, 45), (0, 0, 16))
s = steve(st, 50)
s["right_arm"].key(0, rot_x=-60)
p.item("diamond_sword", parent=s["right_arm"]).at(0, 0, -10)
p.item("cake", parent=st).at(20, 0, 8)
p.item("written_book", parent=st, face_camera=True).at(0, 0, 8)
p.special("chest", parent=st).at(-25)
p.special("bell", parent=st).at(-50)
p.block("cake", (-5, 0, 0), parent=st)

st, f = shot("Colour: MIX white 0.8 | ALPHA 0.4 | RGB_ADD red | squash | glow", (0, 140, 40), (0, 0, 16))
for i, v in enumerate(({"mix_color": "#FFFFFF", "mix_percent": .8}, {"alpha": .4}, {"rgb_add": "#800000"},
                       {"sca_x": 1.4, "sca_y": 1.4, "sca_z": .5})):
    p.char("creeper", parent=st).at(60 - 30 * i, **v)
p.char("creeper", parent=st).at(-60).set(glow=True)

st, f = shot("Shapes: cube, cone, cylinder, sphere, surface; text flat and 3D", (0, 140, 40), (0, 0, 16))
for i, k in enumerate(("cube", "cone", "cylinder", "sphere", "surface")):
    p.shape(k, parent=st).at(60 - 30 * i, 0, 8, mix_color="#3060FF", mix_percent=1)
p.text("Flat A+", parent=st).at(30, 0, 40)
p.text("Turned 180", parent=st).at(-30, 0, 40, rot_z=180)

st, f = shot("Easing, same start and end: linear, inoutquad, outback, outbounce, outelastic, instant", (0, 150, 40), (0, 0, 20))
for i, e in enumerate(("linear", "easeinoutquad", "easeoutback", "easeoutbounce", "easeoutelastic", "instant")):
    p.shape("cube", parent=st).at(60 - 24 * i, 0, 40, frame=f, ease=e).key(f + LEN - 4, pos_z=8)

st, f = shot("Explosion on frame 4", (0, 200, 60), (0, 0, 16))
p.char("creeper", parent=st).at(-60)
p.particles("Explosion", parent=st).at(0, 0, 16, spawn=False, ease="instant").key(f + 4, "instant", spawn=True)
if len(sys.argv) > 1:
    p.sound(sys.argv[1], f + 4)
st, f = shot("Smoke spawner on, then off at frame 6", (0, 200, 60), (0, 0, 16))
p.particles("Smoke", parent=st).at(0, 0, 0, spawn=False, ease="instant").key(f, "instant", spawn=True).key(f + 6, "instant", spawn=False)

st, f = shot("Camera: FOV 20", (0, 140, 40), (0, 0, 16), cam_fov=20)
steve(st, 0)
st, f = shot("Camera: FOV 90", (0, 140, 40), (0, 0, 16), cam_fov=90)
steve(st, 0)
st, f = shot("Camera: DOF depth 60, blur", (0, 60, 25), (0, 0, 20), cam_dof=True, cam_dof_depth=60, cam_dof_range=20, cam_dof_fade_size=60, cam_dof_blur_size=.02)
steve(st, 0)
steve(st, 40).at(40, -200)
st, f = shot("Camera: shake", (0, 140, 40), (0, 0, 16), cam_shake=True, cam_shake_strength_x=2, cam_shake_strength_y=2, cam_shake_strength_z=2)
steve(st, 0)
st, f = shot("Night + point light + spot light", (0, 140, 50), (0, 0, 16))
sky = p.sky().key(0, "instant", bg_sky_time=-45).key(f, "instant", bg_sky_time=180).key(f + LEN, "instant", bg_sky_time=60)
steve(st, 30)
steve(st, -40)
p.light(parent=st).at(30, 30, 40, light_color="#FFB060", light_range=120, light_strength=2)
p.light(spot=True, parent=st).at(-40, 40, 60, rot_x=45, rot_z=180, light_range=200, light_strength=3)
st, f = shot("Sky time 60")
steve(st, 0)
print(p.save(), n * LEN, "frames")
