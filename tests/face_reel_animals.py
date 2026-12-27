"""Moving test of the mobs' own faces: eyes and mouths of their own design, jaws that follow their voices. python tests/face_reel_animals.py [width height], then render "Face reel animals" """
import sys

from mineimator import B, PaintedFace, Project

w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
p = Project("Face reel animals", w, h, 24, "balanced")
p.sky().key(0, bg_sky_time=-40, bg_sky_rotation=-25, bg_sunlight_strength=1.1, bg_ambient_color="#8090B0")
cam = p.camera()
# mob, where its head is (forward, up) and how far the camera stays, feeling before, its voice, volume, feeling after, frames
CAST = (("chicken", 5, 12, 28, "neutral", "chicken/say1", .8, "shocked", 34), ("cow", 12, 19, 34, "neutral", "cow/say1", .9, "love", 44), ("sheep", 12, 19, 32, "bored", "sheep/say1", .8, "angry", 42),
        ("pig", 12, 11, 34, "neutral", "pig/say2", .8, "happy", 36), ("wolf", 9, 8, 27, "angry", "wolf/growl1", .8, "sad", 46), ("cat", 10, 7, 24, "neutral", "cat/meow1", .8, "excited", 40),
        ("fox", 9, 6, 27, "sly", "fox/screech1", .5, "shocked", 42), ("panda", 16, 11, 40, "worried", "panda/sneeze1", .8, "laugh", 36), ("polar_bear", 18, 14, 32, "sad", "polarbear/idle1", .8, "furious", 40),
        ("bee", 5, 6, 26, "neutral", "bee/aggressive1", .4, "angry", 36), ("turtle", 14, 4, 26, "sleepy", "turtle/idle1", .9, "surprised", 34), ("phantom", 12, 3, 24, "neutral", "phantom/idle1", .5, "angry", 36),
        ("endermite", 4, 2, 15, "sleepy", "silverfish/say1", .6, "furious", 32), ("spider", 8, 6, 30, "bored", "spider/say1", .7, "furious", 40), ("creeper", 4, 22, 30, "sad", "creeper/say1", .7, "happy", 38),
        ("ghast", 36, 36, 150, "neutral", "ghast/scream1", .5, "furious", 46), ("happy_ghast", 32, 32, 130, "happy", "happy_ghast/ambient1", .7, "excited", 40), ("enderman", 4, 43, 34, "bored", "endermen/scream1", .4, "furious", 46),
        ("warden", 9, 40, 58, "sad", "warden/roar_1", .4, "furious", 62), ("guardian", 8, 9, 46, "neutral", "guardian/guardian_idle1", .8, "scared", 32), ("villager", 4, 29, 30, "neutral", "villager/haggle1", .8, "smug", 38),
        ("wandering_trader", 4, 29, 30, "bored", "wandering_trader/haggle1", .8, "excited", 40), ("piglin", 4, 28, 30, "bored", "piglin/idle1", .8, "angry", 36), ("strider", 8, 24, 46, "worried", "strider/idle1", .7, "sad", 36),
        ("ravager", 26, 24, 70, "bored", "ravager/roar1", .6, "evil", 50), ("ender_dragon", 110, 60, 105, "neutral", "enderdragon/growl1", .4, "evil", 74))
AIR = dict(phantom=60, bee=14, ghast=80, happy_ghast=60, guardian=10)  # those that fly or swim: at height 0 their heads or tentacles are in the ground
f, marks = 0, []
for i, (name, ahead, up, far, before, voice, volume, after, long) in enumerate(CAST):
    x, side = i * 100 * B, -1 if i % 2 else 1
    air = AIR.get(name, 0)
    up += air
    mob = p.char(name, name).at(x, 0, air, rot_z=26 * side)
    face = PaintedFace(mob).pose(f, before, over=0)
    face.blink(f + 5)
    end = face.voice(f + 12, f"minecraft:mob/{voice}", volume)
    face.pose(max(end, f + 16), after, over=5)
    long = max(long, end - f + 20)
    head = next((mob[n] for n in ("head",) if n in mob.parts), None)
    if head and name != "ender_dragon":
        head.key(f, "easeinoutquad").key(f + 11).key(f + 16, rot_x=(head.last.get("ROT_X") or 0) - 9).key(f + 28, rot_x=(head.last.get("ROT_X") or 0))
    mid = x + side * ahead * .42
    cam.look(f, (mid - side * ahead * .1, ahead + far, up + 3), (mid, ahead * .5, up), "linear", cam_fov=35)
    cam.look(f + long - 1, (mid - side * ahead * .1, ahead + far * .9, up + 2.6), (mid, ahead * .5, up), "instant")
    if air:
        for j in range(f, f + long + 14, 14):
            mob.key(j, "easeinoutsine", pos_z=air + (air * .04 + 1) * ((j - f) // 14 % 2))
    marks += [f + 3, f + 18, f + long - 3]
    f += long
cam.key(f)
print(p.save(), f, "frames;", *marks)
