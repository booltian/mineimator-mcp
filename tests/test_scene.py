"""Everything that can be checked without starting Mine-imator (it does have to be installed). python tests/test_scene.py"""
import json
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

import buildings
from mineimator.background import find_button
from mineimator import mods
from mineimator import FEELINGS, STYLES, Face, PaintedFace, Project, hop, look
from mineimator import check, server
from mineimator.faces import EYES, head_of
from mineimator.scene import assets
from mineimator.structures import check as check_structures
from mineimator.world_map import Land


def test_scene():
    p = Project("selfcheck")
    c = p.char("human").at(1, 2, 3).key(10, pos_x=5)
    assert c.d["keyframes"]["10"]["POS_Z"] == 3, "keys must carry values forward"
    assert c["head"].d["parent"] == c["body"].id
    b = p.block("wool", (0, 0, 0), (3, 2, 1), color="red")
    assert p.data["templates"][-1]["block"]["repeat"] == [3, 1, 2] and b.last["POS_X"] == 24
    assert look((0, 0, 0), (0, 10, 0))["rot_z"] == 0
    cam = p.camera().look(0, (0, 0, 0), (1, -10, 0)).look(9, (0, 0, 0), (-1, -10, 0))
    assert abs(cam.last["ROT_Z"] - 185.71) < .01, "camera must not spin the long way round"
    assert hop((0, 0, 0), (0, 10, 0), 8)(0.5)["pos_z"] == 8
    p.scenery("Hamlet"), p.path([(0, 0, 0), (9, 0, 0)])
    assert p.data["templates"][-1]["scenery"] == p.data["resources"][-1]["id"]
    p.particles("grass_explosion")
    assert p.data["templates"][-1]["particles"]["types"][-1]["temp"] == p.data["templates"][-2]["id"]
    assert p.sky().key(0, bg_fog_object_color="#38ACF5").last["BG_FOG_OBJECT_COLOR"] == 0xF5AC38
    f = Face(c, "#AA7755").pose(5, lids=1, brow=20)
    assert f.o["left", "brow"].last["ROT_Y"] == 20 == -f.o["right", "brow"].last["ROT_Y"]
    for bad in (lambda: p.scenery("nope"), lambda: p.block("fence", nope=1), lambda: c.key(3), lambda: c.key(20, "wobble"),
                lambda: c.key(20, bg_fog_color_custom=True)):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("bad input was accepted")
    for m in assets()["characters"]:
        assert p.char(m["name"]).parts, m["name"]


def test_painted_faces():
    p = Project("selfcheck faces")
    for style in STYLES:  # every feeling is a picture of its own; the screen shows no tears
        f = PaintedFace(p.char("human"), style)
        assert len({f.paint(v).tobytes() for v in FEELINGS.values()}) >= len(FEELINGS) - 2, style
    z = PaintedFace(p.char("zombie"), "cartoon")
    face = lambda **v: np.array(z.paint({**FEELINGS["neutral"], **v}).convert("RGBA")).astype(int)
    assert np.abs(face(left=0) - face())[:, 240:].any() and not np.abs(face(left=0) - face())[:, :240].any(), "its own left eye is on screen right"
    assert set(np.unique(face(lift=2)[..., 3])) == {0, 255}, "half see-through edges show the sky"
    z.pose(10, "scared").blink(20)
    end = z.say(30, "Boom, papa!")
    keys = {int(k): v["TEXTURE_OBJ"] for k, v in z.card.d["keyframes"].items()}
    assert z.card.d["parent"] == z.mob["head"].d["id"] and end > 40 and len(set(keys.values())) > 8 and keys[14] == keys[end], "after talking the feeling is back"
    made = len(p.files)
    z.pose(end + 10, "scared", over=0)
    assert len(p.files) == made, "a face that was there is not painted again"
    for bad in (lambda: z.pose(5, "happy"), lambda: z.pose(200, "hapy"), lambda: z.pose(200, smil=1), lambda: PaintedFace(p.char("human"), "oil"), lambda: PaintedFace(p.char("cod")), lambda: PaintedFace(p.char("human"), nose=2)):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("bad input was accepted")
    for mob in "cat villager warden slime axolotl chicken".split():
        PaintedFace(p.char(mob), "anime").pose(4, "laugh")


