"""Items that change their picture in the middle of a shot: a bucket is filled, a bow is drawn, a sword gets better, a doughnut is eaten, the hands of a clock run.

python tests/item_reel.py [width height], then render "Item reel". The doughnut is drawn here, all other pictures are Minecraft's.
"""
import random
import sys
import tempfile
from pathlib import Path

from PIL import Image

from mineimator import Hands, PaintedFace, Project, act, held
from mineimator.check import _turn
from mineimator.config import work
from mineimator.moves import MOVES, POSES, _soft
from mineimator.scene import look
from mineimator.world_map import Land, state

# Steve at the pond, the bucket in his left hand. Bent down, that arm hangs straight into the water
POSES["pail"] = dict(root=(0, .3, 0, 0), right_foot=(1, 0, .8), left_foot=(-1, 0, .8), body=(3, 0, 0), head=(6, 0, 0), right_arm=(4, 0, 12, -4), left_arm=(-16, 0, 10, 3))
POSES["pail up"] = dict(root=(0, .5, 0, 0), right_foot=(1, 0, .8), left_foot=(-1, 0, .8), body=(-6, 0, 0), head=(16, 0, -3), right_arm=(6, 0, 16, -5), left_arm=(-62, 0, 24, 3))
MOVES["fill"] = ((-16, _soft, {}), (0, _soft, dict(root=(3, 5.5, 0, 0), right_foot=(5, 0, .8), left_foot=(-5, 0, .8), body=(56, 0, 0), head=(-10, 0, 0), right_arm=(-40, 0, 50, -4), left_arm=(-64, 0, 4, 2))),
                 (10, _soft, dict(root=(3.2, 6, 0, 0), body=(58, 0, 0))), (30, _soft, 0))
POSES["aim"] = dict(root=(0, 1, 0, 0), right_foot=(4, 0, .6), left_foot=(-4, 0, .6), body=(-3, 0, 0), head=(0, 0, 0), right_arm=(-90, 6, 0, 0), left_arm=(-90, -28, 0, 0))
SWORDS = "wooden", "stone", "copper", "iron", "golden", "diamond", "netherite"


def doughnut():
    """Five pictures side by side: whole, three bites from the left, all gone."""
    dough, edge, icing, light = ((214, 150, 84), (150, 92, 44), (240, 120, 170), (255, 170, 205))
    sheet, bites = Image.new("RGBA", (80, 16)), ((0, 7, 4), (2, 12, 5.5), (4, 2, 5.5))
    for n in range(4):
        for x, y in ((x, y) for x in range(16) for y in range(16)):
            far = ((x - 7.5) ** 2 + (y - 7.5) ** 2) ** .5
            if not 2.4 < far < 7.4 or any((x - a) ** 2 + (y - b) ** 2 < r * r for a, b, r in bites[:n]):
                continue
            c = edge if far > 6.3 and y > 7 else dough if far > 6.3 or y > 11 else light if (x + 2 * y) % 9 == 0 else icing
            if (x, y) in {(5, 3), (10, 4), (12, 8), (4, 10), (9, 11), (3, 6)}:
                c = ((90, 190, 240), (250, 220, 90), (120, 210, 110))[(x + y) % 3]  # sprinkles
            sheet.putpixel((16 * n + x, y), (*c, 255))
    out = Path(tempfile.gettempdir()) / "doughnut.png"
    sheet.save(out)
    return out


