"""Second reel: what the YouTube tutorials use. Export "Claude feature reel 2" and compare with the guide.

usage: python tests/feature_reel_2.py [balanced|performance|extreme]
"""
import sys

from mineimator import B, Project, hop, look
from mineimator.config import assets_dir

p = Project("Claude feature reel 2", 854, 480, 30, sys.argv[1] if len(sys.argv) > 1 else "balanced")
p.data["background"]["sky_clouds_mode"] = "flat"
SKINS = assets_dir() / "textures/entity/player/wide"
DAY = dict(bg_sky_time=-45, bg_sky_rotation=0, bg_sunlight_strength=1, bg_sunlight_angle=.526, bg_sky_color="#78A7FF",
           bg_sunlight_color="#FFF4DB", bg_ambient_color="#666F8F", bg_fog_custom_color=False, bg_fog_custom_object_color=False,
           bg_fog_distance=10000, bg_fog_size=2000, bg_fog_height=1250, bg_ground_show=True, bg_biome="plains")
# The look of the "whole workflow" video, read off its panels: 9:24 on the clock is -39
SHORTS = dict(bg_sky_time=-39, bg_sky_rotation=-32, bg_sunlight_strength=1.25, bg_sky_color="#2A84FF", bg_ambient_color="#4A62A8",
              bg_fog_custom_color=True, bg_fog_color="#86E6FF", bg_fog_custom_object_color=True, bg_fog_object_color="#38ACF5",
              bg_fog_distance=1380, bg_fog_size=840, bg_fog_height=1060)
SHORTS_CAM = dict(cam_bloom=True, cam_bloom_threshold=.99, cam_bloom_radius=9.35, cam_bloom_intensity=.14,
                  cam_color_correction=True, cam_vibrance=.5)
NIGHT = dict(bg_sky_time=180)
ACES = dict(cam_light_management=True, cam_tonemapper=2, cam_exposure=2, cam_gamma=2.2)
cam, sky = p.camera(), p.sky()
n = end = 0


def shot(title, src=(0, 130, 40), dst=(0, 0, 14), length=3, sky_=None, **lens):
    """A new station 8000 units along; returns (its folder, first frame)."""
    global n, end
    f0, x = end, n * 8000
    n, end = n + 1, end + length
    cam.key(f0, "linear", **look((src[0] + x, *src[1:]), (dst[0] + x, *dst[1:])), **lens)
    cam.key(end - 1, "instant")
    for k in lens:
        cam.last.pop(k.upper())
    sky.key(f0, "instant", **{**DAY, **(sky_ or {})})
    print(f"{n:2} f{f0:3} {title}")
    return p.folder(title).at(x), f0


def mob(st, x, name="human", y=0, **kw):
    return p.char(name, parent=st, **kw).at(x, y)


def light(st, x, y, z, target, color, strength, range_=250):
    v = look((x, y, z), target)
    return p.light("spot", spot=True, parent=st).key(0, **v, light_color=color, light_strength=strength, light_range=range_)


village = ((0, 700, 330), (0, 0, 40))
st, f = shot("Hamlet, default look", *village)
p.scenery("Hamlet", parent=st).at(0, 0, 0)
st, f = shot("Hamlet, blue Shorts look", *village, sky_=SHORTS, **SHORTS_CAM)
p.scenery("Hamlet", parent=st).at(0, 0, 0)
st, f = shot("Hamlet, low sun and thick fog", *village, sky_=dict(bg_sky_time=70, bg_fog_distance=1100, bg_fog_size=700, bg_fog_height=600))
p.scenery("Hamlet", parent=st).at(0, 0, 0)
st, f = shot("Forest and Graveyard, day", (0, 800, 300), (0, 0, 60))
p.scenery("Forest", parent=st).at(-450, 0, 0)
p.scenery("Graveyard", parent=st).at(400, 0, 0)

pair = lambda st: (mob(st, 25), mob(st, -25, "zombie"), p.block("grass_block", (-6, -8, 0), (12, 1, 4), parent=st))
for title, lens in (("Plain", {}), ("ACES, exposure 2", ACES), ("ACES + contrast .1, saturation 1.3, vibrance .3", {**ACES, "cam_color_correction": True, "cam_contrast": .1, "cam_saturation": 1.3, "cam_vibrance": .3}),
                    ("Colour burn light blue", dict(cam_color_correction=True, cam_color_burn="#A8C8FF")),
                    ("Vignette + grain", dict(cam_vignette=True, cam_vignette_softness=.8, cam_vignette_strength=.8, cam_grain=True, cam_grain_strength=.3)),
                    ("Chromatic aberration + distort", dict(cam_ca=True, cam_distort=True, cam_distort_amount=.15))):
    st, f = shot(title, **lens)
    pair(st)

