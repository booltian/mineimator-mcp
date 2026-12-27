"""Shows everything from outside: a mod's blocks and mob, a texture pack, a skin, a poster, a font, a modded world. All art is made here, so nothing has to be downloaded.

python tests/feature_reel_3.py, then preview "Feature reel 3" at frames 5, 15, 25, 35, 45, 55
"""
import io
import json
import tempfile
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import buildings
from mineimator import B, Project
from mineimator import mods
from mineimator.config import assets_dir
from mineimator.world_map import Land, state

OUT = Path(tempfile.gettempdir()) / "mineimator-reel-3"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(3)


def tex(color, spots=(), size=16, noise=14):
    """A Minecraft-like texture: one colour with a little noise, and rectangles (x0, y0, x1, y1, colour)."""
    img = Image.new("RGB", (size, size), color)
    px = np.asarray(img).astype(int) + rng.integers(-noise, noise + 1, (size, size, 1))
    img = Image.fromarray(px.clip(0, 255).astype("uint8")).convert("RGBA")
    for *box, c in spots:
        ImageDraw.Draw(img).rectangle(box, fill=c)
    return img


def mod_jar():
    """What a mod's .jar looks like inside: assets/<mod>/blockstates, models, textures, geo."""
    a, files = "assets/school/", {}
    files[a + "blockstates/globe.json"] = {"variants": {"": {"model": "school:block/globe"}}}
    files[a + "models/block/globe.json"] = {"textures": {"wood": "minecraft:block/oak_planks", "sea": "school:block/sea"}, "elements": [
        {"from": [4, 0, 4], "to": [12, 1, 12], "faces": {d: {"texture": "#wood"} for d in ("up", "north", "south", "east", "west")}},
        {"from": [7.5, 1, 7.5], "to": [8.5, 4, 8.5], "faces": {d: {"texture": "#wood"} for d in ("north", "south", "east", "west")}},
        {"from": [4, 4, 4], "to": [12, 12, 12], "rotation": {"origin": [8, 8, 8], "axis": "z", "angle": 22.5}, "faces": {d: {"uv": [0, 0, 16, 16], "texture": "#sea"} for d in ("up", "down", "north", "south", "east", "west")}}]}
    files[a + "blockstates/locker.json"] = {"variants": {f"facing={d}": {"model": "school:block/locker", "y": y} for d, y in (("north", 0), ("east", 90), ("south", 180), ("west", 270))}}
    files[a + "models/block/locker.json"] = {"parent": "minecraft:block/orientable", "textures": {"top": "school:block/steel", "side": "school:block/steel", "front": "school:block/locker"}}
    files[a + "blockstates/hedge.json"] = {"variants": {"": {"model": "school:block/hedge"}}}
    files[a + "models/block/hedge.json"] = {"parent": "minecraft:block/leaves", "textures": {"all": "school:block/hedge"}}
    pics = {"block/sea": tex("#3A78C8", [(2, 3, 6, 8, "#5FA84A"), (5, 7, 8, 12, "#5FA84A"), (10, 4, 14, 7, "#5FA84A")]), "block/steel": tex("#6B87A8"),
            "block/locker": tex("#7C99BB", [(1, 1, 14, 14, "#5D7896"), (4, 3, 11, 3, "#2E3C4E"), (4, 5, 11, 5, "#2E3C4E"), (11, 8, 12, 10, "#E8E8E8")]),
            "block/hedge": tex("#C8C8C8", noise=50), "entity/owl": owl_skin()}
    files[a + "geo/owl.geo.json"] = OWL
    with zipfile.ZipFile(OUT / "school-mod.jar", "w") as z:
        for n, d in files.items():
            z.writestr(n, json.dumps(d))
        for n, i in pics.items():
            z.writestr(f"{a}textures/{n}.png", mods.png(i))
    return OUT / "school-mod.jar"