def meadow():
    """A pond on the right, a clearing on the left, flowers around them and trees behind."""
    land, rng = Land.flat(-112, -80, 44, 12), random.Random(4)

    def put(x, y, z, name):
        land.b[y - land.y0, z - land.z0, x - land.x0] = land.id(state(name))
    for x in range(-112, 44):
        for z in range(-80, 12):
            if -12 <= x < -7 and -1 <= z < 3:
                put(x, 63, z, "water")
            elif not (-14 <= x < -5 and -2 <= z < 12 or -64 <= x < -54 and 0 <= z < 12) and rng.random() < .36:
                put(x, 64, z, "short_grass" if rng.random() < .85 else rng.choice(("poppy", "dandelion", "cornflower", "oxeye_daisy")))
    for x, z, kind in ((0, -7, "oak"), (-17, -14, "birch"), (-52, -9, "oak"), (-78, -14, "birch"), *((rng.randrange(-108, 40), rng.randrange(-70, -36), rng.choice(("oak", "birch"))) for _ in range(50))):
        for y in range(64, 69):
            put(x, y, z, f"{kind}_log[axis=y]")
        for y, r in ((67, 2), (68, 2), (69, 1), (70, 1)):
            for dx, dz in ((i, j) for i in range(-r, r + 1) for j in range(-r, r + 1)):
                if (dx or dz or y > 68) and (abs(dx) < r or abs(dz) < r):
                    put(x + dx, y, z + dz, f"{kind}_leaves[persistent=true]")
    land.save(work() / "worlds/_item_reel/region")
    return work() / "worlds/_item_reel/region"