def test_own_faces():
    p = Project("selfcheck mobs", tempo=24)
    face = lambda name, **state: PaintedFace(p.char(name, **state))
    looks = {n: v for n, v in EYES.items() if n != "pillager"}
    assert len({repr(sorted(v.items(), key=str)) for v in looks.values()}) == len(looks), "every mob has eyes of its own"
    cow = face("cow")
    talking = {**FEELINGS["neutral"], "open": 1, "smile": 1}
    assert cow._picture(talking) == cow._picture(FEELINGS["neutral"]), "no painted mouth beside a snout"
    end = cow.voice(10, "minecraft:mob/cow/say1")
    jaw = {int(k): v.get("ROT_X", 0) for k, v in cow.jaw.d["keyframes"].items()}
    assert max(jaw.values()) > 5 and jaw[end] == 0 and end > 20, "the jaw follows the sound and shuts"
    assert len(face("spider").eyes) == 8 and len(face("spider").fangs) == 2
    assert not face("warden").eyes and len(face("warden").feelers) == 2
    turtle = face("turtle")
    assert len(turtle.cards) == 2 and all(c.tag for c in turtle.cards), "a turtle has its eyes on the sides"
    ghast = face("ghast")
    red = lambda feeling: (np.array(ghast.paint(FEELINGS[feeling]).convert("RGB")).astype(int) @ [1, -1, 0] > 120).any()
    assert red("furious") and not red("neutral") and not red("happy"), "a ghast opens its eyes only in anger and fear"
    panda = head_of(p.char("panda"))
    assert panda.y == 5 and panda.noses, "the face sits on the head, not in front of it"
    for bad in ("goat", "frog", "snow_golem"):
        try:
            face(bad)
        except ValueError:
            continue
        raise AssertionError(f"{bad} has no place for a face")
    face("snow_golem", pumpkin="false")


def film(mistakes):
    p = Project("checked", 1920, 1080, 24)
    z, c = p.char("zombie").at(0, 0, 0), p.char("creeper").at(5000, 5000, 0)
    z["head"].key(0)
    if not mistakes:
        z["head"].key(90)
    z["head"].key(100, rot_z=80)
    if mistakes:
        c["head"].key(0).key(300)
    cam = p.camera().look(0, (0, 100, 30), (0, 0, 16)).look(49, (0, 90, 30), (0, 0, 16), "instant")
    if mistakes:
        cam.look(50, (0, 0, 20), (0, -50, 20)).look(80, (0, 0, 20), (0, -50, 20), "instant")
        cam.look(81, (900, 900, 30), (2000, 2000, 30))
    else:
        cam.look(50, (5000, 5100, 30), (5000, 5000, 16))
    cam.key(100)
    for v in (.9, .9 if mistakes else .3):
        t = p.sound(__file__, 20, v)
    return check.project(p.data)


def test_depth():
    p = Project("selfcheck")
    assert p.char("slime")["body"].d["depth"] == 1 and "depth" not in p.char("zombie")["head"].d


def test_save_button():
    """Found in the box, not in a green slime behind it or without it."""
    green, rng = np.array([139., 255, 109]), np.random.default_rng(1)
    view = np.where(rng.random((700, 120, 1)) < .8, green, 90.)  # as green as a slime gets
    assert find_button(view, green) is None
    view[300:600] = 60
    view[445:471, 22:100] = green
    x, y = find_button(view, green)
    assert abs(x - 1080) < 3 and abs(y - 707) < 3, (x, y)


def test_check():
    shots, problems = film(False)
    assert shots == [(0, 49, ["zombie"]), (50, 100, ["creeper"])] and not problems, (shots, problems)
    shots, problems = film(True)
    text = "\n".join(problems)
    for word in ("head drifts", "sounds together", "camera is inside zombie", "no mob in the middle", "runs on to frame 300"):
        assert word in text, (word, text)


def test_switched_on_at_a_cut():
    for on, before, told in ((10, 900, True), (8, 900, False), (10, 0, False)):  # the camera before the cut looked elsewhere; switched on in time; it looked there already
        p = Project("selfcheck")
        p.char("creeper").at(0, 0, 0, visible=False, ease="instant").key(on, "instant", visible=True).key(20)
        p.camera().look(0, (before, 100, 20), (before, 0, 20)).look(9, (before, 100, 20), (before, 0, 20), "instant").look(10, (50, 100, 20), (0, 0, 20)).key(20)
        assert any("switched on" in x for x in check.project(p.data)[1]) == told, (on, before)


def test_block_size():
    """Mine-imator drops the part of a size behind the point."""
    p = Project("selfcheck")
    o = p.block("planks", (5.6, 0, 1), (6.2, 1, 4.6))
    assert p.data["templates"][-1]["block"]["repeat"] == [7, 5, 1] and abs(o.last["SCA_X"] * 7 - 6.2) < .01 and abs(o.last["SCA_Z"] * 5 - 4.6) < .01 and "SCA_Y" not in o.last
    assert not any(k.startswith("SCA") for k in p.block("planks", (0, 0, 0), (2, 1, 3)).last)


