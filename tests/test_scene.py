"""Everything that can be checked without starting Mine-imator (it does have to be installed). python tests/test_scene.py"""
import json
import subprocess
import sys

from mineimator import Face, Project, hop, look
from mineimator import check, server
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


def film(mistakes):
    p = Project("checked", 1920, 1080, 24)
    z, c = p.char("zombie").at(0, 0, 0), p.char("creeper").at(5000, 5000, 0)
    z["head"].key(0)
    if not mistakes:
        z["head"].key(90)
    z["head"].key(100, rot_z=80)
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


def test_check():
    shots, problems = film(False)
    assert shots == [(0, 49, ["zombie"]), (50, 100, ["creeper"])] and not problems, (shots, problems)
    shots, problems = film(True)
    text = "\n".join(problems)
    for word in ("head drifts", "sounds together", "camera is inside zombie", "no mob in the middle"):
        assert word in text, (word, text)


def test_land():
    land = Land.flat(0, 0, 32, 32, 70)
    assert (land.ground() == 70).all() and land.level((16, 16), (4, 4)) == 70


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
    for f in (test_scene, test_check, test_land, test_server, check_structures):
        f()
    print("ok")
