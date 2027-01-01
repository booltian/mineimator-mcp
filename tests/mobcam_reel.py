"""Cameras that ride along: behind a rider, over a shoulder, in a circle round a walker, through a zombie's eyes, on a boat, behind a bee.

python tests/mobcam_reel.py [width height], then render "Mobcam reel". Watch it in motion: stills don't show a jolt.
"""
import math
import random
import sys

import numpy as np

from mineimator import B, PaintedFace, Project, run, walk
from mineimator.check import _turn, eye, keys
from mineimator.config import work
from mineimator.ride import Rider, jump, ride
from mineimator.wear import stand
from mineimator.world_map import Land, state

WALK, RIVER, WOOD, MEADOW, GALLOP = 0, -50, -100, 50, 100  # x of the five places, in blocks. In all of them the camera looks to +Y, away from the sun
FENCE = 2  # its y in blocks


def bee_at(f):
    """Where the bee is: a winding way between the trunks."""
    y = 3.4 * f
    return np.array((WOOD * B + 15 * math.sin(y / 42), -170 + y, 34 + 5 * math.sin(y / 60)))


def country():
    """One piece of land: a river, a wood with high trunks, and three meadows with trees round them."""
    land, rng = Land.flat(-128, -72, 128, 72), random.Random(11)

    def put(x, y, z, name):
        land.b[y - land.y0, z - land.z0, x - land.x0] = land.id(state(name))

    def tree(x, z, kind, tall):
        for y in range(64, 64 + tall):
            put(x, y, z, f"{kind}_log[axis=y]")
        for y, r in ((tall - 2, 2), (tall - 1, 2), (tall, 1), (tall + 1, 1)):
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    if (dx or dz or y >= tall) and (abs(dx) < r or abs(dz) < r):
                        put(x + dx, 64 + y, z + dz, f"{kind}_leaves[persistent=true]")
    bank = lambda z: RIVER + round(1.5 * math.sin(z / 9))  # the middle of the water
    for z in range(-72, 72):
        for x in range(-128, 128):
            if abs(x - bank(z)) <= 4:
                put(x, 63, z, "water"), put(x, 62, z, "water"), put(x, 61, z, "sand")
            elif min(abs(x - WALK), abs(x - MEADOW), abs(x - GALLOP)) > 1 and (r := rng.random()) < .34:  # bare where somebody walks
                put(x, 64, z, "short_grass" if r < .28 else rng.choice(("poppy", "dandelion", "cornflower", "oxeye_daisy")))
    trunks = []

    def grow(x, z, kind, tall):
        if all((x - a) ** 2 + (z - b) ** 2 > 20 for a, b in trunks) and -124 < x < 124 and -69 < z < 69:
            trunks.append((x, z)), tree(x, z, kind, tall)
    for f in range(-20, 130, 6):  # the wood: trunks close to the bee's way, in turn on both sides, leaves high above it
        x, y, _ = bee_at(f) / B
        for side in ((-1, 1) if f % 12 else (1, -1)):
            grow(round(x + side * rng.uniform(2.2, 3.4)), round(y + rng.uniform(-1, 1)), rng.choice(("birch", "spruce")), rng.choice((8, 9)))
    for _ in range(1900):
        x, z = rng.randrange(-124, 124), rng.randrange(-69, 69)
        if abs(x - WOOD) < 22:
            if abs(x - WOOD) > 4:
                grow(x, z, rng.choice(("birch", "spruce")), rng.choice((7, 8, 9)))
        elif not -40 < z < 34 or min(abs(x - WALK), abs(x - MEADOW)) > 9 and abs(x - GALLOP) > (5 if z < 6 else 12) and abs(x - bank(z)) > 7 and rng.random() < .3:
            grow(x, z, rng.choice(("oak", "birch")), rng.choice((5, 6)))
    for dx in range(-1, 2):
        put(GALLOP + dx, 64, FENCE, f"oak_fence[east={str(dx < 1).lower()},west={str(dx > -1).lower()}]")
    land.save(work() / "worlds/_mobcam_reel/region")
    return work() / "worlds/_mobcam_reel/region"