st, f = shot("Subsurface 0 | .2 | 2, sun behind", (0, 100, 35), (0, 0, 18), sky_=dict(bg_sky_time=55, bg_sky_rotation=0))
for x, v in ((30, 0), (0, .2), (-30, 2)):
    mob(st, x).key(1, subsurface=v)
st, f = shot("Night: key warm, fill dim, back blue", (0, 100, 35), (0, 0, 18), sky_=NIGHT)
mob(st, 0).key(1, subsurface=.2)
light(st, 70, 80, 70, (0, 0, 20), "#FFD9A8", 2)
light(st, -80, 60, 40, (0, 0, 20), "#A8C0FF", .4)
light(st, -20, -80, 80, (0, 0, 24), "#5AA0FF", 4)
st, f = shot("Night: plain | emissive 1 | glow | glow + bloom blocks", (0, 130, 45), (0, 0, 14), sky_=NIGHT, cam_bloom=True, cam_bloom_threshold=.6, cam_bloom_intensity=.6)
mob(st, 60, "creeper")
mob(st, 25, "creeper").key(1, emissive=1)
mob(st, -10, "creeper").key(1, emissive=1, glow_color="#40FF40")["head"].set(glow=True)
p.block("sea_lantern", (-4, 0, 0), parent=st)
p.block("glowstone", (-6, 0, 0), parent=st).key(1, emissive=1, glow_color="#FFB040").set(glow=True)
st, f = shot("Mirror floor: roughness 0, metallic 1", (0, 130, 30), (0, 0, 10))
p.block("iron_block", (-6, -6, 0), (12, 10, 1), parent=st).key(1, roughness=0, metallic=1)
mob(st, 20).at(20, 0, 16)
p.block("gold_block", (-2, -1, 1), parent=st)

st, f = shot("Reaching arm and leg follow the red cubes", (60, 120, 40), (0, 0, 18), 36)
s = mob(st, 0)
ball = p.shape("cube", parent=st).at(-5, 14, 12, frame=f, sca_x=.15, sca_y=.15, sca_z=.15, mix_color="#FF2020", mix_percent=1)
ball.key(f + 18, pos_x=-12, pos_y=8, pos_z=34).key(f + 35, pos_x=4, pos_y=12, pos_z=24)
foot = p.shape("cube", parent=st).at(2, 0, 0, frame=f, sca_x=.15, sca_y=.15, sca_z=.15, mix_color="#FF2020", mix_percent=1).key(f + 18, pos_y=8, pos_z=8).key(f + 35, pos_y=0, pos_z=0)
s["right_arm"].key(0, ik_target=ball)
s["left_leg"].key(0, ik_target=foot)
st, f = shot("Pig on a path", (0, 260, 200), (0, 0, 0), 36)
route = p.path([(-120, 60, 0), (-40, -60, 0), (40, 60, 0), (120, -60, 0)], parent=st)
for xyz in ((-120, 60, 0), (-40, -60, 0), (40, 60, 0), (120, -60, 0)):
    p.shape("cube", parent=st).at(*xyz, sca_x=.3, sca_y=.3, sca_z=.3, mix_color="#FFFF00", mix_percent=1)
p.char("pig").key(f, "linear", path_obj=route, path_offset=0).key(f + 35, path_offset=420)
st, f = shot("Camera circling a point", length=24)
mob(st, 0)
cam.d["keyframes"].pop(str(f)), cam.d["keyframes"].pop(str(end - 1))
point = ((n - 1) * 8000, 0, 16)
cam.orbit(f, point, 90, 180).orbit(end - 1, point, 90, 450, ease="instant")
for k in [k for k in cam.last if k.startswith("CAM_ROTATE")]:
    cam.last.pop(k)

st, f = shot("Other skins: Alex, Zuri, Makena")
for x, name in ((35, "alex"), (0, "zuri"), (-35, "makena")):
    mob(st, x, skin=SKINS / f"{name}.png")
st, f = shot("Glint sword | plain sword | spinning, bouncing apple", (0, 60, 25), (0, 0, 12))
p.item("diamond_sword", parent=st).at(20, 0, 12).set(glint_mode=1)
p.item("diamond_sword", parent=st).at(0, 0, 12)
p.item("apple", parent=st, spin=True, bounce=True).at(-20, 0, 12)
st, f = shot("Special blocks: boat, minecart, sign, lever, bell, banner, armor stand, piston", (0, 170, 60), (0, 0, 12))
for i, b in enumerate(("boat", "minecart", "sign", "lever", "bell", "banner", "armor_stand", "piston")):
    p.special(b, parent=st).at(105 - 30 * i)