def main():
    w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
    p = Project("Item reel", w, h, 24)
    cam, sky, here, f = p.camera(), p.sky(), [], 0
    p.world(meadow(), (-112, 60, -80), (44, 80, 12), origin=(0, 64, 0))
    sky.key(0, "instant", bg_ground_show=False, bg_sky_time=-40, bg_sky_rotation=-25, bg_fog_distance=1500, bg_fog_size=900, bg_wind_strength=0)

    def show(o, first):
        """Only in this shot."""
        here.append(o.key(first, "instant", visible=True))
        return o

    def shot(name, n, src, dst, aside=0):
        """Gives its first frame. The camera stands still, so that only the item and who holds it move."""
        nonlocal f
        first, f = f, f + n
        while here:
            here.pop().key(first, "instant", visible=False)
        cam.look(first, src, dst, "instant", cam_fov=50).key(f - 1, "instant")
        v = look(src, dst)
        left, ahead, up = _turn(v["rot_x"], 0, v["rot_z"]).T  # the name is at the top, 20 units before the lens, so that nothing comes before it
        x, y, z = (float(s + 20 * a + 7.9 * u + aside * l) for s, a, u, l in zip(src, ahead, up, left))
        show(p.text(name).set(shadows=False, fog=False).at(x, y, z, ease="instant", visible=False, rot_x=-v["rot_x"], rot_z=v["rot_z"] + 180, sca_x=.13, sca_y=.13, sca_z=.13, emissive=1, text_outline=True, text_outline_color="#202838"), first)
        return first

    def fist(hands, side):
        """A place in the fist that goes along with it and always stays upright."""
        x, z = hands.grip[side]
        hands.pose(0, "grip", side, over=0)
        return p.folder("upright", hands[side]).set(inherit={"rotation": False}).at(x, 0, z)

    def player(first, x, y, turn, who="human", **look):
        return show(p.char(who, **look).at(x, y, 0, rot_z=turn, visible=False, ease="instant"), first)

    # 1 the bucket hangs from his fist
    a = shot("Bucket", 90, (-119, 62, 25), (-115, 14, 15), 6.5)
    steve = player(a, -104, 14, -90)
    bucket = p.item("bucket", parent=fist(Hands(steve), "left")).at(0, 0, -9.8, sca_x=.7, sca_y=.7, sca_z=.7)
    act(steve, a + 8, "pail")
    act(steve, a + 30, "fill", home="pail up")
    bucket.key(a + 36, "instant", item_name="water_bucket")
    p.sound("minecraft:item/bucket/fill1", a + 34, .8)

    # 2 three pictures of a drawn bow, at the moments of the game; let go, it is the plain bow again
    a = shot("Bow", 72, (-921, 76, 27), (-931, 32, 23.5))
    stray = player(a, -944, 32, 90, "skeleton", variant="stray")
    bow = held(stray, "bow")
    act(stray, a + 14, "aim")
    for after, name in ((18, "bow_pulling_0"), (34, "bow_pulling_1"), (40, "bow_pulling_2"), (54, "bow")):
        bow.key(a + after, "instant", item_name=name)
    stray["left_arm"].key(a + 53, "linear").key(a + 55, "easeoutquad", rot_x=-78, rot_z=-4, bend_angle_x=30).key(a + 70)
    stray["body"].key(a + 53, "linear").key(a + 55, "easeoutquad", rot_x=-9).key(a + 66, rot_x=-3)
    arrow = show(p.item("arrow").at(-933, 37.5, 18, ease="instant", visible=False, rot_y=-45, sca_x=.9, sca_y=.9, sca_z=.9), a + 54)
    arrow.key(a + 54, "linear").key(a + 62, "instant", pos_x=-831).key(a + 63, "instant", visible=False)
    p.sound("minecraft:random/bow", a + 54, .8)

    # 3 from wood to netherite in the same fist
    a = shot("Sword", 84, (-944, 74, 28), (-951, 32, 25), -3)
    steve = player(a, -944, 32, 15)
    sword = Hands(steve).hold("right", p.item("wooden_sword"), tilt=10)
    arm, head = steve["right_arm"].key(a, rot_x=-35, bend_angle_x=55, rot_z=-50), steve["head"].key(a, rot_z=-28, rot_x=-4)
    for i, name in enumerate(SWORDS[1:], 1):
        now = a + 12 * i
        sword.key(now, "instant", item_name=f"{name}_sword")
        arm.key(now - 5).key(now, rot_x=-43).key(now + 5, rot_x=-35)
        head.key(now - 4).key(now + 1, rot_x=-10).key(now + 6, rot_x=-4)
        p.sound("minecraft:random/pop", now, .5, .8 + .1 * i)

    # 4 a sheet of our own; the bites come from its left side, where his mouth is
    a = shot("Doughnut", 102, (-920, 74, 29), (-937, 33, 24.5), 8.6)
    steve = player(a, -944, 32, 75)
    face, hands = PaintedFace(steve, "pixel").pose(a, "happy", over=0), Hands(steve)
    food = p.item("doughnut", image=doughnut(), sheet=(5, 1), parent=fist(hands, "right")).at(.9, -1.3, .4, sca_x=.5, sca_y=.5, sca_z=.5)
    low, high = dict(rot_x=-50, bend_angle_x=26, rot_z=16), dict(rot_x=-60, bend_angle_x=45, rot_z=28)
    arm, head = steve["right_arm"].key(a, **low), steve["head"].key(a)
    for i in range(4):
        bite = a + 14 + 19 * i
        arm.key(bite - 7, "easeinoutsine").key(bite, "easeinoutsine", **high).key(bite + 2, "easeinoutsine").key(bite + 9, **low)
        head.key(bite - 5).key(bite, rot_x=5).key(bite + 7, rot_x=0)
        food.key(bite, "instant", item_slot=i + 1)
        face.pose(bite - 6, open=.9).pose(bite, open=0, over=2)
        p.sound(f"minecraft:random/eat{i % 3 + 1}", bite, .7)
    hands.pose(bite + 4, "relaxed", "right")
    arm.key(bite + 20, rot_x=0, bend_angle_x=8, rot_z=0)
    head.key(bite + 8).key(bite + 16, rot_z=-25)
    face.pose(bite + 8, "proud")

    # 5 clock_00 is noon, clock_16 sunset, clock_32 midnight; these pictures are neighbours, so here it may run through them. The last shot, because in a draft the light comes one frame late after a jump from night to day
    a = shot("Clock", 84, (-930, 82, 30), (-937, 32, 26.5))
    show(p.block("log", (-938 / 16 - .5, 1.5, 0), (1, 1, 2), variant="oak").key(0, "instant", visible=False), a)
    show(p.block("lantern", (-938 / 16 - .5, 1.5, 2)).key(0, "instant", visible=False), a)
    show(p.item("clock_00").at(-938, 40.5, 16, ease="instant", visible=False), a).key(a, "instant", item_name="clock_10").key(a + 6, "linear").key(a + 78, "instant", item_name="clock_22")
    sky.key(a, "instant", bg_sky_time=56.25).key(a + 6, "linear").key(a + 78, "instant", bg_sky_time=123.75)
    show(p.light().set(shadows=False).at(-938, 46, 38, ease="instant", visible=False, light_color="#FFB060", light_range=70, light_strength=0), a).key(a + 30, "linear").key(a + 50, "instant", light_strength=1.5)
    print(p.save(), f, "frames")


if __name__ == "__main__":
    main()
