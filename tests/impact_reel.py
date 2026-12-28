"""A short fight that ends in an impact flash. python tests/impact_reel.py [width height], then render "Impact reel" """
import sys

from mineimator import Hands, PaintedFace, Project, act, walk

w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
p = Project("Impact reel", w, h, 24, "balanced")
p.sky().key(0, bg_sky_time=-40, bg_sky_rotation=-25, bg_sunlight_strength=1.1, bg_ambient_color="#8090B0")
p.scenery("Forest").at(0, -470, -16)
sfx = lambda name, frame, volume=.7, pitch=1: p.sound(f"minecraft:{name}", frame, volume, pitch)
MISS, BLOW, CUT = 46, 82, 110

ring = p.folder("ring")  # only the two who fight: the flash lifts it into the sky
steve, zombie = p.char("human", "Steve", ring).at(-20, 0, 0, rot_z=90), p.char("zombie", "Zombie", ring).at(35, 0, 0, rot_z=-90)
sf, zf = PaintedFace(steve).pose(0, "angry", over=0), PaintedFace(zombie).pose(0, "angry", over=0)
Hands(zombie).pose(0, "claw", over=0)
sword = Hands(steve).both(p.item("diamond_sword")).at(0, 5.5, 18.5, rot_x=-65)

# He comes, swings and misses; the sword comes down on him
act(steve, 8, "guard")
walk(zombie, 0, (13, 0), home="guard", on="grass")
act(steve, MISS, "dodge")
act(zombie, MISS, "swing")  # no at=: it is a miss
sfx("entity/player/attack/sweep1", MISS - 1)
sword.key(BLOW - 20, "easeinoutsine").key(BLOW - 9, "easeinoutsine", pos_y=7, pos_z=25, rot_x=-104).key(BLOW - 3, "easeinquad", rot_x=-110).key(BLOW, "easeinoutsine", pos_y=6, pos_z=19, rot_x=-66)
sword.key(BLOW + 7, "easeoutquad").key(BLOW + 11, pos_z=18, rot_x=-44)  # stuck in him for as long as the flash lasts, then all the way down
act(steve, BLOW, "slam")
zf.pose(BLOW - 14, "shocked")

# The camera, and the flash. The zombie takes the blow when the colours are back: until then both hold still
cam = p.camera().look(0, (0, 170, 30), (0, 0, 17), "linear", cam_fov=34).look(BLOW - 21, (-4, 130, 26), (-4, 0, 17), "instant")
cam.look(BLOW - 20, (10, 104, 14), (-1, 0, 18), "linear").look(BLOW - 1, (8, 92, 14), (-1, 0, 18), "instant")
back = p.impact(cam, BLOW, ring, (3, 0, 20))
act(zombie, back, "fall")
zf.pose(back, "dead", over=2)
cam.key(back, "instant", cam_shake=True, cam_shake_strength_x=3, cam_shake_strength_y=1, cam_shake_strength_z=3).key(back + 6, "instant", cam_shake=False).key(CUT - 1, "instant")
cam.look(CUT, (30, 62, 22), (-18, 0, 17), "linear").look(CUT + 34, (24, 56, 21), (-18, 0, 17), "instant")
sf.pose(CUT + 6, "proud")
sword.key(CUT - 4, "easeinoutsine").key(CUT + 10, pos_y=5.5, pos_z=18.5, rot_x=-65)
sfx("entity/player/attack/strong1", BLOW, .8), sfx("entity/player/attack/crit1", BLOW, .6), sfx("mob/zombie/death", back, .6)
print(p.save(), CUT + 34, "frames")