for title, v in (("Rain", dict(z=200)), ("Snow", dict(z=120)), ("high_fire", {}), ("grass_explosion", {}), ("firework_blast", dict(z=40)), ("electric_spark", dict(z=16))):
    st, f = shot("Particles: " + title, (0, 200, 60), (0, 0, 25), 20)
    mob(st, 50)
    start = f - 90 if title in ("Rain", "Snow") else f  # weather needs time to fall before the shot starts
    p.particles(title, parent=st).at(0, 0, v.get("z", 0), spawn=False, ease="instant").key(start, "instant", spawn=True).key(end, "instant", spawn=False)

st, f = shot("Run cycle from the tutorial, 10 frames a step", (150, 60, 30), (0, 60, 18), 41)
s = mob(st, 0)
s["body"].key(f, rot_x=10)
for i in range(5):
    a, t = (1, f + 10 * i) if i % 2 == 0 else (-1, f + 10 * i)
    for part, side in (("right_leg", 1), ("left_leg", -1)):
        s[part].key(t, "linear", rot_x=-20 * a * side, pos_z=0)
        if i < 4:
            lifted = a * side < 0  # the leg coming forward passes bent
            s[part].key(t + 5, "linear", rot_x=-25 if lifted else 0, bend_angle_x=50 if lifted else 0, pos_z=3 if lifted else 0)
            s[part].last["BEND_ANGLE_X"] = 0
    for part, side in (("right_arm", -1), ("left_arm", 1)):
        s[part].key(t, "easeinoutsine", rot_x=-40 * a * side, bend_angle_x=25)
s.key(f, "linear", pos_y=0).key(end - 1, pos_y=110)

st, f = shot("Punch: wind up, hit, recoil, shake", (110, 120, 40), (0, 0, 18), 40)
a, b = mob(st, 14).at(14, rot_z=-90), mob(st, -14).at(-14, rot_z=90)
cam.d["keyframes"].pop(str(end - 1))
cam.key(f + 14, "instant").key(f + 15, "instant", cam_shake=True, cam_shake_strength_x=4, cam_shake_strength_y=0, cam_shake_strength_z=4,
                               cam_shake_speed_x=6, cam_shake_speed_y=6, cam_shake_speed_z=6).key(f + 21, "instant", cam_shake=False).key(end - 1, "instant")
for k in [k for k in cam.last if k.startswith("CAM_SHAKE")]:
    cam.last.pop(k)
a["body"].key(f).key(f + 10, "easeinquad", rot_z=-35, rot_x=-5).key(f + 14, "easeoutquad", rot_z=35, rot_x=15).key(f + 20).key(f + 34, rot_z=0, rot_x=0)
a["right_arm"].key(f).key(f + 10, "easeinquad", rot_x=-60, bend_angle_x=90).key(f + 14, rot_x=-95, bend_angle_x=0).key(f + 20).key(f + 34, rot_x=0)
a["left_arm"].key(f).key(f + 10, "easeinquad", rot_x=-80, bend_angle_x=70).key(f + 14, rot_x=30).key(f + 20).key(f + 34, rot_x=0, bend_angle_x=0)
a["left_leg"].key(f).key(f + 10, rot_x=-15).key(f + 14, rot_x=-25).key(f + 20).key(f + 34, rot_x=0)
b["head"].key(f + 14, "easeoutquad").key(f + 17, rot_x=-35).key(f + 34)
b["body"].key(f + 14, "easeoutquad").key(f + 17, rot_x=-25).key(f + 34)
for part, y in (("right_arm", -35), ("left_arm", 35)):
    b[part].key(f + 14, "easeoutquad").key(f + 18, rot_x=-50, rot_y=y).key(f + 34)
b.key(f + 14, "easeoutquad").curve(f + 15, f + 28, hop((-14, 0, 0), (-64, 0, 0), 14))
st, f = shot("Light edges: subsurface 0 | .3 | .7 | 1.5, two lamps with shadows close behind", (0, 130, 34), (0, 0, 16), 4, sky_=NIGHT, **ACES)
for x, v in ((60, 0), (20, .3), (-20, .7), (-60, 1.5)):
    mob(st, x).key(1, subsurface=v)
    for s in (-20, 20):
        p.light("Edge", spot=True, parent=st).look(0, (x + s, -32, 42), (x, 0, 20), light_color="#7FE8FF", light_range=70, light_strength=5, light_size=0, light_fade_size=0, light_spot_radius=50, light_spot_sharpness=.5)
print(p.save(), end, "frames")