# A mob the way GeckoLib mods and Blockbench write it. Measures in 1/16 block, the face to the north (-z), "uv" the corner of the unfolded box
OWL = {"format_version": "1.12.0", "minecraft:geometry": [{"description": {"identifier": "geometry.owl", "texture_width": 64, "texture_height": 64}, "bones": [
    {"name": "body", "pivot": [0, 3, 0], "cubes": [{"origin": [-5, 3, -4], "size": [10, 12, 8], "uv": [0, 0]}]},
    {"name": "head", "parent": "body", "pivot": [0, 15, 0], "cubes": [{"origin": [-6, 15, -5], "size": [12, 9, 10], "uv": [0, 20]},
                                                                      {"origin": [-1, 17, -6.5], "size": [2, 3, 1.5], "uv": {"north": {"uv": [40, 0], "uv_size": [2, 3]}, "up": {"uv": [40, 0], "uv_size": [2, 2]}, "east": {"uv": [40, 0], "uv_size": [2, 3]}, "west": {"uv": [40, 0], "uv_size": [2, 3]}}}]},
    {"name": "ear_r", "parent": "head", "pivot": [-4, 24, -2], "rotation": [0, 0, -20], "cubes": [{"origin": [-6, 23, -3], "size": [3, 5, 2], "uv": [48, 0]}]},
    {"name": "ear_l", "parent": "head", "pivot": [4, 24, -2], "rotation": [0, 0, 20], "cubes": [{"origin": [3, 23, -3], "size": [3, 5, 2], "uv": [48, 0], "mirror": True}]},
    {"name": "wing_r", "parent": "body", "pivot": [-5, 14, 0], "cubes": [{"origin": [-7, 5, -3], "size": [2, 10, 6], "uv": [0, 40]}]},
    {"name": "wing_l", "parent": "body", "pivot": [5, 14, 0], "cubes": [{"origin": [5, 5, -3], "size": [2, 10, 6], "uv": [0, 40], "mirror": True}]},
    {"name": "feet", "pivot": [0, 3, 0], "cubes": [{"origin": [-4, 0, -4], "size": [3, 3, 4], "uv": [20, 40]}, {"origin": [1, 0, -4], "size": [3, 3, 4], "uv": [20, 40]}]}]}]}


def owl_skin():
    img = tex("#8A5A34", size=64, noise=10)
    d = ImageDraw.Draw(img)
    d.rectangle((8, 9, 17, 19), fill="#E3C79A")                          # belly: the front of the body box
    for x in range(8, 18, 3):
        for y in range(10, 20, 3):
            d.point((x + y % 2, y), fill="#A87848")
    d.rectangle((10, 30, 21, 38), fill="#D8B584")                        # face: the front of the head box
    for x in (11, 17):
        d.rectangle((x, 31, x + 3, 34), fill="white"), d.rectangle((x + 1, 32, x + 2, 33), fill="#16161C")
    d.rectangle((40, 0, 43, 3), fill="#F0A020"), d.rectangle((20, 40, 36, 48), fill="#F0A020")
    return img


def texture_pack():
    """A resource pack is a .zip with pack.mcmeta and textures under the names Minecraft uses."""
    with zipfile.ZipFile(OUT / "winter-pack.zip", "w") as z:
        z.writestr("pack.mcmeta", json.dumps({"pack": {"pack_format": 46, "supported_formats": [34, 99], "min_format": 34, "max_format": 99, "description": "made by feature_reel_3"}}))
        for n, i in {"grass_block_top": tex("#F4F8FF", noise=5), "grass_block_side": tex("#7A5638", [(0, 0, 15, 4, "#F4F8FF")]), "oak_planks": tex("#B06A8C", [(0, y, 15, y, "#7E4562") for y in (3, 7, 11, 15)])}.items():
            z.writestr(f"assets/minecraft/textures/block/{n}.png", mods.png(i))
    return OUT / "winter-pack.zip"


def skin():
    """Your own player skin: take one of the game's and paint on it. The front of the body is at x 20-27, y 20-31; of the head at x 8-15, y 8-15."""
    img = Image.open(next((assets_dir() / "textures/entity/player/wide").glob("steve.png"))).convert("RGBA")
    d = ImageDraw.Draw(img)
    d.rectangle((16, 20, 39, 31), fill="#B02E26"), d.rectangle((20, 23, 27, 25), fill="white"), d.rectangle((23, 20, 24, 28), fill="#F9D030")
    img.save(OUT / "coach.png")
    return OUT / "coach.png"


def poster():
    img = Image.new("RGB", (160, 120), "#FFF6DC")
    d = ImageDraw.Draw(img)
    d.rectangle((6, 6, 153, 113), outline="#B02E26", width=5), d.text((26, 22), "NO\nJUMPING", fill="#B02E26", font_size=26)
    img.save(OUT / "poster.png")
    return OUT / "poster.png"