def main():
    w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
    p = Project("Mobcam reel", w, h, 24)
    p.world(country(), (-128, 58, -72), (128, 82, 72), origin=(0, 64, 0))
    p.sky().key(0, "instant", bg_ground_show=False, bg_sky_time=-40, bg_sky_rotation=155, bg_fog_distance=1500, bg_fog_size=900, bg_wind_strength=.3)
    shots, f = [], 0

    def shot(words, n, on, level=False, fov=55, last=False):
        """Gives the camera and its first and last frame. It is made on a mob and films as long as it is visible, and its name hangs on it."""
        nonlocal f
        a, f = f, f + n
        cam = p.camera(words, on)
        if level:
            cam.set(inherit={"rotation": False})
        if a:
            cam.key(0, "instant", visible=False)
        edge = 3 * math.tan(math.radians(fov / 2))  # half the height of the picture, 3 units before the lens: nothing else comes so near
        size = min(.016 * edge, 1.7 * edge * w / h / 6 / len(words))
        p.text(words, parent=cam).set(shadows=False, fog=False).at(0, 3, .8 * edge, rot_z=180, sca_x=size, sca_y=size, sca_z=size, emissive=1, text_outline=True, text_outline_color="#202838")
        shots.append((cam, a, f - 1))
        cam.last.update(VISIBLE=True, CAM_FOV=fov)
        return cam, a, f - 1

    def off(cam):
        cam.key(f, "instant", visible=False)

    def player(x, y, turn, first, who="human"):
        """Not there before its own shot."""
        return p.char(who).at(x, y, 0, rot_z=turn, visible=False, ease="instant").key(first, "instant", visible=True)

    # 1 on the horse as a whole, not on its body, which rocks and jumps
    horse = p.char("horse", saddle="true").at(GALLOP * B, -190, 0)
    Rider(p.char("human"), horse)
    end = ride(horse, 0, (GALLOP * B, FENCE * B + 8 - 140), "gallop", start=False, stop=False, on="grass")
    end = jump(horse, end, (GALLOP * B, FENCE * B + 8), on="grass")
    ride(horse, end, [(GALLOP * B + 4, 230), (GALLOP * B + 50, 450)], "gallop", stop=False, on="grass")
    cam, a, b = shot("Behind the rider", 84, horse)
    cam.look(a, (-9, -58, 62), (-3, 40, 26))
    off(cam)

    # 2 and 3 one walk, two cameras on the walker. He sets off 12 frames before the cut: the first step is a jolt
    steve = player(WALK * B, -160, 0, f - 12)
    walk(steve, f - 12, (WALK * B, 40), on="grass")
    cam, a, _ = shot("Over the shoulder", 84, steve)
    cam.look(a, (-13, -36, 38), (-2, 60, 20))
    off(cam)
    cam, a, b = shot("In a circle", 72, steve, level=True)
    cam.orbit(a, (0, 0, 19), 74, 60).orbit(b, (0, 0, 19), 74, 190)
    off(cam)

    # 4 and 5 one walk again: the camera sits in the zombie's head, which sways as it walks, and then at the same height on the zombie as a whole, which does not. Both see its arms
    first = f
    zombie, prey = player(MEADOW * B, -82, 0, first - 12, "zombie"), player(MEADOW * B, 62, 20, first)
    walk(zombie, first - 12, (MEADOW * B, 60), free=("right_arm", "left_arm"))
    for i, side in enumerate(("right_arm", "left_arm")):
        zombie[side].curve(first - 12, first + 132, lambda t, i=i: dict(rot_x=-88 + 4 * math.sin(19 * t + 2 * i), rot_z=(4, -4)[i]), 4)
    face = PaintedFace(prey).pose(first, "neutral", over=0)
    prey["head"].key(first).key(first + 72).key(first + 79, rot_z=-40)
    prey.key(first + 76).key(first + 88, rot_z=180)
    prey["head"].key(first + 88, rot_z=0)
    face.pose(first + 82, "scared")
    run(prey, first + 102, (MEADOW * B + 20, 300), on="grass")
    p.sound("minecraft:mob/zombie/say1", first + 66, .6)
    cam, a, _ = shot("In its head", 60, zombie["head"], fov=70)
    cam.look(a, (0, 0, 4), (0, 40, -4))
    off(cam)
    cam, a, _ = shot("The same walk, no sway", 72, zombie, fov=70)
    cam.look(a, (0, 0, 28), (0, 40, 20))
    off(cam)

    # 6 on the bow of a boat, looking back at the one who rows it. His seat is the game's, the oars are 5 further forwards: there he can hold them
    first = f
    boat = p.special("boat").at(0, 0, 0, visible=False, ease="instant")

    def float_(t):
        s = 84 * t
        y = 190 - 2.6 * s
        mid = lambda y: RIVER * B + 8 + 20 * math.sin(y / 144)
        return dict(pos_x=mid(y), pos_y=y, pos_z=-4.2 + .4 * math.sin(s / 7), rot_x=1.5 * math.sin(s / 9), rot_y=2 * math.sin(s / 12), rot_z=180 + math.degrees(math.atan((mid(y + 1) - mid(y - 1)) / 2)), visible=True)
    boat.curve(first, first + 84, float_)
    rower = p.char("human", parent=boat).at(0, 0, -6.6, sca_x=.9375, sca_y=.9375, sca_z=.9375)
    for m, side in ((-1, "right"), (1, "left")):
        rower[f"{side}_leg"].key(0, rot_x=-81, rot_z=m * 18)
        oar, forwards = boat[f"{side}_paddle"], [float(v) for v in _turn(0, m * -45, m * -30).T @ (0, 5, 0)]
        swing = lambda t, much, late=0: much * math.sin(84 * t * math.tau / 21 - late)  # late=1 is the game's: both dip, pull back through the water and lift. Ahead instead of late, he rows backwards
        oar.curve(first, first + 84, lambda t, m=m, at=forwards: dict(zip(("pos_x", "pos_y", "pos_z"), at), rot_y=-m * swing(t, 12), rot_z=m * swing(t, 24, 1)))
        blade = np.array([_turn(0, m * -45, m * -30) @ _turn(0, -m * swing(s / 84, 12), m * swing(s / 84, 24, 1)) @ (m * 12, 0, 0) for s in range(22)])
        assert np.diff(blade[:, 1]) @ (blade[:-1, 2] < blade[:, 2].mean()) < -5, "the blade has to go back while it is in the water"
        rower[f"{side}_arm"].key(0, ik_target=p.folder("handle", oar).at(-m * 4, 0, 0))
    for i in range(4):
        p.sound(f"minecraft:entity/boat/paddle_water{i + 1}", first + 3 + 21 * i, .5)
    rower["body"].curve(first, first + 84, lambda t: dict(rot_x=swing(t, 4, 1)))
    cam, a, b = shot("On the boat", 84, boat)
    cam.look(a, (17, 36, 27), (0, -2, 13))
    off(cam)

    # 7 behind a bee, through the wood
    first = f
    bee = p.char("bee").at(0, 0, 0, visible=False, ease="instant")
    turn = lambda s: math.degrees(math.atan2(*(bee_at(s + 1) - bee_at(s - 1))[:2]))

    def fly(t):
        s = 96 * t
        x, y, z = bee_at(s)
        up = (bee_at(s + 1) - bee_at(s - 1))[2] / 2
        return dict(pos_x=x, pos_y=y, pos_z=z, rot_x=-math.degrees(math.atan(up / 3.4)), rot_y=-2 * (turn(s + 1) - turn(s - 1)), rot_z=turn(s), visible=True)
    bee.curve(first, first + 95, fly)
    for m, side in ((1, "right"), (-1, "left")):
        bee[f"{side}_wing"].curve(first, first + 95, lambda t, m=m: dict(rot_y=m * (30 if round(95 * t) % 2 else -25)))
    for i in range(2):
        p.sound(f"minecraft:mob/bee/loop{i + 1}", first + 46 * i, .5, length=2, fade=.1)
    cam, a, b = shot("Behind a bee", 96, bee)
    cam.look(a, (15, -36, 24), (-5, 30, -2)).key(b)
    file = p.save()

    land = Land(work() / "worlds/_mobcam_reel/region")
    places = [(cam.d["name"], a, [eye(keys(cam.d), g, where)[0] for g in range(a, b + 1)]) for cam, a, b in shots for where in (stand(p, cam.d, b + 1),)]
    for what, a, way in (*places, ("the bee", first, [bee_at(s) + (0, 0, 4) for s in range(96)])):  # nothing may go through the lens or the bee: no block, leaf or grass within 10 units
        for g, at in enumerate(way, a):
            for d in np.stack(np.meshgrid(*[(-10, 0, 10)] * 3), -1).reshape(-1, 3):
                x, y, z = (math.floor(v) for v in (at + d) / B)
                assert z < 0 or land.states[land.b[64 + z - land.y0, y - land.z0, x - land.x0]]["Name"].endswith("air"), f"{what}: something is too near in frame {g}"
    print(file, f, "frames", [(c.d["name"], a, b) for c, a, b in shots])


if __name__ == "__main__":
    main()