def test_slim_skin():
    with tempfile.TemporaryDirectory() as folder:
        for kind in ("wide", "slim"):
            img = Image.new("RGBA", (64, 64), "red")
            if kind == "slim":
                img.paste((0, 0, 0, 0), (54, 20, 56, 32))
            img.save(Path(folder) / f"{kind}.png")
            p = Project("selfcheck")
            p.char("human", skin=str(Path(folder) / f"{kind}.png"))
            assert next(t for t in p.data["templates"] if t["type"] == "char")["model"]["state"]["type"] == kind


def test_game_sounds():
    """Minecraft keeps its sounds under coded names, listed in an index per version."""
    from mineimator import config
    with tempfile.TemporaryDirectory() as folder, mock.patch.object(Path, "home", lambda: Path(folder)):
        config.game_sounds.cache_clear()
        try:
            home = Path(folder) / "AppData/Roaming/.minecraft/assets"
            for n, (index, data) in enumerate((("30", b"old"), ("34", b"new"))):
                code = f"{n}{n}abc"
                (home / "objects" / code[:2]).mkdir(parents=True), (home / "indexes").mkdir(exist_ok=True)
                (home / "objects" / code[:2] / code).write_bytes(data)
                f = home / f"indexes/{index}.json"
                f.write_text(json.dumps({"objects": {"minecraft/sounds/mob/villager/no1.ogg": {"hash": code}, "minecraft/lang/de_de.json": {"hash": code}}}))
                os.utime(f, (n, n))
            p = Project("selfcheck")
            for frame in (0, 10):
                p.sound("minecraft:mob/villager/no1", frame)
            assert p.files["mc_mob_villager_no1.ogg"][0] == b"new" and sum(r["type"] == "sound" for r in p.data["resources"]) == 1
            assert "1 of 1: mob/villager/no1" in server.catalog("sound", "villager")
            try:
                p.sound("minecraft:mob/villager/nope")
                raise AssertionError("a wrong name must be refused")
            except ValueError as e:
                assert "mob/villager/no1" in str(e)
        finally:
            config.game_sounds.cache_clear()


def test_long_sounds():
    """A sound of 5 s is reported; a piece of it is short and quiet at both ends."""
    with tempfile.TemporaryDirectory() as folder:
        song = Path(folder) / "mc_song.wav"
        with wave.open(str(song), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(8000)
            w.writeframes((np.sin(np.arange(40000) / 3) * 20000).astype("<i2").tobytes())
        for cut, told in (({}, True), ({"start": 1, "length": 1.5}, False)):
            p = Project("selfcheck")
            p.camera().look(0, (0, 100, 20), (0, 0, 20)).key(200)
            p.sound(song, 10, **cut)
            file = Path(p.save(Path(folder) / str(told)))
            said = check.ringing(file.parent, p.data, [(0, 40), (41, 200)])
            assert bool(said) == told and (not told or "5.0 s, until frame 160, over 1 cut" in said[0]), said
        piece = next(file.parent.glob("*.ogg"))
        assert abs(check.seconds(piece) - 1.5) < .05
        try:
            p.sound(song, 0, length=.1)
            raise AssertionError("too short to fade must be refused")
        except ValueError as e:
            assert "too short" in str(e)


def test_walls():
    """Steve half in a step, once as a block and once in a turned world; beside it he is fine."""
    with tempfile.TemporaryDirectory() as folder:
        land = Land.blank(-8, -8, 8, 8)
        land.b[64 - land.y0, 3 - land.z0, 4 - land.x0] = land.id({"Name": "minecraft:oak_planks"})  # x 4 to 5, z 3 to 4
        land.b[64 - land.y0, 0 - land.z0, 0 - land.x0] = land.id({"Name": "minecraft:poppy"})
        land.save(Path(folder))
        for turn, at in ((0, (4.5, 3.5)), (90, (3.5, -4.5)), (-90, (-3.5, 4.5)), (None, (4.5, 3.5))):
            for away, found in ((0, 1), (1.5, 0)):
                p = Project("walls")
                if turn is None:
                    p.block("planks", (4, 3, 0))
                else:
                    p.world(Path(folder), (-8, 63, -8), (8, 70, 8), (0, 64, 0), turn=turn)
                p.char("human", "Steve").at((at[0] + away) * 16, at[1] * 16, 0), p.char("human", "Alex").at(8, 8, 0)
                p.camera().look(0, (0, 200, 30), (0, 0, 16)).key(10)
                got = [x for x in check.project(p.data)[1] if "stands in" in x]
                assert len(got) == found and all("Steve stands in" in x and "planks" in x for x in got), (turn, away, got)


def test_land():
    land = Land.flat(0, 0, 32, 32, 70)
    assert (land.ground() == 70).all() and land.level((16, 16), (4, 4)) == 70


def test_buildings():
    made = buildings.house()
    names = lambda land: np.array([s["Name"] + str(sorted(s.get("Properties", {}).items())) for s in land.states])[land.b]
    with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, MINEIMATOR_WORK=folder):
        for f in buildings.write(made, Path(folder)):
            assert (names(Land.file(f)) == names(made)).all(), f"{f.name} came back different"
            assert len(Project("selfcheck").scenery(f).p.data["resources"]) == 1, "a building goes in as a small world"