def modded_world():
    """A small world with blocks of a mod in it, as a modded save has them."""
    land = Land.flat(0, 0, 48, 48)

    def put(x, z, name, h=0):
        land.b[64 + h - land.y0, z - land.z0, x - land.x0] = land.id(state(name) if ":" not in name else {"Name": name.partition("[")[0], **({"Properties": dict([name[:-1].partition("[")[2].split("=")])} if "[" in name else {})})
    for x in range(18, 31):
        put(x, 18, "bricks"), put(x, 18, "bricks", 1), put(x, 18, "school:marble", 2)
    for x in range(20, 29, 2):
        put(x, 19, "school:locker[facing=south]")
    put(24, 23, "school:globe"), put(18, 22, "school:hedge"), put(30, 22, "school:hedge")
    return land


def main():
    p = Project("Feature reel 3", 1920, 1080, 24)
    cam, jar = p.camera(), mod_jar()

    def stage(n, title):
        x = n * 600
        p.text(title, face_camera=True).at(x, 0, 64, sca_x=.8, sca_y=.8, sca_z=.8)
        cam.look(n * 10, (x, 130, 48), (x, 0, 24)).look(n * 10 + 9, (x, 130, 48), (x, 0, 24), "instant")
        return x
    x = stage(0, "p.mod_block: blocks out of a mod")
    for i, (n, s) in enumerate((("globe", {}), ("locker", {"facing": "south"}), ("locker", {"facing": "east"}), ("hedge", {}))):
        p.mod_block(jar, "school:" + n, (x / B - 4 + i * 2, 0, 0), **s)
    x = stage(1, "p.model: a mob out of a mod, and it can act")
    for i in range(3):
        o = p.model((jar, "assets/school/geo/owl.geo.json"), "assets/school/textures/entity/owl.png", f"owl {i}").at(x - 40 + i * 40, 0, 0, rot_z=(-30, 0, 30)[i])
        if i == 1:
            o["wing_r"].key(10, rot_y=100), o["wing_l"].key(10, rot_y=-100), o["head"].key(10, rot_y=20)
        if i == 2:
            o["head"].key(10, rot_z=120)
    x = stage(2, "image=: a poster; font=: your own letters")
    p.block("planks", (x / B - 4, -1, 0), (8, 1, 3), variant="spruce")
    p.shape("surface", image=poster()).at(x - 26, .4, 26, sca_x=2.4, sca_z=1.8)
    font = Path("C:/Windows/Fonts/comic.ttf")
    p.text("Your font", font=font if font.is_file() else None).at(x + 26, 1, 20)
    x = stage(3, "skin=: your own skin")
    p.char("human", skin=skin()).at(x - 16, 0, 0, rot_z=25)
    p.char("human").at(x + 16, 0, 0, rot_z=-25)
    x = stage(4, "p.world: a world with mod blocks")
    land = modded_world()
    print("Mine-imator does not know:", mods.unknown(land))
    print("swapped:", land.swap(**{"school:marble": "quartz_block"}))
    land.save(OUT / "land/region")
    w = p.folder("modded").at(0, 0, 0)
    p.world(OUT / "land/region", (4, 60, 4), (44, 70, 44), origin=(24, 64, 21), parent=w)
    print("left out:", p.mod_blocks(jar, land, origin=(24, 64, 21), parent=w) or "nothing")
    w.key(0, pos_x=x)
    x = stage(5, ".schem, .litematic and .mimodel")
    _, schem, litematic = buildings.write(buildings.house(), OUT)
    p.scenery(schem).at(x - 90, -170, 0), p.scenery(litematic).at(x + 90, -170, 0, rot_z=30)
    for name, (data, _) in p.files.items():  # the owl as Mine-imator has it: a model of one's own
        if name.startswith("owl"):
            (OUT / name).write_bytes(data)
    p.model(next(OUT.glob("owl*.mimodel"))).at(x, 0, 0, rot_z=20)["head"].key(0, rot_z=40)
    cam.key(60)
    p.save()

    q = Project("Feature reel 3 pack", 1920, 1080, 24)
    q.block("grass_block", (-6, -6, -1), (12, 12, 1)), q.block("planks", (-3, -3, 0), (6, 1, 3)), q.char("pig").at(0, 10, 0, rot_z=30)
    q.camera().look(0, (0, 150, 70), (0, 0, 20)).key(5)
    q.pack(texture_pack())
    q.save()


main()
