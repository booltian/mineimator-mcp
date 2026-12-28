"""A short fight that ends in an impact flash. python tests/impact_reel.py [width height], then render "Impact reel" """
import sys

from mineimator import MOVES, Hands, PaintedFace, Project, act, walk
from own_cast import blade, fenn, grubb

w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
p = Project("Impact reel", w, h, 24, "balanced")
p.sky().key(0, bg_sky_time=-40, bg_sky_rotation=-25, bg_sunlight_strength=1.1, bg_ambient_color="#8090B0")
p.scenery("Forest").at(0, -470, -16)
sfx = lambda name, frame, volume=.7, pitch=1: p.sound(f"minecraft:{name}", frame, volume, pitch)
MISS, BLOW, BACK, CUT = 46, 82, 100, 130  # BACK: the flash is over
*slam, stay, home = MOVES["slam"]
MOVES["held slam"] = *slam, (stay[0] + 20, *stay[1:]), (home[0] + 20, *home[1:])  # he stays down while the flash lasts, and a little longer

ring = p.folder("ring")  # only the two who fight: the flash lifts it into the sky
hero, rival = fenn(p, parent=ring).at(-20, 0, 0, rot_z=90), grubb(p, parent=ring).at(35, 0, 0, rot_z=-90)
sf, zf = PaintedFace(hero, depth=True).pose(0, "angry", over=0), PaintedFace(rival, depth=True).pose(0, "angry", over=0)
Hands(rival).pose(0, "claw", over=0)
sword = Hands(hero).both(p.item("ember", image=blade())).at(0, 7, 18, rot_x=-45)

# He comes, swings and misses; the sword comes down on him
act(hero, 8, "guard")
walk(rival, 0, (13, 0), home="guard", on="grass")
act(hero, MISS, "dodge")
act(rival, MISS, "swing")  # no at=: it is a miss
sfx("entity/player/attack/sweep1", MISS - 1)
sword.key(BLOW - 20, "easeinoutsine").key(BLOW - 14, "linear", pos_y=7.5, pos_z=21, rot_x=-70, rot_y=90).key(BLOW - 9, "easeinoutsine", pos_y=7.5, pos_z=23.5, rot_x=-94).key(BLOW - 3, "easeinquad", rot_x=-99).key(BLOW, "easeinoutsine", rot_y=0, pos_y=7, pos_z=19, rot_x=-66)
sword.key(BACK, "easeoutquad").key(BACK + 4, pos_z=18, rot_x=-44)  # stuck in him for as long as the flash lasts, then all the way down
act(hero, BLOW, "held slam")
zf.pose(BLOW - 14, "shocked")

# The camera, and the flash. The rival takes the blow when the colours are back: until then both hold still
cam = p.camera().look(0, (0, 170, 30), (0, 0, 17), "linear", cam_fov=34).look(BLOW - 21, (-4, 130, 26), (-4, 0, 17), "instant")
cam.look(BLOW - 20, (10, 104, 14), (-1, 0, 18), "linear").look(BLOW - 1, (8, 92, 14), (-1, 0, 18), "instant")
assert p.impact(cam, BLOW, ring, (3, 0, 20), white=2, lines=16, push=.25) == BACK
act(rival, BACK, "fall")
zf.pose(BACK, "dead", over=2)
cam.key(BACK, "instant", cam_shake=True, cam_shake_strength_x=3, cam_shake_strength_y=1, cam_shake_strength_z=3).key(BACK + 6, "instant", cam_shake=False).key(CUT - 1, "instant")
cam.look(CUT, (30, 62, 22), (-18, 0, 17), "linear").look(CUT + 34, (24, 56, 21), (-18, 0, 17), "instant")
sf.pose(CUT + 6, "proud")
sword.key(CUT - 4, "easeinoutsine").key(CUT + 10, pos_y=7, pos_z=18, rot_x=-45)
sfx("entity/player/attack/strong1", BLOW, .8), sfx("entity/player/attack/crit1", BLOW, .6)
print(p.save(), CUT + 34, "frames")