def test_mods():
    land = Land.flat(0, 0, 16, 16)
    land.b[70, 3, 3] = land.id({"Name": "somemod:marble"})
    assert mods.unknown(land) == {"somemod:marble": 1}
    land.swap(**{"somemod:marble": "quartz_block"})
    assert not mods.unknown(land) and land.states[land.b[70, 3, 3]]["Name"] == "minecraft:quartz_block"
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        Image.new("RGBA", (16, 16), "red").save(folder / "red.png")
        (folder / "box.json").write_text(json.dumps({"textures": {"a": "block/red"}, "elements": [{"from": [0, 0, 0], "to": [8, 8, 8], "faces": {"up": {"uv": [0, 0, 16, 16], "texture": "#a"}}}]}))
        geo = {"format_version": "1.12.0", "minecraft:geometry": [{"description": {"identifier": "geometry.x", "texture_width": 16, "texture_height": 16}, "bones": [
            {"name": "body", "pivot": [0, 0, 0], "cubes": [{"origin": [-2, 0, -2], "size": [4, 4, 4], "uv": [0, 0]}]}, {"name": "head", "parent": "body", "pivot": [0, 4, 0], "cubes": [{"origin": [-2, 4, -2], "size": [4, 4, 4], "uv": [0, 8]}]}]}]}
        (folder / "x.geo.json").write_text(json.dumps(geo))
        p = Project("selfcheck")
        p.model(folder / "box.json")
        m = p.model(folder / "x.geo.json", texture=folder / "red.png")
        assert m["head"].d["parent"] == m["body"].id
        model = next(json.loads(v[0]) for k, v in p.files.items() if k.endswith(".mimodel"))
        for k, v in p.files.items():  # the converted one, saved by hand, opens as a .mimodel of one's own
            (folder / k).write_bytes(v[0])
        q = Project("selfcheck 2")
        assert "head" in q.model(folder / next(k for k in p.files if k.endswith(".mimodel"))).parts and model["name"]
        try:
            (folder / "lost.json").write_text(json.dumps({"textures": {"a": "block/blue"}, "elements": []}))
            Project("selfcheck 3").model(folder / "lost.json")
            raise AssertionError("a missing picture must be told")
        except (ValueError, FileNotFoundError) as e:
            assert "blue" in str(e)


def test_server():
    assert "Posing" in server.guide() and "rot_x=-90" in server.guide("posing")
    assert "arms" in server.catalog("mob", "villager") and "Hamlet" in server.catalog("scenery")
    ask = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, {"jsonrpc": "2.0", "method": "notifications/initialized"},
           {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 3, "method": "nope"}]
    r = subprocess.run([sys.executable, "-m", "mineimator.server"], input="\n".join([*map(json.dumps, ask), "not json"]) + "\n", capture_output=True, text=True, timeout=30)
    got = [json.loads(line) for line in r.stdout.splitlines()]
    assert [g.get("id") for g in got] == [1, 2, 3, None] and "error" in got[2] and got[3]["error"]["code"] == -32700, r.stdout + r.stderr
    assert {t["name"] for t in got[1]["result"]["tools"]} == {"doctor", "guide", "catalog", "projects", "build", "check", "preview", "render", "status", "stop"}


if __name__ == "__main__":
    for f in (test_scene, test_painted_faces, test_depth, test_save_button, test_check, test_switched_on_at_a_cut, test_block_size, test_slim_skin, test_game_sounds, test_long_sounds, test_walls, test_land, test_buildings, test_mods, test_server, check_structures):
        f()
    print("ok")
