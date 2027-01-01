"""Mine-imator's own wind: a meadow without it, in a breeze, a wind and a storm, a gust that runs over a wheat field, and capes and snow that agree with the grass.

python tests/wind_reel.py [width height], then render "Wind reel". Watch it in motion: stills don't show a jump.
"""
import random
import sys

from mineimator import B, Project, Wear
from mineimator.check import _turn
from mineimator.config import work
from mineimator.scene import look
from mineimator.world_map import Land, state

# strength and speed: how far and how fast every plant trembles; directional: the blows that run over the land. The directional speed decides whether it looks calm.
# It differs a little from shot to shot, so that one blow crosses the plants in front in the middle of each: to the right it is at block x in frame (n + (x - edge) / 40 + .13) * 53.3 / directional speed
BREEZE = dict(bg_wind_strength=.1, bg_wind_speed=.2, bg_wind_directional_strength=12, bg_wind_directional_speed=.1)
WIND = dict(bg_wind_strength=.2, bg_wind_speed=.25, bg_wind_directional_strength=14, bg_wind_directional_speed=.18)
STORM = dict(bg_wind_strength=.4, bg_wind_speed=.4, bg_wind_directional_strength=13, bg_wind_directional_speed=.26)
FIELD = 40, 72, -24, 4  # the wheat: x and z, in blocks


def meadow():
    """Two lands that fit into each other. The meadow: a pond, a fence and wheat in the middle, a wheat field on the right, a clearing for the two in capes on the left. And its trees, where the wind shall be weaker."""
    land, trees, rng = Land.flat(-144, -80, 112, 48), Land.blank(-144, -80, 112, 48), random.Random(4)

    def put(x, y, z, name, into=land):
        into.b[y - into.y0, z - into.z0, x - into.x0] = into.id(state(name))

    def tree(x, z, kind, tall):
        for y in range(64, 64 + tall):
            put(x, y, z, f"{kind}_log[axis=y]", trees), put(x, y, z, "air")  # no plant in a trunk
        for y, r in ((tall - 2, 2), (tall - 1, 2), (tall, 1), (tall + 1, 1)):
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    if (dx or dz or y >= tall) and (abs(dx) < r or abs(dz) < r or y < tall and rng.random() < .5):
                        put(x + dx, 64 + y, z + dz, f"{kind}_leaves[persistent=true]", trees)
    bare = {(x, z) for box in ((2, 14, -10, 0), (-13, -6, -2, 4), (-63, -55, 1, 4), FIELD) for x in range(*box[:2]) for z in range(*box[2:])}
    for x in range(-112, 112):
        for z in range(-80, 12):
            r = rng.random()
            if (x, z) in bare or r > .36:
                continue
            if r < .05 and not (-68 < x < -50 and z > 3):  # nothing tall between the lens and the two
                plant = rng.choice(("tall_grass", "tall_grass", "large_fern", "lilac"))
                put(x, 64, z, f"{plant}[half=lower]"), put(x, 65, z, f"{plant}[half=upper]")
            else:
                put(x, 64, z, "short_grass" if r < .30 else rng.choice(("poppy", "dandelion", "cornflower", "oxeye_daisy")))
    put(-59, 64, 4, "short_grass"), put(-62, 64, 4, "oxeye_daisy")  # it swung before somebody's boots
    for x0, x1, z0, z1, ditch in ((3, 13, -9, -2, -6), (*FIELD, None)):
        for x in range(x0, x1):
            for z in range(z0, z1):
                put(x, 63, z, "water" if z == ditch else "farmland[moisture=7]")
                if z != ditch:
                    put(x, 64, z, "wheat[age=7]")
    for x in range(3, 13):
        put(x, 64, -1, "oak_fence[east=true,west=true]")
    for x in range(-12, -7):
        for z in range(-1, 3):
            put(x, 63, z, "water")
    for y in (64, 65, 66):
        put(-13, y, 0, "sugar_cane"), put(-13, y, 1, "sugar_cane")
    for x, z, kind, high in ((-5, -7, "oak", 5), (-17, -14, "birch", 6), (18, -16, "oak", 6), (-52, -9, "oak", 5), (-68, -12, "birch", 6)):
        tree(x, z, kind, high)
    for _ in range(70):
        tree(rng.randrange(-106, 106), rng.randrange(-70, -36), rng.choice(("oak", "birch")), rng.choice((5, 6)))
    places = [work() / f"worlds/_wind_reel_{name}/region" for name in ("meadow", "trees")]
    land.save(places[0]), trees.save(places[1])
    return places


