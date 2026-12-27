"""Moving test of the painted faces: styles, feelings, talking, mobs. python tests/face_reel.py [width height [skin.png]], then render "Face reel" """
import sys

from mineimator import FEELINGS, STYLES, B, PaintedFace, Project

w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
p = Project("Face reel", w, h, 24, "balanced")
p.sky().key(0, bg_sky_time=-40, bg_sky_rotation=-25, bg_sunlight_strength=1.1, bg_ambient_color="#8090B0")
cam = p.camera()
SKIN = sys.argv[3] if len(sys.argv) > 3 else None
label = p.text("", face_camera=True)


def shot(f0, f1, src, dst, src2=None, dst2=None, fov=30):
    s = lambda q: [c * B for c in q]
    cam.look(f0, s(src), s(dst), "linear", cam_fov=fov).look(f1 - 1, s(src2 or src), s(dst2 or dst), "instant")


def say_label(f, words, x, z):
    label.key(f, "instant", text=words, pos_x=x * B, pos_y=0, pos_z=z * B, sca_x=.3, sca_y=.3, sca_z=.3)


def mc(name, f, v=.5, pitch=1.0):
    p.sound(f"minecraft:{name}", f, v, pitch)


# 1: one head, seven styles, each with the same four feelings
F = 0
CYCLE = ("neutral", "laugh", "scared", "furious")
for i, style in enumerate(s for s in STYLES if s != "own"):
    x = i * 40
    steve = p.char("human", f"Steve {style}").at(x * B, 0, 0)
    face = PaintedFace(steve, style)
    f = F + i * 36
    for j, feeling in enumerate(CYCLE):
        face.pose(f + 9 * j, feeling, over=0 if j == 0 else 4)
    steve["head"].key(f, "easeinoutsine", rot_z=-14).key(f + 35, rot_z=14)
    say_label(f, style, x, 2.2)
    shot(f, f + 36, (x + .4, 2.9, 1.8), (x, 0, 1.78))
    mc("note/pling", f, .4, 2 ** ((i * 2 - 5) / 12))

# 2: all feelings of one face
F = 36 * len(STYLES)
X = 400
steve = p.char("human", "Steve feels").at(X * B, 0, 0)
face = PaintedFace(steve, "cartoon")
for i, feeling in enumerate(FEELINGS):
    f = F + 14 * i
    face.pose(f, feeling, over=4 if i else 0)
    say_label(f, feeling, X, 2.2)
shot(F, F + 14 * len(FEELINGS), (X + .3, 2.7, 1.8), (X, 0, 1.78), (X - .3, 2.7, 1.8), (X, 0, 1.78))

# 3: two talk
G, X = F + 14 * len(FEELINGS), 500
label.key(G, "instant", text="")
villager = p.char("villager", "Villager").at((X - .75) * B, 0, 0, rot_z=50)
creeper = p.char("creeper", "Creeper").at((X + .75) * B, 0, 0, rot_z=-50)
v, c = PaintedFace(villager, "cartoon"), PaintedFace(creeper, "cartoon")
v.pose(G, "happy", over=0), c.pose(G, "neutral", over=0)
v.say(G + 8, "Nice weather today.")
mc("mob/villager/idle1", G + 8, .8), mc("mob/villager/idle2", G + 26, .8, 1.1)
c.blink(G + 20)
c.pose(G + 44, "sly")
c.say(G + 60, "Boom.")
mc("random/fuse", G + 60, .7)
v.blink(G + 52)
v.pose(G + 68, "shocked"), mc("mob/villager/hit1", G + 69, .8, 1.2)
c.pose(G + 84, "laugh"), v.pose(G + 92, "cry", over=6), mc("mob/villager/no1", G + 94, .8)
villager.key(G + 67).key(G + 72, pos_x=(X - .95) * B, rot_x=-8).key(G + 82, rot_x=0)
shot(G, G + 40, (X + .35, 3.1, 1.65), (X - .1, 0, 1.5), (X + .35, 2.8, 1.65), (X - .15, 0, 1.52))
shot(G + 40, G + 66, (X - .1, 2, 1.45), (X + .72, 0, 1.25))
shot(G + 66, G + 120, (X + .5, 2.4, 1.75), (X - .7, 0, 1.6), (X + .5, 3.3, 1.7), (X - .05, 0, 1.45))

# 4: everybody, in four pictures: name, style, x, height of the feet
K = G + 120
GROUPS = ((("warden", "cartoon", -1.75, 0), ("enderman", "anime", .05, 0), ("iron_golem", "comic", 1.75, 0)),
          (("zombie", "dots", -2.2, 0), ("witch", "anime", -1.1, 0), ("me", "cartoon", 0, 0), ("piglin", "comic", 1.1, 0), ("skeleton", "screen", 2.2, 0)),
          (("chicken", "cartoon", -1.55, 0), ("fox", "cartoon", -.85, 0), ("cat", "anime", -.15, 0), ("pig", "cartoon", .65, 0), ("slime", "pixel", 1.55, 0)),
          (("sheep", "comic", -1.8, 0), ("cow", "anime", -.6, 0), ("allay", "cartoon", .5, 1), ("spider", "horror", 1.9, .25)))
VIEW = ((2.35, 8.2), (1.75, 6.6), (.5, 5), (.95, 6.4))
PLAY = (("neutral", "furious", "laugh"), ("happy", "shocked", "smug"), ("thinking", "love", "scared"), ("sad", "excited", "evil"), ("bored", "sly", "dizzy"))
for g, group in enumerate(GROUPS):
    X, f = 600 + 60 * g, K + 48 * g
    for i, (name, style, x, z) in enumerate(group):
        mine = name == "me"
        mob = p.char("human" if mine else name, f"Group {name}", skin=SKIN if mine else None).at((X + x) * B, 0, z * B)
        face = PaintedFace(mob, style)
        for j, feeling in enumerate(PLAY[(i + g) % len(PLAY)]):
            face.pose(f + 16 * j + (2 * i if j else 0), feeling, over=4 if j else 0)
    z, far = VIEW[g]
    shot(f, f + 48, (X - .3, far, z + .15), (X, 0, z), (X + .3, far, z + .15), (X, 0, z))
print(p.save(), K + 48 * len(GROUPS), "frames")
