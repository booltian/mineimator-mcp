"""Shining pixels on every kind of block that has them, on one wall: first as Mine-imator shows it, then with p.glow(). At night, close, by day, and off.

python tests/glow_reel.py [width height], then render "Glow reel"; look at it in high quality too, a draft has no halo
"""
import sys

from mineimator import Project
from mineimator.config import work
from mineimator.world_map import Land, state

ROWS = """
glowstone / magma_block / jack_o_lantern[facing=south] / furnace[facing=south,lit=true] / smoker[facing=south,lit=true] / blast_furnace[facing=south,lit=true] / redstone_lamp[lit=true] / sea_lantern / shroomlight / respawn_anchor[charges=4]
copper_bulb[lit=true] / oxidized_copper_bulb[lit=true] / vault[facing=south,vault_state=active] / vault[facing=south,vault_state=active,ominous=true] / trial_spawner[trial_spawner_state=active] / creaking_heart[creaking_heart_state=awake] / ochre_froglight / verdant_froglight / pearlescent_froglight / observer[facing=north,powered=true]
sculk / sculk_catalyst / crimson_stem / warped_stem / crying_obsidian / diamond_ore / deepslate_redstone_ore / cherry_planks / oak_leaves[persistent=true] / cherry_leaves[persistent=true]
"""
FLOOR = "lantern / soul_lantern / copper_lantern / torch / soul_torch / copper_torch / campfire[lit=true] / soul_campfire[lit=true] / candle[candles=3,lit=true] / amethyst_cluster / sculk_shrieker[can_summon=true] / open_eyeblossom / firefly_bush / end_rod[facing=up] / redstone_torch[lit=true] / beacon"
GEMS = {"diamond_ore": "stone", "deepslate_redstone_ore": "deepslate"}


def wall():
    """A dark wall with a block in every second place, and the small things on two steps before it."""
    land = Land.flat(0, 0, 32, 16)

    def put(x, y, z, name):
        land.b[y - land.y0, z - land.z0, x - land.x0] = land.id(state(name))
    for x in range(3, 26):
        for y in range(64, 72):
            put(x, y, 4, "deepslate_bricks")
        put(x, 64, 5, "deepslate_bricks")
    for i, row in enumerate(ROWS.strip().splitlines()):
        for k, name in enumerate(row.split(" / ")):
            put(5 + 2 * k, 70 - 2 * i, 4, name)
    for k, name in enumerate(FLOOR.split(" / ")):
        put(6 + 2 * (k % 8), 65 - k // 8, 5 + k // 8, name)
    land.save(work() / "worlds/_glow_reel/region")
    return work() / "worlds/_glow_reel/region"


def stand(p, regions, at, label):
    return p.world(regions, (0, 60, 0), (32, 80, 16), origin=(14, 64, 4), label=label, parent=p.folder(label).at(at))


def main():
    w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
    p = Project("Glow reel", w, h, 24, "balanced")
    cam, sky, regions, far = p.camera(), p.sky(), wall(), 4000
    stand(p, regions, 0, "Plain")
    lit = p.glow(stand(p, regions, far, "Glow"), extra=GEMS)
    wide, near = ((0, 330, 80), (0, 0, 62)), ((-60, 150, 75), (-60, 0, 66))
    for f, x, (src, dst), time in ((0, 0, wide, 180), (6, far, wide, 180), (12, 0, near, 180), (18, far, near, 180), (24, 0, wide, -45), (30, far, wide, -45), (36, far, wide, 180)):
        cam.look(f, (src[0] + x, *src[1:]), (dst[0] + x, *dst[1:]), "instant", cam_fov=45, cam_bloom=True, cam_bloom_threshold=.6, cam_bloom_intensity=.5)
        sky.key(f, "instant", bg_sky_time=time, bg_ground_show=False)
    lit.key(35, "instant").key(36, "instant", emissive=0).key(38, "instant", glow_color="#000000", mix_color="#000000", mix_percent=.8)  # a power cut: without emissive, then with halo and picture dark as well
    lit.key(40, emissive=1, glow_color="#FFFFFF", mix_percent=0)
    print(p.save(), "42 frames")


if __name__ == "__main__":
    main()