def main():
    w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
    p = Project("Wind reel", w, h, 24)
    cam, sky, here, ground, places, f = p.camera(), p.sky(), [], [], meadow(), 0
    sky.key(0, "instant", bg_ground_show=False, bg_sky_time=-40, bg_sky_rotation=-25, bg_fog_distance=1500, bg_fog_size=900, bg_wind=True, bg_wind_direction=90)

    def land(edge):
        """The land from the next shot on. Its box begins at block `edge`, and the blows count from there: another edge, and they come at another time. The same one for both halves."""
        while ground:
            ground.pop().key(f, "instant", visible=False)
        for label, place, influence in zip(("Meadow", "Trees"), places, (1, .3)):
            ground.append(p.world(place, (edge, 58, -80), (112, 80, 48), origin=(0, 64, 0), label=label).key(0, "instant", visible=False, wind_influence=influence).key(f, "instant", visible=True))

    def show(o, first):
        """Only in this shot."""
        here.append(o.key(first, "instant", visible=True))

    def shot(name, n, src, dst, **wind):
        """Gives its first frame. The camera stands still, so that only the wind moves."""
        nonlocal f
        first, f = f, f + n
        while here:
            here.pop().key(first, "instant", visible=False)
        sky.key(first, "instant", **wind)
        cam.look(first, src, dst, "instant", cam_fov=50).key(f - 1, "instant")
        v = look(src, dst)
        _, ahead, up = _turn(v["rot_x"], 0, v["rot_z"]).T  # the name is at the top, 60 units before the lens
        x, y, z = (float(s + 60 * a + 23 * u) for s, a, u in zip(src, ahead, up))
        show(p.text(name).set(shadows=False, fog=False).at(x, y, z, ease="instant", visible=False, rot_x=-v["rot_x"], rot_z=v["rot_z"] + 180, sca_x=.45, sca_y=.45, sca_z=.45, rgb_mul="#202838"), first)
        return first
    land(-127)
    shot("No wind", 48, (0, 250, 62), (0, 0, 42), bg_wind_strength=0)
    shot("Breeze", 144, (-70, 230, 50), (-20, 0, 42), **BREEZE)
    land(-144)
    shot("Wind", 114, (80, 230, 50), (20, 0, 42), **WIND)
    a = shot("Storm", 108, (0, 250, 62), (0, 0, 42), **STORM, bg_sky_color="#6E7F92", bg_sunlight_strength=.55)
    rain = p.particles("Rain", size=1.5, spawn_amount=40000, destroy_at_amount_val=20000, spawn_region_box_size=[560, 0, 220])
    show(rain.at(-40, 20, 200, a - 90, ease="instant", rot_y=20, spawn=True, visible=False), a)  # it falls unseen until the cut
    x = (FIELD[0] + FIELD[1]) / 2 * B
    a = shot("A gust", 198, (x, 190, 95), (x, -150, 0), **{**WIND, "bg_wind_directional_speed": .225}, bg_sky_color="#78A7FF", bg_sunlight_strength=1)
    sky.key(a + 10, "easeinoutsine").key(a + 60, "easeinoutsine", bg_wind_strength=.35).key(a + 130, "easeinoutsine").key(a + 190, "instant", bg_wind_strength=.2)  # inside a shot only the strength changes
    for name, n, side, src, x, speed in (("Wind to the right", 120, 1, (-930, 150, 30), -944, .18), ("Wind to the left", 120, -1, (-980, 142, 36), -963, .2)):
        a = shot(name, n, src, (x, 32, 24), **{**WIND, "bg_wind_directional_speed": speed}, bg_wind_direction=90 * side)
        for who, kind, x, worn in (("steve", "wide", -964, "cape"), ("alex", "slim", -924, "long hair")):
            m = p.char("human", who, variant=who, type=kind).at(x, 32, 0, rot_z=-60 * side, visible=False, ease="instant")
            show(m, a)
            Wear(m, worn, wind=(30 * side, 0))
    show(p.particles("Snow", spawn_amount=6000, destroy_at_amount_val=6000, spawn_region_box_size=[500, 0, 200]).at(-930, 0, 130, a - 90, ease="instant", rot_y=-15, spawn=True, visible=False), a)
    print(p.save(), f, "frames")


if __name__ == "__main__":
    main()
