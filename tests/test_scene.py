"""Everything that can be checked without starting Mine-imator (it does have to be installed, and Minecraft Java too). python tests/test_scene.py"""
import gzip
import io
import itertools
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import wave
import zipfile
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image, ImageFilter

import buildings
from mineimator.background import find_button, glimpse
from mineimator import glow, mesh, mods, scene
from mineimator.config import assets_dir
from mineimator import __version__, FEELINGS, HANDS, MOVES, POSES, STYLES, Stiff, climb, WEAR, Face, Hands, PaintedFace, Project, Wear, act, held, hop, look, place, run, walk, wield
from mineimator import check, server
from mineimator.check import _turn as scene_turn
from mineimator.check import keys, value
from mineimator.faces import EYES, head_of
from mineimator.joints import LONG
from mineimator.limbs import SHAPES, _arms, body_of, dress, last_frame
from mineimator.ride import ACTION, GAITS, GAME, MOUNT, QUICK, SEATS, STIFF, Rider, _gait, beside, cycle, jump, pace, ride, takes
from mineimator.scene import assets
from mineimator.structures import check as check_structures
from mineimator.wear import places, stand, track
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
    block = PaintedFace(p.char("human"), "block").pose(10, "angry")
    (_, right), (_, left) = block.bars
    assert left.last["ROT_Y"] == 26 == -right.last["ROT_Y"] and left.last["POS_X"] > 1.5 and block.card.last["TEXTURE_OBJ"], "raised brows lean with the feeling"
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
    assert cow._pictures(talking) == cow._pictures(FEELINGS["neutral"]), "no painted mouth beside a snout"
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


def test_mouths():
    p = Project("selfcheck mouths", tempo=24)
    inside = lambda f, **v: np.argwhere(np.abs(np.array(f.paint({**FEELINGS["neutral"], **v}).convert("RGB")).astype(int) - [int(f.style["inside"][i:i + 2], 16) for i in (1, 3, 5)]).sum(2) < 12)
    for mob in ("villager", "witch", "illager", "iron_golem"):
        for jaw in (False, True)[:1 + (mob != "iron_golem")]:
            f = PaintedFace(p.char(mob), jaw=jaw)
            nose = max(n[3] for n in head_of(f.mob).noses)
            for mood in (dict(open=1), dict(open=1, smile=1), dict(open=1, smile=-1)):
                top = f.h + f.rim - inside(f, **mood)[:, 0].min() / 20  # a picture has 20 points per pixel of the head
                assert top <= nose, f"the mouth of a {mob} is at {top}, above its nose"
    size = lambda mob: np.ptp(inside(PaintedFace(p.char(mob)), open=1, teeth="", tongue=0), axis=0)
    assert (np.abs(size("skeleton") / size("human") - 1) < .2).all(), "a skeleton's mouth is no bigger than anybody else's"
    for mob in ("human", "zombie", "skeleton", "villager"):
        f = PaintedFace(p.char(mob), depth=True)
        for mood in ("shocked", "surprised", "scared", "furious", "evil", "excited"):
            st = {**FEELINGS["neutral"], **FEELINGS[mood]}
            holes = np.array(f.paint(st, {}))[:, :, 3] == 0
            across = holes[f.rim * 20 + 8:-(f.rim * 20 + 8), holes.shape[1] // 2 + 13 * 2]  # a line down through the inner part of an eye and the side of the mouth
            assert across.any() and np.abs(np.diff(across.astype(int))).sum() == 4 or st["wide"] < .6, f"a {mob}, {mood}: some face between the eye and the mouth"
    talk = {f"talking {o}": {**FEELINGS["shocked"], "open": o, "wide": wide, "teeth": teeth} for o, wide, teeth in ((.4, 1.3, "top"), (.8, 1.05, "top"), (.25, 1.05, "clench"))}
    talk |= {"smiling between two sounds": {**FEELINGS["excited"], "open": 0, "wide": .85, "teeth": ""}, "bored and loud": {**FEELINGS["bored"], "open": 1, "wide": 1, "teeth": "top"}}
    for mob, style, jaw in (("human", "horror", False), ("human", "comic", False), ("human", "comic", True), ("human", "pixel", False), ("human", "block", False), ("human", "screen", False), ("zombie", "own", False), ("villager", "comic", False), ("strider", "own", False)):
        f = PaintedFace(p.char(mob), style, jaw=jaw)
        f.style.update(glow="", marks="")
        eyes, mouth = f.eyes, f._mouth
        picture = lambda st: np.array(f.paint(st)).astype(int)
        for mood, st in {**FEELINGS, **talk}.items():
            st = {**st, **dict.fromkeys(("tear", "blush", "sweat", "vein", "shade"), 0)}
            if st["open"] < .07 and mood in FEELINGS:
                continue
            whole, f._mouth = picture(st), lambda *a: None
            shut, f.eyes = picture(st), []
            blank, f.eyes, f._mouth = picture(st), eyes, mouth
            eye, lips = (np.abs(a - b).max(2) > 30 for a, b in ((shut, blank), (whole, shut)))  # as drawn, with outlines, lashes and lips
            near = np.array(Image.fromarray(eye).convert("L").filter(ImageFilter.MaxFilter(5))) > 0
            assert (lips.any() or st["open"] < .07) and not (near & lips).any(), f"a {mob} in the style {style}, {mood}: skin between the eyes and the mouth"
    calm, chin = PaintedFace(p.char("human")), PaintedFace(p.char("human"), jaw=True)
    assert len(inside(chin, open=1)) > 1.5 * len(inside(calm, open=1)), "with a chin that moves the mouth opens wider"
    end = chin.say(10, "oh no")
    down = {int(k): v["POS_Z"] for k, v in chin.chin.d["keyframes"].items()}
    assert min(down.values()) < -.5 and down[end] == 0, "the chin goes down and comes back"
    for variant in ("drowned", "drowned_baby"):
        z = p.char("zombie", variant=variant)
        assert PaintedFace(z).card.d["keyframes"]["0"]["POS_Y"] > max(3, head_of(z).d / 2) + .2, "the face lies on top of a drowned's outer skin"
    for bad in (lambda: PaintedFace(p.char("cow"), jaw=True), lambda: PaintedFace(p.char("human"), "screen", jaw=True)):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("there is no jaw for this")


def test_deep_face():
    """A face with depth: holes for the eyes and the mouth, something behind each, lids that come down, and an open head."""
    p = Project("selfcheck depth", tempo=24)
    f = PaintedFace(p.char("human"), "block", depth=True)
    see = lambda img: np.array(img.getchannel("A")) > 0
    whole = see(f.paint(FEELINGS["neutral"], {}))
    for feeling, eyes, mouth in (("shocked", True, True), ("neutral", True, False), ("laugh", False, True)):
        front = see(f.paint(FEELINGS[feeling], behind := {}))
        assert front.shape == whole.shape and set(behind) == {"eyes", "teeth", "mouth"}
        middle, eye = front.shape[1] // 2, front.shape[1] // 2 + 2 * 40  # 40 points per pixel of the head
        assert (~front[224:268, eye]).all() == eyes and (~front[80:-80, middle]).any() == mouth, f"{feeling}: holes where something is open, and only there"
        back = np.logical_or.reduce([see(b) for b in behind.values()])
        assert (back | front)[92:-84, 92:-92].all(), f"{feeling}: nobody looks through the head"
    height = lambda: [upper.last["SCA_Z"] for _, upper, _ in f.lids]
    wide = height()
    f.pose(10, "bored")
    assert min(height()) > 2 * max(wide) and f.lids[0][1].last["VISIBLE"], "heavy lids hang down"
    f.pose(20, "laugh")
    assert not f.lids[0][1].last["VISIBLE"], "drawn eyes have no lids"
    skin = next(r["filename"] for r in p.data["resources"] if r["id"] == f.mob["head"].last["TEXTURE_OBJ"])
    head = np.array(Image.open(io.BytesIO(p.files[skin][0])).convert("RGBA"))[..., 3]
    k = head.shape[1] // 64
    assert not head[9 * k:15 * k, 9 * k:15 * k].any() and head[8 * k:16 * k, :8 * k].all() and head[8 * k, 8 * k:16 * k].all(), "the head is open in front and nowhere else, and keeps a rim"
    pig = PaintedFace(p.char("piglin"), "block", depth=True)
    front = see(pig.paint(FEELINGS["shocked"], behind := {}))
    assert pig.jaw and not front.all() and np.logical_or.reduce([front, *map(see, behind.values())])[92:-84, 92:-92].all(), "a piglin has holes for its eyes with something behind them, and keeps the jaw under its snout"
    for mob in ("zombie", "villager", "human", "piglin"):
        style = PaintedFace(p.char(mob), depth=True).style
        assert style["round"] == 0 and style["slot"] == "block", f"{mob}: square eyes in square holes"
    assert PaintedFace(p.char("zombie")).style["round"] == 1, "without depth they stay round"
    for bad in (lambda: PaintedFace(p.char("cow"), depth=True), lambda: PaintedFace(p.char("human"), "screen", depth=True), lambda: PaintedFace(p.char("human"), jaw=True, depth=True)):
        try:
            bad()
        except ValueError as e:
            assert "depth" in str(e), e
        else:
            raise AssertionError("depth is only for people and piglins, and not together with a jaw")


def test_hands():
    p = Project("selfcheck hands", tempo=24)
    count = lambda h: sum(n.startswith("finger") for n in h.hands["right"].parts)
    assert [count(Hands(p.char("human"), *n)) for n in ((), (3,), (1,))] == [4, 3, 1], "four fingers unless told otherwise"
    steve = p.char("human")
    h = Hands(steve)
    for i, pose in enumerate(HANDS):
        h.pose(10 * i, pose)
    bare = next(r for r in p.data["resources"] if r["id"] == steve["left_arm"].last["TEXTURE_OBJ"])
    assert bare["type"] == "skin", "any other type is ignored on a body part, and the arm's end covers the fingers"
    keys = h.hands["left"]["finger1"].d["keyframes"]
    assert all(keys[str(10 * i + 4)]["TRANSITION"] == "instant" for i in range(1, len(HANDS))), "a hand keeps its pose until the next one"
    h.hold("right", sword := p.item("diamond_sword"))
    grip = next(t for t in p.data["timelines"] if t["id"] == sword.d["parent"])
    assert grip["parent"] == h["right"].id and h.now["right"][:4] == ((90, 90),) * 4 != h.now["left"][:4], "it is in the hand, and the hand is shut"

    def colors(mob, part, **state):
        """Of the picture of one hand: how bright its points are."""
        o = Hands(p.char(mob, **state)).hands["left"]
        temp = next(t for t in p.data["templates"] if t["id"] == o.d["temp"])
        name = next(r["filename"] for r in p.data["resources"] if r["id"] == temp["model"])
        model = json.loads(p.files[name][0])
        img = np.array(Image.open(io.BytesIO(p.files[model["texture"]][0])).convert("RGBA")).astype(int)
        todo, found = [*model["parts"]], None
        while todo:
            q = todo.pop()
            found, todo = q if q["name"] == part else found, todo + q["parts"]
        (u, v), (w, high, _) = found["shapes"][0]["uv"], np.subtract(found["shapes"][0]["to"], found["shapes"][0]["from"])
        k = img.shape[1] // model["texture_size"][0]
        return img[int(v * k) + 1:int((v + high) * k) - 1, int(u * k) + 1:int((u + w) * k) - 1]
    for mob in ("zombie", "skeleton"):
        left = colors(mob, "finger2")
        assert left[..., 3].min() == 255 and left[..., :3].mean() > 60, f"the left hand of a {mob} has its colors, though both arms share a picture"
    assert colors("piglin", "pad")[..., :3].max() < 110, "what fills a piglin's fist is black like its fingers"
    assert h.shape is SHAPES["block"] and all(s["palm"][0][0] > 3.9 for s in SHAPES.values()), "every hand is as thick as the arm, never a thin one stuck on it"

    def reach(mob, style):
        """How far a right hand goes to both sides, and down."""
        o = Hands(mob, style=style).hands["right"]
        temp = next(t for t in p.data["templates"] if t["id"] == o.d["temp"])
        todo, spots = [(q, np.zeros(3)) for q in json.loads(p.files[next(r["filename"] for r in p.data["resources"] if r["id"] == temp["model"])][0])["parts"]], []
        while todo:
            q, at = todo.pop()
            at = at + q["position"]
            spots += [at + s[end] for s in q["shapes"] for end in ("from", "to")] if q["name"] != "cap" else []
            todo += [(r, at) for r in q["parts"]]
        return np.min(spots, 0), np.max(spots, 0)
    for style in SHAPES:
        alex = p.char("human", variant="alex", type="slim")
        arm = _arms(alex)["right"][1][0]
        (low, high), (low4, _) = reach(alex, style), reach(p.char("human"), style)
        assert arm.size[0] == 3 and arm.low[0] - .1 < low[0] and high[0] < arm.high[0] + .1, f"{style}: alex's arm is 3 wide, and her hand does not stick out of it: {low[0]:.2f} to {high[0]:.2f}"
        assert low4[1] + .4 < low[1], f"{style}: and her fingers are shorter than steve's"
    shape = SHAPES["block"]
    assert shape["gap"] == 0 and shape["finger"][0] + shape["finger"][1] + shape["thumb"][0] == 4 and shape["palm"][1][2] + shape["finger"][0] == 3, "shut, it is as wide, thick and long as the end of the arm"
    shut = Hands(p.char("human")).pose(0, "fist", over=0).hands["right"]
    assert abs(shut["finger1"].last["BEND_ANGLE_Y"]) == 90 and shut["tip1"].last["BEND_ANGLE_Y"], "the joints bend, they are not boxes that turn"
    assert (np.ptp(colors("piglin", "finger2")[..., :3], 2) < 45).all(), "a piglin has hooves: no pink in its fingers"
    for bad in (*(lambda m=m: Hands(p.char(m)) for m in ("cow", "villager", "ender_dragon", "slime")), lambda: Hands(steve, 7), lambda: Hands(steve, style="long"), lambda: h.pose(500, "wave")):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError("bad input was accepted")


def test_stiff():
    """The straight arm points at a thing that hangs on a moving head, while its own body moves; before and after, the own keys are as they were."""
    from mineimator.check import keys
    from mineimator.wear import places, stand
    p = Project("selfcheck stiff", tempo=24)
    a, b = p.char("human").at(3, 0, 0, rot_z=20), p.char("human").at(0, 16, 0, rot_z=180)
    spot = p.folder("spot", b["head"]).at(0, 4, 4)
    act(a, 30, "slam"), act(b, 34, "dodge")
    a["right_arm"].key(90, rot_x=-20, bend_angle_x=40, rgb_add="#200000").key(100, rot_x=0, bend_angle_x=0)
    before = keys(a["right_arm"].d)
    arm = Stiff(a, "right_arm", spot, 10, 48)
    p.save(Path(tempfile.mkdtemp()))
    n, after = 101, keys(a["right_arm"].d)
    where, goal = places(a, n)[0], stand(p, spot.d, n)[1]
    (turn, joint), (low, _) = where["right_arm"], where["right_arm'"]
    for f in (16, 24, 30, 36, 48):
        way = goal[f] - joint[f]
        assert -turn[f][:, 2] @ way / np.linalg.norm(way) > .9999, f"not on it at {f}"
        assert np.allclose(turn[f], low[f], atol=1e-3), f"bent at {f}"
    assert [k for k in after if k[0] >= 90] == [k for k in before if k[0] >= 90] and [k for k in after if k[0] < 1] == [k for k in before if k[0] < 1]
    assert abs(arm.miss[30] - (np.linalg.norm(goal[30] - joint[30]) - 10)) < 3, "about an arm's length is taken off"
    try:
        Stiff(b, "left_arm", spot, 9, 3)
    except ValueError:
        pass
    else:
        raise AssertionError("letting go before it starts was accepted")


def test_press():
    """A flat hand on a face: nothing of it goes in at an arm's length, the measure sees it when it does, and no thumb or palm sticks out."""
    p = Project("selfcheck press", tempo=24)
    a, b = p.char("human").at(0, 0, 0, rot_z=90), p.char("human").at(14.1, 6, -6, rot_z=-90)  # shoulder at 0, 6, 22; the face at x = 10.1
    h, spot = Hands(a).press("right", 6, 60), p.folder("spot", b["head"]).at(0, 4, 4)
    Stiff(a, "right_arm", spot, 6)
    b.key(30, "instant").key(40, pos_x=13.1)
    p.save(Path(tempfile.mkdtemp()))
    near, deep = h.into("right", b, "head", range(20, 30))[0], h.into("right", b, "head", range(41, 44))[0]
    assert abs(near + .1) < .02 and abs(deep - .9) < .02, (near, deep)
    shown = lambda part, f: [k["VISIBLE"] for g, k in sorted(h.hands["right"][part].d["keyframes"].items(), key=lambda v: int(v[0])) if int(g) <= f and "VISIBLE" in k][-1:]
    assert [shown(q, 20) for q in ("end", "palm", "thumb")] == [[True], [False], [False]] and [shown(q, 64) for q in ("end", "palm", "thumb")] == [[False], [True], [True]]


def test_both_hands():
    """Both fists stay around the handle, whatever the sword and the body do."""
    from mineimator.check import _turn, keys
    from mineimator.wear import _spots, _turns, places
    p = Project("selfcheck both hands", tempo=24)
    m = p.char("human").at(40, -30, 0, rot_z=70)
    h = Hands(m)
    rig = h.both(p.item("diamond_sword")).at(0, 7, 18, frame=0, rot_x=-45)
    act(m, 30, "slam")
    rig.key(16, pos_y=7.5, pos_z=21, rot_x=-70, rot_y=90).key(20, pos_y=7, pos_z=23.5, rot_x=-96).key(30, pos_y=7, pos_z=18, rot_x=-42, rot_y=0)
    p.save(Path(tempfile.mkdtemp()))
    n = 31
    where = places(m, n)[0]
    (body, at), spots, turns = where["body'"], _spots(keys(rig.d), n), _turns(keys(rig.d), n)
    for side, on in (("right", .7), ("left", -3.1)):
        low, start = where[f"{side}_arm'"]
        wrist, (x, z) = _turns(keys(h[side].d), n), h.grip[side]
        for f in (0, 12, 20, 25, 30):
            fist = start[f] + low[f] @ ((0, 0, -7) + wrist[f] @ (x, 0, z + .6 * (side == "left")))
            handle = at[f] + body[f] @ (spots[f] + turns[f] @ (0, on, 0) - (0, 0, h.foot))
            assert np.linalg.norm(fist - handle) < .1, f"the {side} hand is {np.linalg.norm(fist - handle):.2f} off the handle at {f}"
            assert body[f] @ turns[f] @ (0, 1, 0) @ (low[f] @ wrist[f] @ (0, 1, 0)) > .999, "and lies along it"
    rig.key(40, pos_y=14)
    try:
        p.save(Path(tempfile.mkdtemp()))
    except ValueError as e:
        assert "out of reach" in str(e)
    else:
        raise AssertionError("a sword nobody can reach was accepted")
    rig.d["keyframes"] = {}
    rig.at(0, 5.5, 18.5, frame=0, rot_x=-65)  # the cross-guard in his chin, as the user saw it
    try:
        h.swing()
    except ValueError as e:
        assert "inside the head" in str(e), e
    else:
        raise AssertionError("a sword in the mouth was accepted")
    o = Hands(p.char("human")).pose(0, "relaxed", over=0).pose(10, "open")
    pad = {int(f): k["VISIBLE"] for f, k in o.hands["left"]["pad"].d["keyframes"].items()}
    assert pad == {0: True, 10: False, 14: False}, "a resting hand is solid, and hollow from the moment it opens"


def test_longer_arms():
    """With `longer` the hand sits so much lower, forearm fills the gap, and whatever counts with the length of the arm goes along."""
    from mineimator.wear import _spots, _turns
    p = Project("selfcheck longer arms", tempo=24)

    def low(h):
        """How far below the top of the shoulder the hanging right hand ends."""
        tree, deep = h.trees["right"], []
        where = places(h.hands["right"], 1, tree)[0]
        for name, q in tree.items():
            for corner in itertools.product(*zip(*q["boxes"][0][:2])) if name.startswith(("finger", "tip")) else ():
                spot = (np.array(corner) - q["here"])[[0, 2, 1]]
                turn, at = where[name + "'" * bool(spot[2] < 0)]
                deep.append(24 - (at + turn @ spot)[0, 2])
        return max(deep)
    for longer in (0, 1, 2.5):
        h = Hands(p.char("human"), longer=longer)
        got = low(h.pose(0, "fist", over=0)), low(h.pose(0, "open", over=0))
        assert np.allclose(got, (12 + longer, 15 + longer), atol=.03), (longer, got)
        cap, top = h.trees["right"]["cap"]["boxes"][0], places(h.hands["right"], 1, h.trees["right"])[0][None][1][0, 2]
        assert np.allclose((24 - top - cap[1][1], 24 - top - cap[0][1]), (8.9, 9.02 + longer)), "forearm from where the arm was cut down to the hand"

    def filler(name, **state):
        """The picture of the piece of forearm, all round."""
        o = Hands(p.char(name, **state), longer=4).hands["right"]
        res = next(t["model"] for t in p.data["templates"] if t["id"] == o.d["temp"])
        model = json.loads(p.files[next(r["filename"] for r in p.data["resources"] if r["id"] == res)][0])
        box, img = model["parts"][0]["shapes"][0], np.array(Image.open(io.BytesIO(p.files[model["texture"]][0]))).astype(int)
        (u, v), (w, high, d), k = box["uv"], np.subtract(box["to"], box["from"]), img.shape[1] // model["texture_size"][0]
        return img[int(v * k) + 2:int((v + high) * k) - 1, int((u - d) * k) + 1:int((u + w + d + w) * k) - 1]
    assert filler("piglin").min(2).min() > 80 and filler("skeleton")[..., 3].min() == 255, "a hoof stays at the end, and nothing is left unpainted"
    assert filler("human", variant="efe")[..., 1].max() < 130, "a bracelet at the wrist does not get wider"

    (_, plain), (m, h) = ((m := p.char("human").at(40, -30, 0, rot_z=70), Hands(m, longer=n)) for n in (0, 1))
    hand, usual = (places(q.hands["right"], 1, q.trees["right"])[0]["hand"][1][0] for q in (h, plain))
    h.hold("right", sword := p.item("diamond_sword"))
    grip = next(t for t in p.data["timelines"] if t["id"] == sword.d["parent"])
    assert np.allclose(hand - usual, (0, 0, -1)) and grip["parent"] == h["right"].id and h.grip == plain.grip, "a sword goes down with the fingers around it"
    rig = h.both(p.item("diamond_sword")).at(0, 7.5, 18, frame=0, rot_x=-45).key(20, pos_y=8, pos_z=19)
    a, b = p.char("human").at(0, 200, 0, rot_z=90), p.char("human").at(15.1, 206, -6, rot_z=-90)  # as in test_press, 1 further away
    flat, spot = Hands(a, longer=1).press("right", 6, 60), p.folder("spot", b["head"]).at(0, 4, 4)
    arm = Stiff(a, "right_arm", spot, 6)
    c = p.char("human").at(0, 400, 0)
    Hands(c, longer=2)
    c["right_arm"].key(0, "instant", rot_x=-20, bend_angle_x=120, rot_z=60)
    p.camera().look(0, (0, 600, 20), (0, 400, 20)).look(20, (0, 600, 20), (0, 400, 20))
    p.save(Path(tempfile.mkdtemp()))
    (body, at), spots, turns = places(m, 21)[0]["body'"], _spots(keys(rig.d), 21), _turns(keys(rig.d), 21)
    for side, on in (("right", .7), ("left", -3.1)):
        (turn, wrist), (x, z) = places(h.hands[side], 21, h.trees[side])[0]["hand"], h.grip[side]
        for f in (0, 10, 20):
            off = wrist[f] + turn[f] @ (x, 0, z + .6 * (side == "left")) - at[f] - body[f] @ (spots[f] + turns[f] @ (0, on, 0) - (0, 0, h.foot))
            assert np.linalg.norm(off) < .1, f"the {side} hand is {np.linalg.norm(off):.2f} off the handle at {f}"
    near = flat.into("right", b, "head", range(20, 30))[0]
    assert abs(near + .1) < .02 and abs(arm.miss[20] - .1) < .02, (near, arm.miss[20])
    assert [check.longer(p.data, who.d, "right") for who in (m, a, b, c)] == [1, 1, 0, 2]
    assert any("right hand is 1.7 units inside the head" in x for x in check.project(p.data)[1]) and check.in_head((-20, 0, 60, 120), (0, 0, 0), "right") < .2, "check sees the longer arm"
    held = []  # reins and saddle are where they were: a rider's hands go there, whatever the length of his arms
    for longer in (0, 1):
        p = Project("selfcheck longer rider", tempo=24)
        horse, steve = p.char("horse", saddle="true"), p.char("human")
        h, ((x, y), turn) = Hands(steve, longer=longer), beside(horse)
        Rider(steve.at(x, y, 0, rot_z=turn), horse, on=5)
        p.camera().look(50, (0, 100, 30), (0, 0, 20))
        p.save(Path(tempfile.mkdtemp()))
        held += [np.array([places(h.hands[side], 51, h.trees[side])[0]["hand"][1] for side in ("right", "left")])]
    off = np.linalg.norm(held[1] - held[0], axis=2)[:, [*range(18, 23), *range(33, 51)]]  # in between he stretches, and a longer arm gets nearer
    assert off.max() < .3, f"the hands of a rider are {off.max():.2f} off"
    for bad in (-1, 5, float("nan"), "1", None):
        try:
            Hands(p.char("human"), longer=bad)
        except ValueError:
            continue
        raise AssertionError(f"arms {bad} longer were accepted")


def test_impact():
    """White, lines, and everything back as it was."""
    from mineimator.check import _turn, eye
    p = Project("selfcheck impact", 1080, 1920, tempo=24)
    ring = p.folder("ring")
    p.char("human", parent=ring)
    cam = p.camera().look(0, (40, 90, 60), (0, 0, 10), "linear", cam_fov=30, cam_saturation=1.2)
    before, at = dict(cam.last), (3, -2, 20)
    assert p.impact(cam, 20, ring, at, white=2, lines=4, push=.5) == 26
    ks = {int(f): k for f, k in cam.d["keyframes"].items()}
    assert [*ks] == [0, 19, 20, 22, 25, 26] and all(ks[f]["TRANSITION"] == "instant" for f in (19, 20, 25, 26))
    assert all(ks[26][k] == v for k, v in before.items()) and ks[26]["CAM_COLOR_CORRECTION"] is False, "the colors of before come back"
    assert {f: k.get("POS_Z", 0) for f, k in ring.d["keyframes"].items()} == {"19": 0, "20": 8000, "26": 0}
    assert ks[20]["POS_Z"] - ks[19]["POS_Z"] == 8000, "camera and fighters rise together"
    assert np.allclose([ks[25][f"POS_{a}"] for a in "XYZ"], np.add((40, 90, 60), at) / 2 + (0, 0, 8000), atol=.01), "halfway to the blow"
    card = next(t for t in p.data["timelines"] if t["name"] == "impact")["keyframes"]
    assert [f for f, k in card.items() if k["VISIBLE"]] == ["22", "24"]
    place, _ = eye([(0, before)], 0)
    for k in (card["22"], card["24"]):
        middle = np.array([k["POS_X"], k["POS_Y"], k["POS_Z"] - 8000]) + _turn(k["ROT_X"], k["ROT_Y"], k["ROT_Z"]) @ (0, 0, 8 * k["SCA_Z"])
        a, b = middle - place, np.subtract(at, place)
        assert a @ b / np.linalg.norm(a) / np.linalg.norm(b) > .99999 and np.linalg.norm(a) > np.linalg.norm(b) + 200, "the lines run to the blow, behind the fighters"
    try:
        p.impact(cam, 40, ring, (80, 180, 110))
    except ValueError:
        return
    raise AssertionError("a blow behind the camera was accepted")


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


def test_moves():
    p = Project("selfcheck moves", tempo=24)
    pair = lambda gap, y=0: (p.char("human", "A").at(0, y, 0, rot_z=90), p.char("zombie", "B").at(gap, y, 0, rot_z=-90))

    def sole(mob, side, f):
        """How far under the ground, or over it, the foot is."""
        leg = keys(mob[f"{side}_leg"].d)
        a, b = (math.radians(value(leg, f, k)) for k in ("ROT_X", "BEND_ANGLE_X"))
        return value(keys(mob.d), f, "POS_Z") + 12 - 6 * math.cos(a) - 6 * math.cos(a + b)
    for n, move in enumerate(MOVES):
        if move in ("fall", "rise"):
            continue
        a, b = pair(28, 100 * n)
        end = act(a, 40, move, side="left")
        assert not [x for x in check.project(p.data)[1] if "inside the head" in x], f"in a {move} no hand goes through the own head"
        assert end > 40 and all(-.35 < min(sole(a, s, f) for s in ("right", "left")) < 1.7 for f in range(20, end)), f"in a {move} one foot stays on the ground, and none goes under it"
    a, b = pair(30, -100)
    act(a, 40, "punch", at=b)
    far = lambda: value(keys(a.d), 40, "POS_X")
    lunge = far()
    act(a, 47, "hook", "left")
    assert far() == lunge and max(map(int, a.d["keyframes"])) < 90, "the next blow breaks off the way back, not the blow before it"
    for wrong in (lambda: act(a, 48, "kick"), lambda: act(a, 200, "cartwheel"), lambda: p.block("chest"), lambda: act(p.char("cow"), 40, "punch"), lambda: act(pair(90)[0], 40, "punch", at=b), lambda: act(a, 200, "duck", at=b)):
        try:
            wrong()
        except ValueError:
            continue
        raise AssertionError("busy, unknown, without arms, too far away or not meant for anybody: it has to say so")
    w = p.char("human").at(0, 300, 0)
    w["left_arm"].key(0, rot_x=-50)
    end = walk(w, 10, (100, 340), free=("left_arm",), on="grass")
    assert (w.last["POS_X"], w.last["POS_Y"]) == (100, 340) and round(w.last["ROT_Z"]) == 68, "it stands where it was sent, and looks there"
    assert list(w["left_arm"].d["keyframes"]) == ["0"], "a free arm is left alone"
    assert run(p.char("human").at(0, 400, 0), 10, (160, 400)) - 10 < .7 * (walk(p.char("human").at(0, 500, 0), 10, (160, 500)) - 10), "running is faster"
    place(w, end + 20, (-50, 0), 180)
    assert value(keys(w.d), end + 19, "POS_X") == 100 and value(keys(w.d), end + 20, "POS_X") == -50, "at a cut it is somewhere else at once"


def test_calm_poses():
    """Every pose of POSES, with both sides: the lower foot stands on the ground, no hand is in the head, "left" is the mirror image, and a walk brings sideways feet back."""
    p = Project("selfcheck poses", tempo=24)
    where = lambda leg: check._turn(*(leg.last.get("ROT_" + a, 0) for a in "XYZ")) @ (check._turn(leg.last["BEND_ANGLE_X"], 0, 0) @ (0, 0, -6) + (0, 0, -6))  # the foot, from the hip
    for i, (name, pose) in enumerate(POSES.items()):
        a, b = (p.char("human", f"{name} {side}").at(60 * i, y, 0) for side, y in (("right", 0), ("left", 200)))
        assert act(a, 20, name) == 20 == act(b, 20, name, "left")
        for m, side, other, sign in ((a, "right", "left", 1), (b, "left", "right", -1)):
            for one, foot in ((side, "right_foot"), (other, "left_foot")):
                far, high, wide = (*pose[foot], 0)[:3]
                x, y, z = where(m[f"{one}_leg"])
                want = (far - pose["root"][0], high + pose["root"][1] - 12, wide * (1 if one == "left" else -1))
                assert max(abs(y - want[0]), abs(z - want[1]), abs(x - want[2])) < .1, f"{name}: the {one} foot is at {x:.1f} {y:.1f} {z:.1f}, not where it was put"
            assert m["right_arm" if sign > 0 else "left_arm"].last["ROT_Z"] == sign * pose["right_arm"][1] and m["head"].last["ROT_Y"] == sign * pose["head"][2], f"{name}: left is the mirror image"
        assert min(pose["right_foot"][1], pose["left_foot"][1]) < .5 or "sit" in name, f"{name}: one foot is on the ground"
    assert not [x for x in check.project(p.data)[1] if "inside the head" in x], check.project(p.data)[1]
    c = p.char("human").at(0, 900, 0)
    end = climb(c, 10, 32)
    hands = lambda f: {s: c.d["keyframes"][str(f)]["POS_Z"] + (28.6 if (f - 18) // 8 % 2 == (s == "left") else 20.6) for s in ("right", "left")}  # how high each hand is
    assert end == 50 and [c.d["keyframes"][str(f)]["POS_Z"] + 1 for f in (18, 26, 34, 42, 50)] == [0, 8, 16, 24, 32], "8 units at a time"
    assert hands(18)["right"] == hands(26)["right"] and hands(26)["left"] == hands(34)["left"], "the hand that pulls stays on its rung"
    act(c, end + 10, "wave")
    assert c.last["POS_Z"] > 30, "he stays up there"
    assert climb(c, end + 30, -32, home="stand") and abs(c.last["POS_Z"]) < .01, "and comes down again"
    m = act(d := p.char("human").at(0, 500, 0), 20, "dance") and d
    walk(m, 24, (0, 600))
    assert abs(m["left_leg"].last["ROT_Y"]) < .01, "its feet are side by side again"
    arms = act(d := p.char("human").at(0, 700, 0), 20, "stand") and d
    assert (check._turn(0, arms["right_arm"].last["ROT_Y"], 0) @ (0, 0, -1))[0] < 0 < (check._turn(0, arms["left_arm"].last["ROT_Y"], 0) @ (0, 0, -1))[0], "arms hang away from the body, not into it"


def test_own_head():
    """A hand held to the ear is found; one in front of the mouth, or hanging down, is not. The deepest place is right: -1.9 was measured in a rendered film."""
    assert abs(check.in_head((-100, 0, -26, 104), (16, 0, 14), "left") - 2.1) < .1
    assert check.in_head((-60, 0, -28, 58), (16, 0, 14), "left") < .3 and check.in_head((0, 0, 0, 8), (0, 0, 0), "left") < -4
    assert np.allclose(check._turn(-90, 0, 0) @ (0, 0, -1), (0, 1, 0)), "an arm turned by -90 points forwards"
    p = Project("selfcheck")
    p.camera().look(0, (0, 200, 20), (0, 0, 20)).look(40, (0, 200, 20), (0, 0, 20))
    m = p.char("human").at(0, 0, 0)
    m["left_arm"].key(0, rot_x=0).key(20, "instant", rot_x=-100, bend_angle_x=104, rot_z=-26)
    got = [x for x in check.project(p.data)[1] if "inside the head" in x]
    assert len(got) == 1 and "left hand" in got[0] and got[0].startswith("frames 1") and "-40:" in got[0], got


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


def test_missing_textures():
    p = Project("selfcheck missing", tempo=24)
    Hands(p.char("human"), style="spread")
    with tempfile.TemporaryDirectory() as tmp:
        out = p.save(tmp).parent
        assert not check.gone(out, p.data)
        next(out.glob("right_hand*.png")).unlink()
        next(out.glob("left_hand*.mimodel")).unlink()
        assert len(check.gone(out, p.data)) == 2, "the texture inside a model, and a file of the project"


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


def test_other_frame_rates():
    """A project of 30 frames a second is exported with 24: the count must not call that a mistake."""
    from mineimator.background import exported
    assert exported(145, 24) == (145, 145) and exported(2, 30) == (1, 2) and exported(11, 30) == (8, 9) and exported(60, 60) == (24, 24)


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
            p.sound(song, 20, **cut).key(20, visible=True) if cut else None  # the same piece twice is one file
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


def test_last_sound():
    """Mine-imator films until the last sound has ended. All numbers are from real exports: 65 frames for a second of sound at frame 40 and a last key at 48, 49 without it."""
    with tempfile.TemporaryDirectory() as folder:
        tone = Path(folder) / "tone.wav"
        with wave.open(str(tone), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(44100)
            w.writeframes((np.sin(np.arange(44100) / 15) * 9000).astype("<i2").tobytes())
        for i, (frame, cut, last, more) in enumerate(((40, {}, 48, 16), (40, {}, 60, 4), (24, {}, 48, 0), (25, {}, 48, 1), (40, {"pitch": 2}, 48, 4), (40, {"pitch": 1.3}, 48, 10), (40, {"volume": 0}, 48, 16),
                                                      (40, {"length": .5}, 48, 3), (40, {"length": .5}, 51, 0))):  # the last one ends with the film
            p = Project("selfcheck", tempo=24)
            p.camera().look(0, (0, 100, 20), (0, 0, 20)).key(48)
            p.block("stone", (0, 0, 0)).key(last)  # any key counts, not only the camera's
            p.sound(tone, 10), p.sound(tone, frame, **cut)
            file = Path(p.save(Path(folder) / str(i)))
            said = check.ringing(file.parent, p.data, [(0, last)])
            assert len(said) == bool(more) and (not more or f"frame {frame}: tone ends after the last key ({last}) and makes the film {more} frame(s) longer" in said[0]), (frame, cut, last, said)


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
        for kind, n, d in (("models", "thing", {"textures": {"a": "x:white"}, "elements": [{"from": [0, 0, 0], "to": [16, 16, 16], "faces": {"up": {"uv": [0, 0, 16, 16], "texture": "#a", "tintindex": 0}}}]}),
                           *(("blockstates", n, {"variants": {"": {"model": "x:thing"}}}) for n in ("oak_hedge", "wildflowers", "lampshade"))):
            (folder / f"assets/x/{kind}").mkdir(parents=True, exist_ok=True)
            (folder / f"assets/x/{kind}/{n}.json").write_text(json.dumps(d))
        (folder / "assets/x/textures").mkdir()
        Image.new("RGBA", (16, 16), "white").save(folder / "assets/x/textures/white.png")
        for n, green in (("oak_hedge", True), ("wildflowers", True), ("lampshade", False)):
            p = Project("selfcheck 4")
            p.mod_block(folder, "x:" + n)
            r, g, b, _ = Image.open(io.BytesIO(next(v[0] for k, v in p.files.items() if k.endswith(".png")))).getpixel((8, 8))
            assert (g > r > b) == green, f"a mod's {n} is {(r, g, b)}"


def test_wear():
    """Hair and clothes: they hang at rest, trail behind a runner, stay outside the body and in one piece, and come along at a cut."""
    p = Project("selfcheck", tempo=24)
    m = p.char("human", "Steve").at(0, 0, 0, rot_z=90)
    end = run(m, 10, (120, 0))
    place(m, end + 40, (-300, 50), 0)
    m.key(end + 60)
    worn = {what: Wear(m, what) for what in WEAR}
    with tempfile.TemporaryDirectory() as d:
        p.save(d)
        p.save(d)  # twice is fine: everything is keyed anew
    assert not worn["hair"].chains, "short hair has nothing that swings"
    where, _ = places(m, end + 61)
    for what in ("cape", "ponytail", "long hair", "scarf"):
        w = worn[what]
        c, n = len(w.chains) - 1, w.chains[-1]["n"]  # the last one hangs at the back
        turn, at = where[w.on + "'"]
        own = np.array([turn[f].T @ (w.path[f, c, n] - at[f]) for f in range(end + 61)])
        assert own[10:end, 1].min() < own[5, 1] - 4, f"{what}: trails behind while running"
        assert abs(own[end + 38] - own[5]).max() < 1.5, f"{what}: hangs as before when it is over, {own[end + 38]} {own[5]}"
        assert np.abs(own[end + 41] - own[end + 39]).max() < 2, f"{what}: comes along at a cut"
        assert abs(own[end + 40] - own[-1]).max() < 1, f"{what}: at rest right after a cut, not still swinging from the shot before"
        assert own[:, 1].max() < -2, f"{what}: never through the body"
        step = np.linalg.norm(np.diff(w.path[:, c, :n + 1], axis=1), axis=2)
        assert abs(step - 2).max() < .01, f"{what}: does not stretch"
    assert worn["cape"].o["cape3"].d["keyframes"] and len(worn["cape"].o["cape3"].d["keyframes"]) < end + 61, "keyed, but not on every frame"
    Wear(p.char("creeper"), "cape").swing()  # not only for players
    assert not worn["coat"].o.d["lock_bend"], "a coat hangs from the half of the body that does not bend"
    for mob, what, word in (("villager", "hair", "no hair"), ("human", "crown", "crown"), ("cow", "cape", "upright")):
        try:
            Wear(p.char(mob), what)
        except ValueError as e:
            assert word in str(e), e
        else:
            raise AssertionError(f"a {mob} with {what} is an error")


def test_mesh():
    """A shape from Blender: a square with a picture in front, a triangle in one color on top; the right way round, with the right side out."""
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        Image.new("RGB", (4, 8), "#FF0000").save(d / "red.png")
        (d / "a.mtl").write_text("newmtl pic\nKd 1 1 1\nmap_Kd C:/elsewhere/red.png\nnewmtl plain\nKd 0 0.2158605 0\n")
        (d / "a.obj").write_text("mtllib a.mtl\nv 0 0 1\nv 1 0 1\nv 1 2 1\nv 0 2 1\nv 0 2 0\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nusemtl pic\nf 1/1 2/2 3/3 4/4\nusemtl plain\nf 4 3 5\n")  # y up, front at +z
        place, normal, uv, sheet = mesh.read(d / "a.obj")
        assert place.shape == (9, 3) and place[2].tolist() == [1, 1, 2], "x stays, what is in front in Blender looks to +Y, up is z"
        assert np.allclose(normal[0], (0, 1, 0)) and np.allclose(normal[8], (0, 0, 1)), "without normals in the file they come from the faces, and look out"
        see = lambda i: sheet.getpixel((int(uv[i][0] * sheet.width), int((1 - uv[i][1]) * sheet.height)))[:3]
        assert {see(i) for i in range(6)} == {(255, 0, 0)} and {see(i) for i in range(6, 9)} == {(0, 128, 0)}, "every face finds its own picture on the common one"
        p = Project("selfcheck")
        o = p.mesh(d / "a.obj", 2)
        res = next(r for r in p.data["resources"] if r["type"] == "fromworld")
        raw = gzip.decompress(p.files[res["filename"] + ".meshcache"][0])
        assert raw[0] == 2 and struct.unpack(">3q", raw[25:49]) == (1, 9, 9) and struct.unpack("<3f", raw[49 + 72:49 + 84]) == (-32, 32, 64), "two blocks and more are 32 units, turned by the quarter Mine-imator turns back"
        assert o.d["type"] == "scenery"
        (d / "red.png").unlink()
        try:
            mesh.read(d / "a.obj")
        except ValueError as e:
            assert "red.png" in str(e)
        else:
            raise AssertionError("a missing picture is told by name")


def test_studio_and_own_item():
    p = Project("selfcheck")
    room, m = p.studio("#123456"), p.char("human")
    assert set(room.parts) == {"backdrop", "wall", "key", "fill", "left edge", "right edge"} and room["wall"].d["keyframes"]["0"]["LIGHT_COLOR"] == "#123456"
    place, normal, *_ = scene._backdrop()
    assert np.allclose(np.linalg.norm(normal, axis=1), 1) and place[:, 2].min() == 0
    side = np.cross(place[1::3] - place[::3], place[2::3] - place[::3])
    inside = np.einsum("ij,ij->i", side, normal[::3])
    assert (inside > -1e-9).all() or (inside < 1e-9).all(), "all faces look the same way"
    with tempfile.TemporaryDirectory() as d:
        pic = Image.new("RGBA", (16, 16))
        pic.putpixel((8, 7), (255, 0, 0, 255))
        pic.save(Path(d) / "dot.png")
        h = Hands(m)
        h.both(p.item("dot", image=Path(d) / "dot.png"))
        assert len(h.pixels) == 1, "measured from its own picture"


def test_glow():
    off, on = (zipfile.ZipFile(io.BytesIO(b)) for b in glow.packs(dim=1, slight=1))
    home = assets_dir() / "textures/block"
    pic = lambda z, name: np.array(Image.open(io.BytesIO(z.read(f"{glow.FOLDER}{name}.png"))).convert("RGBA"))
    assert {f.stem for f in home.glob("*.png")} == {Path(n).stem for n in on.namelist() if n.endswith(".png")}, "a texture left out comes from the game and would show twice"
    for name in ("glowstone", "magma", "furnace_front_on", "jack_o_lantern", "copper_bulb_lit", "vault_front_on", "sculk", "ochre_froglight_top", "open_eyeblossom_emissive"):
        a, b, whole = pic(off, name), pic(on, name), np.array(Image.open(home / f"{name}.png").convert("RGBA"))
        assert b[..., 3].any() and not ((a[..., 3] > 0) & (b[..., 3] > 0)).any(), f"{name}: no pixel in both"
        assert (np.where(b[..., 3:] > 0, b, a)[whole[..., 3] > 0] == whole[whole[..., 3] > 0]).all(), f"{name}: together they are the block again"
    assert not pic(on, "stone")[..., 3].any() and f"{glow.FOLDER}stone.png" not in off.namelist()
    assert f"{glow.FOLDER}magma.png.mcmeta" in on.namelist(), "moving pictures keep moving"
    read = lambda n: np.array(Image.open(home / f"{n}.png").convert("RGBA"))
    assert glow.shining("diamond_ore", read) is None and .1 < glow.shining("diamond_ore", read, {"diamond_ore": "stone"}).mean() < .5

    p = Project("selfcheck")
    lamp, village = p.block("glowstone", (3, 0, 0)), p.folder("street")
    house = p.scenery("Hamlet", parent=village)
    lit, streets = p.glow(lamp).key(9, emissive=0), p.glow(village)
    assert lit.d["parent"] == lamp.id and streets.d["parent"] == house.id and lit.last["EMISSIVE"] == 0
    tex = [{t["id"]: t for t in p.data["templates"]}[o.d["temp"]]["block"]["tex"] for o in (lamp, house, lit, streets)]
    assert tex[0] == tex[1] != tex[2] == tex[3], "two packs serve them all"
    for wrong in (lamp, p.char("cow")):
        try:
            p.glow(wrong)
        except ValueError:
            continue
        raise AssertionError("glow() twice, or on a mob")


def test_held():
    p = Project("Held check", 1280, 720, 24, "balanced")
    for who in ("human", "skeleton"):
        m = p.char(who)
        arm = body_of(m)[1]["left_arm"]
        end = arm["shapes"][0]["from"][1] - arm["bend"]["offset"]  # the end of the fist, from the elbow
        for name, near in dict(iron_sword=1, iron_axe=1, iron_shovel=1, carrot_on_a_stick=1.5, fishing_rod=1.5, bow=1.5, bow_pulling_2=1.5, crossbow_standby=4, apple=4, iron_spear=1).items():
            spots = []
            for side, m_ in (("right", 1), ("left", -1)):
                k = held(m, name, side).last
                pic = np.array(Image.open(assets_dir() / f"textures/item/{name}{'_in_hand' * name.endswith('_spear')}.png").convert("RGBA"))[..., 3]
                (y, x), dot = np.nonzero(pic), 16 / len(pic)  # a spear in the hand has 32 dots a side
                at = np.column_stack(((x + .5) * dot - 8, 0 * x, 16 - (y + .5) * dot)) * k["SCA_X"] @ scene_turn(k.get("ROT_X", 0), k["ROT_Y"], k["ROT_Z"]).T + [k[f"POS_{a}"] for a in "XYZ"]
                spots.append(at * (m_, 1, 1))
            assert np.allclose(*spots, atol=1e-3), "the left hand is the mirror of the right one"
            assert np.linalg.norm(at - (0, 0, end + (-.6 if name[:3] == "bow" else 1)), axis=1).min() < near, f"{who}: the {name} is in the fist"
            assert name in ("apple", "crossbow_standby") or at[:, 1].max() > 5, f"the {name} points forwards"


def soles(mob, n, where=None):
    """For every leg the lower one of the two edges of its hoof in the first n frames, and which one it is. where: what places() gave already."""
    where = where or places(mob, n)[0]
    for name, *_, sole in mob.legs.legs:
        turn, at = where[name + "'"]
        edges = np.stack([at + turn @ (0, z, body_of(mob)[1][name]["shapes"][0]["from"][1]) for z in sole], 1)
        which = edges[..., 2].argmin(1)
        yield edges[np.arange(n), which], which


def box(mob, n, name, where=None):
    """The eight corners of a leg, of the half that bends, in the first n frames. where: what places() gave already."""
    (turn, at), s = (where or places(mob, n)[0])[name + "'"], body_of(mob)[1][name]["shapes"][0]
    corners = np.array([(x, z, y) for x in (s["from"][0], s["to"][0]) for y in (s["from"][1], s["to"][1]) for z in (s["from"][2], s["to"][2])], float)
    return at[:, None] + np.einsum("fij,cj->fci", turn, corners)


def tops(mob, n, name):
    """How high the four upper corners of a leg are in the first n frames, seen from the body, however that is tipped."""
    where, s = places(mob, n)[0], body_of(mob)[1][name]["shapes"][0]
    (turn, at), (body, middle) = where[name], where["body"]
    return np.stack([np.einsum("fji,fj->fi", body, at + turn @ (x, z, s["to"][1]) - middle)[:, 2] for x in (s["from"][0], s["to"][0]) for z in (s["from"][2], s["to"][2])], 1)


def outlines(mob, n, name, where=None):
    """The four corners of every box of a part in the first n frames, seen from the side. A leg has to be straight. where: what places() gave already."""
    turn, at = (where or places(mob, n)[0])[name]
    for s in body_of(mob)[1][name]["shapes"]:
        if s["type"] == "block" and s["from"][0] < s["to"][0]:
            c, d = (f(math.radians((s.get("rotation") or [0])[0])) for f in (math.cos, math.sin))
            _, up, ahead = s.get("position") or (0, 0, 0)
            yield np.stack([at + turn @ (0, z * c + y * d + ahead, y * c - z * d + up) for y, z in ((s[i][1], s[j][2]) for i, j in (("from", "from"), ("to", "from"), ("to", "to"), ("from", "to")))], 1)[..., [0, 2]]


def apart(one, two):
    """How wide the gap between two boxes is, seen from the side: below 0 they overlap."""
    best = []
    for four in (one, two):
        for edge in (four[:, 1] - four[:, 0], four[:, 2] - four[:, 1]):
            a, b = (np.einsum("fpj,fj->fp", q, edge[:, ::-1] * (-1, 1) / np.linalg.norm(edge, axis=1)[:, None]) for q in (one, two))
            best.append(np.maximum(b.min(1) - a.max(1), a.min(1) - b.max(1)))
    return np.max(best, 0)


def within(spots, box):
    """Which of these spots are inside a box, seen from the side."""
    sides = [np.einsum("fpj,fj->fp", spots - box[:, [k]], (box[:, (k + 1) % 4] - box[:, k])[:, ::-1] * (-1, 1)) for k in range(4)]
    return np.all(np.array(sides) > 0, 0) | np.all(np.array(sides) < 0, 0)


def jaw(mob, n):
    """How far the front paws of a wolf stay under its chin in the first n frames, and whether any part of its front legs that the chest doesn't hide is in the outline of its head, seen from the side."""
    where, _ = places(mob, n)
    seen = lambda part, spots: np.moveaxis(np.einsum("fji,fpj->fpi", where[part][0], spots - where[part][1][:, None]), 2, 0)[1:]  # forwards and up, from that part
    chin = np.min([(where["head"][1] + where["head"][0] @ (0, y, -3))[:, 2] for y in (-1, 6)], 0)
    under, inside = [], []
    for name in mob.legs.names[2:]:
        for half, low in ((name, -4), (name + "'", -8)):
            spots = where[half][1][:, None] + np.einsum("fij,pj->fpi", where[half][0], [(0, y, z) for z in np.linspace(low, low + 4, 9) for y in np.linspace(-1, 1, 5)])
            (chest, up), (y, z) = seen("body", spots), seen("head", spots)
            inside.append(((chest > 6) | (up < -3)) & (z > -3) & ((y > -1) & (y < 3) & (z < 3) | (y >= 3) & (y < 6) & (z < 0)))
        under.append(chin - spots[:, :5, 2].max(1))
    return np.min(under, 0), np.any(inside, (0, 2))


def nods(mob, n):
    """How high the head of a wolf is on its body in the first n frames, and how far it is turned against that, nose down."""
    where, _ = places(mob, n)
    (body, middle), (head, neck) = where["body"], where["head"]
    return np.einsum("fji,fj->fi", body, neck - middle)[:, 2], np.degrees(np.arcsin(-np.einsum("fji,fjk->fik", body, head)[:, 2, 1]))


def test_ride():
    p = Project("Ride check", 1280, 720, 24, "balanced")
    horse, steve = p.char("horse", saddle="true").at(0, 0, 0, rot_z=90), p.char("human")
    rider = Rider(steve, horse)
    end = ride(horse, ride(horse, ride(horse, 6, (90, 0), "walk", stop=False), (260, 0), "trot", stop=False, on="grass"), (620, 0), "gallop")
    p.save(Path(tempfile.mkdtemp()))
    assert abs(horse.last["POS_X"] - 620) < .01 and rider.miss == 0, "it gets there, and both hands reach the reins"
    for low, which in soles(horse, end + 1):
        z, step = low[:, 2], np.linalg.norm(np.diff(low[:, :2], axis=0), axis=1)
        down = (z[1:] < .02) & (z[:-1] < .02) & (which[1:] == which[:-1])
        assert z.min() > -.03 and down.mean() > .2, "no hoof goes into the ground, and each one stands"
        assert step[down].max() < .15 and step.max() < 16, "a hoof that stands doesn't slide, and none jumps"
    where, _ = places(steve, end + 1)
    saddle, _ = places(horse, end + 1)
    for side, m in (("right", -1), ("left", 1)):
        turn, at = where[f"{side}_leg'"]
        body, middle = saddle["body"]
        foot = np.einsum("fji,fj->fi", body, at + turn @ (0, 0, -12) - middle)
        assert np.ptp(foot, 0).max() < 1 and foot[0, 0] * m > 7, "his feet stay in the stirrups, but for a stretched leg when he rises"
    # every seat is as high as the table says, also on a part that bends
    p = Project("Ride check", 1280, 720, 24, "balanced")
    seats = []
    for kind in SEATS:
        mount, who = p.char(kind).at(0, 0, 0), p.char("skeleton")
        Rider(who, mount)
        seats.append((kind, who))
    spider = p.char("spider").at(0, 0, 0)
    assert cycle(spider, 0, (60, 0), 3) == 20
    fans = []
    for name, m in [(f"leg_{i}", 1) for i in (1, 2, 3, 4)] + [(f"leg_{i}", -1) for i in (8, 7, 6, 5)]:
        (turn, at), hip = places(spider, 21)[0][name + "'"], places(spider, 21)[0][name][1]
        foot, low = at + turn @ (16 * m, 0, 0), box(spider, 21, name)[..., 2].min(1)
        down, step = (low[1:] < .05) & (low[:-1] < .05), np.linalg.norm(np.diff(foot[:, :2], axis=0), axis=1)
        assert low.min() > -.1 and low.max() > 3 and (low < .05).mean() > .3, f"the spider's {name} stands on the ground, and is lifted for a step"
        assert step[down].max() < .05, f"the spider's {name} doesn't slide while it stands"
        fans.append(np.degrees(np.arctan2((foot - hip)[:, 0], abs((foot - hip)[:, 1]))))
    assert all((a - b).min() > 2 for four in (fans[:4], fans[4:]) for a, b in zip(four, four[1:])), "no leg of the spider crosses the next one"
    dragon = p.char("ender_dragon")
    cycle(dragon, 0, (0, 200), 5, "run")
    assert "BEND_ANGLE_Z" in dragon["left_wing"].last, "a bend goes on the axis that the part has"
    camel, front, back = p.char("camel").at(0, 0, 0, rot_z=90), p.char("zombie", variant="husk"), p.char("skeleton", variant="parched")
    Rider(front, camel), Rider(back, camel, free=("right_arm", "left_arm"))
    back["right_arm"].key(0, rot_x=-90, rot_z=6), back["left_arm"].key(0, rot_x=-90, rot_z=-28)  # draws a bow
    there = ride(camel, 4, (400, 0), "gallop")
    p.save(Path(tempfile.mkdtemp()))
    spots = [(t["parent"], t["parent_tree_index"]) for t in p.data["timelines"]]
    assert len(spots) == len(set(spots)), "a rider changes its parent, and nobody shares a place in the list"
    for kind, who in seats:
        assert kind == "strider" or abs(places(who, 1)[0]["right_leg"][1][0, 2] - SEATS[kind][2] - .8) < .01, f"the seat of the {kind}"
    assert np.allclose([places(who, 1)[0]["right_leg"][1][0, ::2] for who in (front, back)], ((8, 32.8), (-11.2, 32.8)), atol=.01), "two on a camel, before the hump and behind it"
    ends = [np.concatenate([box(who, there, part)[..., 0] for part in ("body", "head", "right_arm", "left_arm", "right_leg", "left_leg")], 1) for who in (front, back)]
    assert (ends[0].min(1) - ends[1].max(1)).min() > 1, "the one behind doesn't touch the one before him"
    for kind in ("pig", "camel", "strider", "ravager", "chicken", "wolf", "hoglin"):
        for gait in GAITS:
            m = p.char(kind).at(0, 0, 0, rot_z=90)
            ride(m, 0, (pace(m, gait) * 40, 0), gait, start=False, stop=False)
            assert min(low[:, 2].min() for low, _ in soles(m, 40)) > -.03, f"{kind}, {gait}"
            if kind in STIFF:  # as in the game: no knees
                assert not any(k.get("BEND_ANGLE_X") for name in m.legs.names for k in m[name].d["keyframes"].values()), f"a {kind}'s legs are stiff"
                assert np.min([low[:, 2] for low, _ in soles(m, 40)], 0).max() < .03, "one hoof is always on the ground"
            if kind in ("strider", "hoglin"):
                assert max(box(m, 40, name)[:, [0, 1, 4, 5], 2].max() for name in m.legs.names) < 6, f"the feet of the {kind} stay below its face"
            if kind == "camel":
                hooves = [low[:, 0] for low, _ in soles(m, 40)]
                assert min((hooves[2] - hooves[0]).min(), (hooves[3] - hooves[1]).min()) > 10, f"a camel's front and hind legs don't meet, {gait}"
            if kind == "ravager":
                assert all((box(m, 40, s + "_front_leg")[..., 0].min(1) - box(m, 40, s + "_back_leg")[..., 0].max(1)).min() > 1 for s in ("right", "left")), f"a ravager's legs don't cross, {gait}"
    for kind, stiff in (*((kind, False) for kind in SEATS.keys() - {*STIFF, "spider", "zombie"}), *((kind, "rock") for kind in GAME)):  # who stands has straight legs, before it goes and after the halt
        for gait, most in (("walk", 22), ("trot", 45), ("gallop", 52)):
            m = p.char(kind).at(0, 0, 0, rot_z=90)
            n = ride(m, 4, (pace(m, gait) * 80, 0), gait, stiff=stiff) + 4
            bends = np.array([[value(keys(m[name].d), f, "BEND_ANGLE_X") for f in range(n)] for name in m.legs.names])
            low, steps = np.stack([at for at, _ in soles(m, n)]), abs(np.diff(bends)).max(0)
            assert max(bends[:, :5].max(), bends[:, -4:].max()) < .1 and abs(low[:, [0, 4, -4, -1], 2]).max() < .01, f"{kind}, {gait}: it stands on straight legs, its hooves flat on the ground"
            assert np.ptp(low[:, -1, 0] - low[:, 0, 0]) < .01 and low[..., 2].min() > -.03, f"{kind}, {gait}: it halts with its hooves below the hips, and none sinks into the ground"
            assert kind == "chicken" or max(steps[:12].max(), steps[-10:].max()) < most, f"{kind}, {gait}: no knee snaps where it sets off and where it halts"  # a chicken's do all the time
    late = p.char("human")
    late["right_arm"].key(8, rot_x=-90)
    Rider(late, late_on := p.char("pig"))
    for wrong in (lambda: ride(horse, end, (640, 0), "gallop"), lambda: ride(p.char("human"), 0, (99, 0)), lambda: ride(p.char("pig"), 0, (99, 0), "hop"), lambda: Rider(p.char("human"), p.char("cod")), lambda: Rider(p.char("cow"), p.char("pig")), lambda: Rider(p.char("human"), late_on), lambda: Rider(p.char("human"), camel), lambda: p.save(Path(tempfile.mkdtemp()))):
        try:
            wrong()
        except ValueError:
            continue
        raise AssertionError("too short a way, no such gait, a mount or rider that can't, no room for one more, or keys that would be lost")


def test_legs():
    """In a steady ride the legs go as those of real horses and camels: no hind leg looks broken. The QUICK ones only have to hold the ground, and those with ACTION need a lively body."""
    p, n = Project("Legs check", 1280, 720, 24, "balanced"), 40
    for kind, stiff in (*((kind, False) for kind in SEATS.keys() - {*STIFF, "spider", "zombie"}), *((kind, "rock") for kind in GAME)):
        for gait, most in zip(GAITS, {"horse": (20, 24, 42), "camel": (16, 20, 30), "chicken": (48, 60, 68)}.get(kind, (38, 48, 54))):
            m = p.char(kind).at(0, 0, 0, rot_z=90)
            ride(m, 0, (pace(m, gait) * n, 0), gait, start=False, stop=False, stiff=stiff)
            (g, *_), where, phase = _gait(m, gait, stiff == "rock"), places(m, n)[0], np.array([m.strides[f][1] for f in range(n)])
            for name, first, down, (sole, edge) in zip(m.legs.names, (0, .5) if kind == "chicken" else g["feet"], np.broadcast_to(g["down"], len(m.legs.names)), soles(m, n)):
                upper, lower = (np.degrees(np.arctan2(-where[half][0][:, 0, 2], where[half][0][:, 2, 2])) for half in (name, name + "'"))  # + is forwards
                air = ((phase - first) % 1 - down) / (1 - down)  # how far through its way through the air; less than 0 while it stands
                stands = (air[1:] < 0) & (air[:-1] < 0) & (edge[1:] == edge[:-1])
                assert np.linalg.norm(np.diff(sole[:, :2], axis=0), axis=1)[stands].max(initial=0) < ({"pig": .7, "chicken": 2}[kind] * pace(m, gait) if kind in QUICK and not stiff else .15 if kind == "chicken" else .05) and sole[:, 2].min() > -.02, f"{kind}, {gait}: {name} neither slides nor sinks"
                if kind in QUICK and not stiff:
                    continue
                assert max(abs(np.diff(upper)).max(), abs(np.diff(lower)).max()) < most, f"{kind}, {gait}: {name} doesn't jump"
                if "back" in name:
                    assert lower.max() < (50 if kind == "camel" else 72 if kind in ACTION and gait == "gallop" else 56) and not ((air < 2 / 3) & (air > 0) & (lower > 35) & (upper > -30)).any(), f"{kind}, {gait}: the lower half of {name} doesn't reach forwards like a broken leg"
                if kind == "cow" and gait == "gallop" and "back" in name:
                    assert not ((air > 0) & (lower > 15) & (upper < -52)).any(), f"the upper half of the cow's {name} doesn't stick out under its tail"
                if kind in ACTION or stiff:
                    assert sole[air < 0, 2].max() < .02, f"{kind}, {gait}: {name} stands on the ground, not over it"
                    bends, limits = (lower - upper) * (1 if "back" in name and kind != "polar_bear" else -1), m.legs.parts[name]["bend"]
                    assert bends.min() > -.1 and (bends.max() < .1 if stiff else bends.max() > (15 if kind == "polar_bear" else 25)), f"{kind}, {gait}: {name} bends as it should, a hind leg backwards at its hock, but a bear's at its knee"
                    assert min(value(keys(m[name].d), f, "BEND_ANGLE_X") for f in range(n)) >= limits.get("direction_min", -180), "Mine-imator doesn't bend a leg any further than that"
                if kind in ("cow", "polar_bear") or stiff:  # a bear's legs begin 2 units up in the body
                    assert tops(p.char(kind), 1, name).min() - tops(m, n, name).min() < sum(m.legs.top[name]) + .05, f"{kind}, {gait}: no gap between {name} and the body"
            if stiff and kind != "polar_bear":
                turn, at = where[m.legs.trunk]
                dive, lean, (up, tip) = (*(np.ptp(np.degrees(np.arcsin(turn[:, 2, k]))) for k in (1, 0)), {"walk": (.07, 4.5), "trot": (.12, 7.5), "gallop": (.12, 7.5) if kind in ("camel", "chicken") else (.29, 19)}[gait])
                assert np.ptp(at[:, 2]) > up * m.legs.long and dive > tip and (gait == "gallop" or lean > 5), f"the body of the {kind} rocks, {gait}: it goes up and down, dives with its nose, and leans from side to side"
                assert np.max([low[:, 2] for low, _ in soles(m, n)], 0).max() < .3 * m.legs.long and np.min([low[:, 2] for low, _ in soles(m, n)], 0).max() < .12 * m.legs.long, f"the feet of the {kind} stay low, {gait}: it doesn't hop"
                legs = [next(outlines(m, n, name)) for name in m.legs.names]
                assert min((apart(front, back).min() for back, front in zip(legs[:2], legs[2:])), default=0) > -.1, f"{kind}, {gait}: front and hind leg of one side don't run into each other"
                for leg in legs[2:] or legs:
                    spots = np.concatenate([(leg[:, [k]] * (1 - u) + leg[:, [k + 1]] * u) for k in (0, 2) for u in np.linspace(0, 1, 25)], 1)
                    face = sum((within(spots, box) for part in {"head", "neck"} & m.parts.keys() for box in outlines(m, n, part)), np.zeros(spots.shape[:2], bool))
                    assert (face & ~np.any([within(spots, box) for box in outlines(m, n, "body")], 0)).mean(1).max() < .12, f"{kind}, {gait}: no front leg before its face"
            if kind in ACTION and gait == "gallop":  # what the first version had, or more: it goes up and down, and dives with its nose in the middle of the stride
                turn, at = where[m.legs.trunk]
                dive, high, (much, low) = np.degrees(np.arctan2(-turn[:, 2, 1], turn[:, 0, 1])), at[:, 2], {"llama": (2.8, 1.9), "cow": (2.8, 1.9), "goat": (1.4, .6), "wolf": (2.2, .8), "polar_bear": (1.3, .5)}[kind]
                assert np.ptp(high) > much and high.mean() < places(p.char(kind), 1)[0][m.legs.trunk][1][0, 2] - (.5 if stiff else low), f"the body of the {kind} goes up and down enough, and low"
                assert np.ptp(dive) > (20 if kind == "polar_bear" else 10) and .45 < phase[dive.argmax()] % 1 < (.8 if kind == "polar_bear" else .7), f"the {kind} dives with its nose and comes up again"
            if kind == "wolf" and stiff:
                assert jaw(m, n)[0].min() > 1, f"wolf, {gait}: its paws stay under its chin"
            elif kind == "wolf":
                slides, (turn, at), (body, middle) = nods(m, n)[0], where["head"], where["body"]
                assert np.ptp(slides) < .05 and slides.max() < nods(p.char(kind), 1)[0][0] + .55, f"wolf, {gait}: its head sits on its neck, where it belongs, and doesn't slide on it"
                assert np.ptp(at[:, 2]) < 1.9 and np.ptp(np.degrees(np.arcsin(-turn[:, 2, 1]))) < 5.6, f"wolf, {gait}: its head stays calm in the picture"
                if gait == "gallop":
                    assert np.ptp(np.degrees(np.arcsin(-body[:, 2, 1]))) > 15 and np.ptp((middle + body @ (0, -6, 0))[:, 2]) > 3, "the wolf's rump goes up and down all the more"
            if kind == "polar_bear" and gait == "walk":
                roll, *legs = (np.degrees(np.arcsin(where[o][0][:, 2, 0])) for o in (m.legs.trunk, *m.legs.names))
                assert np.ptp(roll) > 9 and np.abs(legs).max() < 1.5, "the bear waddles from side to side over legs that stay upright"
            if kind in ("horse", "camel"):
                aloft = np.min([sole[:, 2] for sole, _ in soles(m, n)], 0) > .3
                assert kind == "horse" or aloft.mean() < .12, f"camel, {gait}: a pair of legs nearly always pushes it on, or it looks as if it slides"
                assert min((box(m, n, s + "_front_leg")[..., 0].min(1) - box(m, n, s + "_back_leg")[..., 0].max(1)).min() for s in ("right", "left")) > 5, f"{kind}, {gait}: front and hind leg of one side stay apart"
    pig, chicken = ("pig", "right_back_leg", "left_front_leg"), ("chicken", "right_leg", "left_leg")
    for (kind, *names), gait, frame, *angles in ((pig, "walk", 12, (-50, 107), (-26, 22)), (pig, "trot", 13, (-46, 99), (-49, 104)), (pig, "gallop", 11, (-30, 116), (-84, 102)), (pig, "gallop", 14, (-47, 130), (-60, 53)),
                                                (chicken, "walk", 9, (-21, 125), (-64, 104)), (chicken, "trot", 13, (-6, 108), (-31, 7)), (chicken, "gallop", 14, (-47, 7), (4, 108))):
        ride(m := p.char(kind).at(0, 0, 0, rot_z=90), 0, (pace(m, gait) * n, 0), gait, start=False, stop=False)
        assert np.allclose([[value(keys(m[name].d), frame, k) for k in ("ROT_X", "BEND_ANGLE_X")] for name in names], angles, atol=.6), f"the quick little steps of the {kind}, {gait}, {frame}"
    for kind in ("horse", "camel", *QUICK, *ACTION):
        for one, two in itertools.permutations(GAITS, 2):
            m = p.char(kind).at(0, 0, 0, rot_z=90)
            goes = ride(m, 0, (pace(m, one) * n, 0), one, start=False, stop=False)
            where = places(m, ride(m, goes, ((2 * pace(m, one) + pace(m, two)) * n, 0), two, stop=False))[0]
            lean = np.degrees([np.arctan2(-where[half][0][:, 0, 2], where[half][0][:, 2, 2]) for name in m.legs.names for half in (name, name + "'")])  # the hind legs first
            assert kind in QUICK or lean[:4].min() > (-95 if kind in ACTION else -85) and lean[[1, 3]].max() < (72 if kind in ACTION else 56) and abs(np.diff(lean)).max() < 58, f"{kind}, from {one} to {two}: no hind leg stays behind or reaches far ahead, and none jumps"
            for more in (1.2, 1.4, 1.7):  # wherever in a stride the halt comes
                m = p.char(kind).at(0, 0, 0, rot_z=90)
                f = ride(m, ride(m, 0, (pace(m, one) * n, 0), one, stop=False), (pace(m, one) * n + pace(m, two) * more * n + 120, 0), two)
                assert max(abs(value(keys(m[name].d), f, k)) for name in m.legs.names for k in ("ROT_X", "ROT_Y", "ROT_Z", "POS_Z", "BEND_ANGLE_X")) < .1 and max(abs(at[f, 2]) for at, _ in soles(m, f + 1)) < .01, f"{kind}, from {one} to {two} and halt: it stands on straight legs"
                assert kind in QUICK or max(abs(value(keys(m[name].d), f - 1, "ROT_X")) for name in m.legs.names) < 7, f"{kind}, from {one} to {two} and halt: no leg jumps in the last frame"
                if kind == "wolf":
                    under, inside = jaw(m, f + 1)
                    assert under.min() > 1 and not inside.any(), f"wolf, from {one} to {two}: its front legs stay out of its face, and its paws under its chin"
                    assert max(abs(np.diff(v)).max() / most for v, most in zip(nods(m, f + 1), (.45, 3))) < 1, f"wolf, from {one} to {two}: its head goes up and down softly"


def test_rock():
    """stiff="rock": straight legs under a rocking body, also from one gait or way to the next."""
    p = Project("Rock check", 1280, 720, 24, "balanced")
    for kind in GAME:
        ways = [("walk", "rock"), ("trot", "rock"), ("gallop", "rock"), ("walk", "rock"), ("gallop", "rock"), ("trot", "rock"), ("walk", "rock")]
        ways += [way for one, two, other in itertools.product(GAITS, ("walk", "gallop"), (False, True)) for way in ((one, "rock"), (two, other))] + [("gallop", "rock")]
        m, f, before = p.char(kind).at(0, 0, 0, rot_z=90), 4, 0
        parts = []
        for k, (gait, stiff) in enumerate(ways):
            first, now = f, pace(m, gait, stiff)
            f, before = ride(m, f, (m.last.get("POS_X", 0) + (27 + k % 5) * (now + before) + 60, 0), gait, stop=k == len(ways) - 1, stiff=stiff), now
            parts.append((first, f, stiff, f"{kind}, {' to '.join(f'{a} {b}' for a, b in ways[max(0, k - 1):k + 1])}"))
        where = places(m, f + 1)[0]
        lows, up = np.stack([low[:, 2] for low, _ in soles(m, f + 1, where)]), {name: track(keys(m[name].d), "POS_Z", f + 1) for name in m.legs.names}
        turns, bends = (np.stack([track(keys(m[name].d), k, f + 1) for name in m.legs.names]) for k in ("ROT_X", "BEND_ANGLE_X"))
        lean = np.degrees([np.arctan2(-where[half][0][:, 0, 2], where[half][0][:, 2, 2]) for name in m.legs.names for half in (name, name + "'")])
        for first, last, stiff, what in parts:
            assert stiff != "rock" or abs(bends[:, min(last, first + 45):last]).max() < .1, f"{what}: straight legs, soon after a ride with knees"
            assert lows[:, first:last + 1].min() > -.3 and (stiff != "rock" or lows[:, first + 12:last + 1].min(0).max() < .15 * m.legs.long), f"{what}: no foot in the ground, and it doesn't hop"
            assert abs(np.diff(lean[:, first:last + 1])).max() < (150 if kind in QUICK else 66) and abs(np.diff(where[m.legs.trunk][1][first:last + 1, 2])).max() < 1.5 and max(abs(np.diff(v[first:last + 1])).max() for v in up.values()) < .4 * m.legs.long, f"{what}: neither legs nor body jump"  # the QUICK ones fold their legs that fast in their usual ride
        assert max(abs(value(keys(m[name].d), f, k)) for name in m.legs.names for k in ("ROT_X", "ROT_Y", "ROT_Z", "POS_X", "POS_Z", "BEND_ANGLE_X")) < .15, f"{kind}: it halts on straight legs, as it stood"
    p = Project("Rock check", 1280, 720, 24, "balanced")
    horse, steve = p.char("horse", saddle="true").at(0, 0, 0, rot_z=90), p.char("human")
    rider, n = Rider(steve, horse), ride(horse, 4, (200, 0), "walk", stiff="rock")
    p.save(Path(tempfile.mkdtemp()))
    assert rider.miss < .2 and np.ptp(np.linalg.norm(places(steve, n)[0]["body"][1] - places(horse, n)[0]["body"][1], axis=1)) < .01, "who rides it leans with its body and holds the reins"


def test_as_in_game():
    """stiff=True: the legs go as in the game, read there: how far the front legs swing and the frames of a stride, walking and running."""
    read = {"horse": (10, 52, 46, 11.3), "camel": (22.5, 42, 22.5, 18), "llama": (11, 86, 80, 11.3), "cow": (28, 32, 80, 11.3), "goat": (28, 32, 80, 11.3), "wolf": (64, 14, 80, 11.3), "polar_bear": (44, 21, 80, 11.3), "pig": (44, 21, 69.5, 13), "chicken": (44, 21, 80, 11.3)}
    p = Project("Stiff check", 1280, 720, 24, "balanced")
    turn = lambda where, name: np.degrees(np.arctan2(-where[name][0][:, 0, 2], where[name][0][:, 2, 2]))  # + is forwards
    for kind in GAME:
        stands = places(p.char(kind).at(0, 0, 0, rot_z=90), 1)[0]
        for gait in GAITS:
            m = p.char(kind).at(0, 0, 0, rot_z=90)
            much = min(1, pace(m, gait, True) * (.45 if kind == "camel" else .3))  # by the game's formula
            swing, frames = {"walk": read[kind][:2], "gallop": read[kind][2:]}.get(gait, (22.5 if kind == "camel" else (45.8 if kind == "horse" else 80.2) * much, (18 if kind == "camel" else 11.32) / much))
            n = round(3.3 * frames)
            assert ride(m, 0, (pace(m, gait, True) * n, 0), gait, start=False, stop=False, stiff=True) == n
            where = places(m, n)[0]
            legs = {name: turn(where, name) for name in m.legs.names}
            assert all(np.allclose(legs[name], turn(where, name + "'"), atol=.01) for name in legs), f"{kind}, {gait}: straight legs"
            for name, a in legs.items():
                back = np.nonzero((a[1:] < 0) & (a[:-1] >= 0))[0]
                times = back + a[back] / (a[back] - a[back + 1])  # when it is below its hip
                assert abs(np.diff(times).mean() / frames - 1) < .04, f"{kind}, {gait}: the stride of {name} takes as long as in the game"
                assert abs(max(abs(a)) - swing * (.624 if kind == "horse" and "back" in name else 1)) < max(1, .04 * swing), f"{kind}, {gait}: {name} swings as far as in the game"
            first, *others = legs.values()
            if kind == "camel":
                assert np.corrcoef(legs["right_back_leg"], legs["right_front_leg"])[0, 1] > .8 and np.corrcoef(legs["right_back_leg"], legs["left_front_leg"])[0, 1] < -.8, "the camel's legs of one side go together"
            else:
                assert all(np.allclose(a / max(abs(a)), sign * first / max(abs(first)), atol=.05) for a, sign in zip(others, (-1, -1, 1))), f"{kind}, {gait}: right hind goes with left front, against the other two"
            assert min(low[:, 2].min() for low, _ in soles(m, n)) > -.15, f"{kind}, {gait}: no foot in the ground"
            assert np.ptp(where[m.legs.trunk][1][:, 2]) < .01 and abs(where[m.legs.trunk][1][0, 2] - stands[m.legs.trunk][1][0, 2]) < .01 and abs(where[m.legs.trunk][0][:, 2, 1]).max() < .001, f"{kind}, {gait}: the body stays as high as it stands, and level"
            if kind == "wolf":
                tail, at = where["tail"]
                tip = at - 8 * tail[:, :, 2] - where["body"][1]
                assert np.allclose(tip[:, 1], 8 * math.sin(math.radians(45)) * np.sin(np.radians(legs["right_back_leg"])), atol=.05) and np.ptp(tip[:, 2]) < .01, "its tail, 8 long and lifted by 45 degrees, swings from side to side as far as its right hind leg swings, to its left while that is back, and its tip stays as high"
            if kind == "camel":
                tip = np.einsum("fji,fj->fi", where["body"][0], -14 * where["tail"][0][:, :, 2])
                assert np.allclose(tip[0], (-5.34, -3.8, -12.37), atol=.02) and abs(tip[:, 0].max() - 5.34) < .1, "its tail, 14 long, hangs 15.94 degrees back and swings 20.94 to each side, to its right while its right hind leg is back"
        rule = {name: 1.03 * abs(np.diff(a)).max() for name, a in legs.items()}  # the last one was the gallop, as far and as quick as in the game; a ride can be a little faster, so that it ends on a whole frame
        m, f, before = p.char(kind).at(0, 0, 0, rot_z=90), 0, 0
        ways = [(gait, True) for gait in ("walk", "trot", "gallop", "walk", "gallop", "trot")] + [way for one, two in itertools.product(GAITS, repeat=2) for way in ((one, False), (two, True))]
        parts = []
        for k, (gait, stiff) in enumerate(ways):  # sets off, every change from a stiff gait and from a usual one into a stiff one, and a halt
            first, now = f, pace(m, gait, stiff)
            f, before = ride(m, f, (m.last["POS_X"] + (20 if stiff else 30) * (now + before), 0), gait, stop=k == len(ways) - 1, stiff=stiff), now
            parts += [(first, f, f"{('usual ', 'stiff ')[ways[k - 1][1]] + ways[k - 1][0] if k else 'standing'} to stiff {gait}")] * stiff
        where = places(m, f + 1)[0]
        for name in m.legs.names:
            for half in (name, name + "'"):
                turns = turn(where, half)
                for first, last, what in parts:
                    assert abs(np.diff(turns[first:last + 1])).max() < rule[name], f"{kind}, from {what}: {half} turns no faster than it can in the game, {abs(np.diff(turns[first:last + 1])).max():.1f} against {rule[name]:.1f} degrees a frame"
        for one, two, *stiff in (("walk", "gallop", False, True), ("gallop", "walk", True, False), ("gallop", "gallop", True, False), ("trot", "gallop", True, True), ("gallop", "trot", False, True)):
            m = p.char(kind).at(0, 0, 0, rot_z=90)
            f = ride(m, 0, (pace(m, one, stiff[0]) * 40 + 60, 0), one, stop=False, stiff=stiff[0])
            f = ride(m, f, (m.last["POS_X"] + pace(m, two, stiff[1]) * 40 + 200, 0), two, stiff=stiff[1])
            where, lows = places(m, f + 1)[0], [low[:, 2] for low, _ in soles(m, f + 1)]
            assert max(abs(np.diff(turn(where, half))).max() for name in m.legs.names for half in (name, name + "'")) < {"pig": 90, "chicken": 150}.get(kind, 60), f"{kind}, {one} {two} {stiff}: no leg jumps"
            assert np.min(lows) > -.3 and max(abs(low[f]) for low in lows) < .01 and abs(np.diff(where[m.legs.trunk][1][:, 2])).max() < 1.5, f"{kind}, {one} {two} {stiff}: no foot in the ground, and the body doesn't jump"
            assert max(abs(value(keys(m[name].d), f, k)) for name in m.legs.names for k in ("ROT_X", "ROT_Y", "ROT_Z", "POS_X", "POS_Z", "BEND_ANGLE_X")) < .1, f"{kind}, {one} {two} {stiff}: it halts on straight legs"
    spider = p.char("spider").at(0, 0, 0, rot_z=90)
    n = cycle(spider, 0, (104, 0), 2.6, stiff=True)
    where = places(spider, n)[0]
    legs = [where[f"leg_{k}"] for k in range(1, 9)]
    tips = np.stack([at + turn @ (16 if k < 4 else -16, 0, 0) - where[None][1] for k, (turn, at) in enumerate(legs)])
    assert .9 < tips[..., 2].min() < 1.1 and 5 < tips[..., 2].max() < 6 and np.allclose(np.ptp(tips[..., 0], 1), 8.5, atol=1) and np.allclose(tips[:4, :, 0], tips[[7, 6, 5, 4], :, 0], atol=.01), "a spider rows with straight legs, left and right together, and its feet are on the ground or over it"
    for ks, tip in ((dict(rot_z=80), (0, -5.66, -5.66)), (dict(rot_x=20, rot_z=80), (-2.69, -5.65, -4.98)), (dict(pos_x=5, pos_y=-6, pos_z=3), (5, -7.78, .71))):  # as in a real export
        wolf = p.char("wolf")
        wolf["tail"].key(0, **ks)
        (turn, at), stood = places(wolf, 1)[0]["tail"], places(p.char("wolf"), 1)[0]["tail"][1]
        assert np.allclose(at - 8 * turn[:, :, 2] - stood, tip, atol=.01), f"a tail that hangs aslant turns and moves along its own directions: {ks}"
    horse, steve, sheep = p.char("horse", saddle="true").at(0, 0, 0, rot_z=90), p.char("human"), p.char("sheep").at(0, 0, 0, rot_z=90)
    rider, n = Rider(steve, horse), ride(horse, 4, (300, 0), "gallop", stiff=True, on="mob/horse/soft")
    p.save(Path(tempfile.mkdtemp()))
    assert rider.miss < .2 and np.ptp(np.linalg.norm(places(steve, n)[0]["body"][1] - places(horse, n)[0]["body"][1], axis=1)) < .01, "who rides it sits still and holds the reins"
    for who, stiff in ((p.char("strider"), "rock"), (horse, "yes"), (sheep, True), (sheep, "rock")):
        try:
            ride(who, n, (900, 0), stiff=stiff)
        except ValueError:
            continue
        raise AssertionError(f"there is no stiff={stiff} for it")


def test_curve():
    """A ride in bends: the hooves do what they do in the same ride on a straight line, but beside the way; the mob leans into the bend, and who rides it goes with it."""
    p = Project("Curve check", 1280, 720, 24, "balanced")

    def ahead(m, *steps):
        """Points before a mob and beside its line: units forwards, units aside."""
        c, s = math.cos(a := math.radians(m.last.get("ROT_Z", 0))), math.sin(a)
        return [(m.last["POS_X"] + f * s + b * c, m.last["POS_Y"] + f * c - b * s) for f, b in steps]

    def ways(m, r):
        """It sets off into a bend, goes on in another gait to and fro, and then straight on to a halt."""
        yield "trot", ahead(m, (.6 * r, 0), (1.3 * r, .3 * r), (1.6 * r, r))
        yield "gallop", ahead(m, (1.3 * r, .3 * r), (2.6 * r, -.3 * r))
        yield "walk", ahead(m, (130, 0))[0]
    turned = lambda turn: np.degrees(np.arccos(np.clip((np.einsum("fij,fij->f", turn[1:], turn[:-1]) - 1) / 2, -1, 1)))
    for kind, stiff in (("horse", False), ("cow", False), ("chicken", False), ("ravager", False), ("polar_bear", "rock"), ("camel", True)):
        m, twin = (p.char(kind, **({"saddle": "true"} if kind == "horse" else {})).at(0, 0, 0, rot_z=90) for _ in range(2))
        rider, f, line, what = Rider(p.char("human"), m) if kind == "horse" else None, 0, [], f"{kind}, stiff={stiff}"
        for gait, to in ways(m, max(90, 22 * pace(m, "gallop", stiff))):
            first, halt, x = f, gait == "walk", np.array((m.last["POS_X"], m.last["POS_Y"]))
            f = ride(m, first, to, gait, stop=halt, stiff=stiff)
            line.append(np.transpose(m.going["course"](np.arange(0 if first else -30, (long := m.going["course"].long) + 30 * halt, .25))[:2]))
            assert np.linalg.norm(np.array(to if halt else to[-1]) - (m.last["POS_X"], m.last["POS_Y"])) < .1 and long >= np.linalg.norm(to - x if halt else to[-1] - x) - .1, f"{what}: it gets there"
            assert ride(twin, first, (twin.last["POS_X"] + long, 0), gait, stop=halt, stiff=stiff) == f, f"{what}: a bent way takes as long as a straight one"
        where, there = places(m, f + 1)[0], places(twin, f + 1)[0]
        turn = where[None][0]
        face, lean = np.unwrap(np.arctan2(turn[:, 0, 1], turn[:, 1, 1])), np.degrees(np.arcsin(turn[:, 2, 0]))
        assert np.degrees(abs(np.diff(face, 2))).max() < .6 and abs(np.diff(lean)).max() < 2.1, f"{what}: no kink in its way, and it leans over smoothly"
        if stiff is True:
            assert not lean.any(), "in the game it doesn't lean"
        else:
            assert lean.max() > 10 and lean.min() < -7 and abs(lean).max() <= 20 and np.corrcoef(lean, np.gradient(face))[0, 1] < -.7, f"{what}: it leans into the bend"
        for name in m.legs.names:
            now, once = (box(o, f + 1, name, w)[:, [0, 1, 4, 5]] for o, w in ((m, where), (twin, there)))
            assert now[..., 2].min() > (-.15 if stiff is True else -.03), f"{what}: {name} goes into the ground"
            assert max((turned(where[half][0]) - turned(there[half][0])).max() for half in (name, name + "'")) < 8, f"{what}: {name} jumps"
            if stiff is True:
                continue
            low = once[1:, :2, 2].argmin(1)  # the edge on the ground: on a straight line both of its corners, in a bend one
            step = [np.linalg.norm(np.diff(v[..., :2], axis=0), axis=2) for v in (now, once)]
            down = (once[1:, :2, 2].min(1) < .02) & (once[:-1, :2, 2].min(1) < .02) & (once[:-1, :2, 2].argmin(1) == low)
            slides = np.minimum(*(step[0][np.arange(f), low + k] for k in (0, 2))) - step[1][np.arange(f), low]
            assert down.mean() > .15 and slides[down].max() < .15, f"{what}: {name} slides"
            off = np.linalg.norm(now[1:][down].mean(1)[:, None, :2] - np.concatenate(line), axis=2).min(1)
            assert abs(off - abs(once[1:][down].mean(1)[:, 1])).max() < 1, f"{what}: {name} stands as far beside the way as beside a straight one"
        if rider:
            p.save(Path(tempfile.mkdtemp()))
            who, body = places(rider.who, f + 1)[0], where["body"]
            assert rider.miss == 0, "both hands stay on the reins"
            for side, k in (("right", -1), ("left", 1)):
                foot = np.einsum("fji,fj->fi", body[0], np.add(*(who[f"{side}_leg'"][1], who[f"{side}_leg'"][0] @ (0, 0, -12))) - body[1])
                assert np.ptp(foot, 0).max() < 1 and foot[0, 0] * k > 7, "his feet stay in the stirrups"
            looks = np.unwrap(np.arctan2(who["head"][0][:, 0, 1], who["head"][0][:, 1, 1])) - face
            assert np.degrees(np.ptp(looks)) > 20 and np.corrcoef(looks, np.gradient(face))[0, 1] > .7, "his head turns into the bend"
    spider = p.char("spider").at(0, 0, 0)
    n = cycle(spider, 0, ahead(spider, (60, 10), (110, 50), (170, 60)), 3) + 1
    where = places(spider, n)[0]
    for k in range(1, 9):
        c = box(spider, n, f"leg_{k}", where)
        low, foot = c[..., 2].min(1), where[f"leg_{k}'"][1] + where[f"leg_{k}'"][0] @ (16 if k < 5 else -16, 0, 0)
        down = (low[1:] < .05) & (low[:-1] < .05)
        assert low.min() > -.1 and down.mean() > .2 and np.linalg.norm(np.diff(foot[:, :2], axis=0), axis=1)[down].max() < .15, f"leg {k} of the spider stands still in a bend"
    for bad in (lambda m: ride(m, 0, [(0, 60), (30, 60)]), lambda m: ride(m, 0, [(0, 100), (0, 100)]), lambda m: cycle(m, 0, [(0, 20), (20, 20)], 3)):
        try:
            bad(p.char("spider" if "cycle" in bad.__code__.co_names else "horse").at(0, 0, 0))
        except ValueError:
            continue
        raise AssertionError("too sharp a bend, or no way at all")


def test_jump():
    """A jump between two rides: hooves stand still before and after it, nothing touches the fence, the body flies on a parabola, nothing jerks where the rides meet it, and who rides goes with it."""
    p, runs = Project("Jump check", 1280, 720, 24, "balanced"), []
    for kind, stiff, gait, high, deep in (("horse", False, "gallop", 16, 4), ("horse", "rock", "gallop", 16, 16), ("horse", True, "gallop", 16, 4), *((kind, False, "gallop", 16, 4) for kind in SEATS.keys() - {"horse", "spider", "zombie"}),
                                          ("camel", "rock", "trot", 24, 4), ("cow", False, "trot", 16, 16)):
        m = p.char(kind, **({"saddle": "true"} if kind == "horse" else {})).at(0, 0, 0, rot_z=90)
        rider, far = Rider(p.char("human"), m), 16 * pace(m, gait, stiff)
        first = ride(m, 0, (far, 0), gait, start=False, stop=False, stiff=stiff)
        end = jump(m, first, (far + 170, 0), high, deep, on="mob/horse/gallop" if kind == "horse" else None)
        n = ride(m, end, (m.last["POS_X"] + far, 0), gait, stop=False, stiff=stiff) + 1
        runs.append((f"{kind}, stiff={stiff}, {gait}", m, rider, stiff, np.array([(x, z) for x in np.linspace(-deep / 2, deep / 2, 9) + far + 170 for z in np.linspace(0, high, 9)]), first, end, n))
    p.save(Path(tempfile.mkdtemp()))
    assert {"jump", "land"} <= {t["name"] for t in p.data["timelines"]}, "a horse has the game's own sounds for it"
    turned = lambda turn: np.degrees(np.arccos(np.clip((np.einsum("fij,fij->f", turn[1:], turn[:-1]) - 1) / 2, -1, 1)))
    for what, m, rider, stiff, fence, first, end, n in runs:
        where, who, parts, joins, lows = places(m, n)[0], places(rider.who, n)[0], body_of(m)[1], [first - 1, first, end - 1, end], []
        x, z = where[m.legs.trunk][1][:, ::2].T
        assert .95 * np.diff(x)[:first].min() < np.diff(x).min() and np.diff(x).max() < 1.05 * np.diff(x)[:first].max(), f"{what}: it stays as fast as it is"
        assert stiff is True or abs(np.diff(z, 2))[np.array(joins) - 1].max() < 1.5, f"{what}: its body doesn't jerk where a ride meets the jump"
        for low, which in soles(m, n, where):
            step, down = np.linalg.norm(np.diff(low[:, :2], axis=0), axis=1), (low[1:, 2] < .02) & (low[:-1, 2] < .02) & (which[1:] == which[:-1])
            assert low[:, 2].min() > -.03, f"{what}: a hoof goes into the ground"
            assert stiff is True or m.legs.kind in (*QUICK, *STIFF) or step[down].max() < .5, f"{what}: a hoof that stands slides"  # those do in every ride
            lows.append(low[:, 2])
        air = np.flatnonzero(np.min(lows, 0)[first:end] > .1) + first
        air = max(np.split(air, np.flatnonzero(np.diff(air) > 1) + 1), key=len)
        assert len(air) > 11 and np.allclose(np.diff(z[air[2]:air[-1]], 2), -.77 if stiff is True else -.27, atol=.01), f"{what}: it doesn't fly on a parabola"
        turns = np.array([turned(where[half][0]) for name in m.legs.names for half in (name, name + "'")])
        assert turns[:, joins].max() < 1.7 * turns[:, :first].max(), f"{what}: a leg jerks where a ride meets the jump"
        boxes = [four for name in parts if parts[name].get("shapes") and name not in m.legs.names for four in outlines(m, n, name, where)]
        for name in m.legs.names:
            (_, low, back), (_, top, front) = (parts[name]["shapes"][0][k] for k in ("from", "to"))
            joint = parts[name].get("bend", {}).get("offset", 0)
            boxes += [np.stack([(at + turn @ (0, z, y))[:, ::2] for y, z in ((a, back), (b, back), (b, front), (a, front))], 1) for (turn, at), a, b in ((where[name], joint, top), (where[name + "'"], low, joint))]
        assert not any(within(np.tile(fence, (n, 1, 1)), four).any() for four in boxes), f"{what}: it touches what it jumps over"
        assert min(apart(a, b).min() for name in ("head", "neck") if parts.get(name, {}).get("shapes") for a in outlines(m, n, name, where) for b in outlines(rider.who, n, "head", who)) > 0, f"{what}: its rider's head is in its own"
        if m.legs.kind == "horse":
            body, middle = where["body"]
            assert rider.miss < .1, "both hands stay on the reins"
            for side, k in (("right", -1), ("left", 1)):
                foot = np.einsum("fji,fj->fi", body, np.add(*(who[f"{side}_leg'"][1], who[f"{side}_leg'"][0] @ (0, 0, -12))) - middle)
                assert np.ptp(foot, 0).max() < 1 and foot[0, 0] * k > 7, "his feet stay in the stirrups"
    m = p.char("horse").at(0, 0, 0, rot_z=90)
    end = ride(m, 0, (99, 0), start=False, stop=False)
    for wrong, why in (((end, (400, 0), 60), "at the most"), ((end, (150, 0)), "at least"), ((end, (400, 30)), "beside"), ((end, (50, 0)), "behind"), ((end - 1, (400, 0)), "first ride")):
        try:
            jump(m, *wrong)
        except ValueError as e:
            assert why in str(e), e
            continue
        raise AssertionError(f"too high, too short a way, not on its way, or not out of a ride: {wrong}")


def test_mount():
    def film(getting_on):
        p = Project("Mount check", 1280, 720, 24, "balanced")
        horse, steve = p.char("horse", saddle="true").at(0, 0, 0, rot_z=-90), p.char("human")
        (x, y), turn = beside(horse)
        on = 40
        if getting_on:
            steve.at(x, y + 23, 0, rot_z=turn)
            assert walk(steve, 0, (x, y)) < on
        off = ride(horse, on + MOUNT, (-200, 0), "trot") + 6
        before = {name: dict(o.d["keyframes"]) for name, o in steve.parts.items()}
        Rider(steve, horse, **(dict(on=on, off=off) if getting_on else {}))
        end = walk(steve, off + MOUNT, (-200, 60)) if getting_on else off + MOUNT
        if getting_on:
            steve["head"].key(end, rot_z=40)  # a pose of afterwards does not show while he sits
        p.folder("the film goes on").at(frame=end)
        p.save(Path(tempfile.mkdtemp()))
        return p, horse, steve, on, off, end, before
    p, horse, steve, on, off, end, before = film(True)
    n = end + 1
    assert all(steve[name].d["keyframes"].get(f) == v for name, ks in before.items() for f, v in ks.items() if int(f) < on), "what he did before is as it was keyed"
    where, sitting, saddle = places(steve, n)[0], places(film(False)[2], n)[0], places(horse, n)[0]
    for part, (turn, at) in sitting.items():
        assert np.allclose(where[part][1][on + MOUNT:off + 1], at[on + MOUNT:off + 1], atol=.02) and np.allclose(where[part][0][on + MOUNT:off + 1], turn[on + MOUNT:off + 1], atol=.01), f"he sits as without on and off: {part}"
    ends = {name: where[name + "'"][1] - where[name + "'"][0][:, :, 2] * long for name, long in dict(right_leg=12, left_leg=12, right_arm=10, left_arm=10, head=-4).items()}
    ends["left_leg"] -= saddle["body"][1] * (0, 0, 1)  # in the stirrup it goes up and down with the horse
    for name, spot in ends.items():
        step = np.linalg.norm(np.diff(spot, axis=0), axis=1)
        assert max(step[on:on + MOUNT].max(), step[off:off + MOUNT].max()) < 7, f"no jump: {name}"
        assert max(step[f] for f in (on - 1, on, on + MOUNT - 1, on + MOUNT, off, off + MOUNT - 1)) < .5, f"one goes over into the other: {name}"
    for name, frames in (("right_leg", (range(on, on + 11), range(off + MOUNT - 10, off + MOUNT + 1))), ("left_leg", (range(on + 11, on + MOUNT), range(off + 1, off + MOUNT - 10)))):
        assert all(np.ptp(ends[name][list(r)], 0).max() < .05 for r in frames), "the foot on the ground doesn't slide, nor the one in the stirrup"
    (turn, at), leg = saddle["body"], box(steve, n, "right_leg")
    for begins, way in ((on, 1), (off + MOUNT, -1)):
        for f in (begins + way * i for i in range(MOUNT - 7)):  # before he sinks into the seat
            foot, hip = leg[f, [0, 1, 4, 5]], leg[f, [2, 3, 6, 7]]  # of a leg that is straight; the lower half of it is real
            q = (np.concatenate([foot, (foot + hip) / 2]) - at[f]) @ turn[f]
            assert ((q[:, 2] > 5.1) | (abs(q[:, 0]) > 5)).all(), "his leg swings clear of the horse's back"
    for name in ("right_leg", "left_leg", "right_arm", "left_arm"):
        assert min(k.get("BEND_ANGLE_X", 0) for k in steve[name].d["keyframes"].values()) >= 0, "knees and elbows bend one way"
    for o in (steve, *steve.parts.values()):
        ks = [(f, v) for f, v in keys(o.d) if on <= f <= off + MOUNT]
        assert all(abs(a[1].get(k, 0) - b[1].get(k, 0)) < 60 for a, b in zip(ks, ks[1:]) for k in ("ROT_X", "ROT_Y", "ROT_Z")), "nothing spins between two frames"
    neck, tail = saddle["neck"][0][on:on + MOUNT + 1, :, 1], -saddle["tail"][0][on:on + MOUNT + 1, :, 2]
    assert neck[8, 1] > .2 > .01 > np.ptp(neck[:, 2]), "the horse looks round at him, and doesn't lay its neck over"  # it looks to -X, he stands at +Y
    assert min(tail[13, 1], -tail[18, 1]) > .1 > .01 > np.ptp(tail[:, 2]), "its tail swings to one side and to the other, as high as it hangs"
    knees = np.array([[value(keys(horse[name].d), f, "BEND_ANGLE_X") for f in range(n)] for name in horse.legs.names])
    assert knees[:, [*range(on + 21), on + MOUNT, *range(off - 6, n)]].max() < .1 and 8 < knees[:, on:on + MOUNT].min(0).max() < 15, "the horse stands on straight legs, and gives a little when he sits down"
    assert all(abs(low[[*range(on + MOUNT), *range(off, n)], 2]).max() < .04 for low, _ in soles(horse, n)), "and keeps its hooves on the ground"

    def wrong(mount="horse", start=on + MOUNT, aside=0, **more):
        p = Project("Mount check", 1280, 720, 24, "balanced")
        horse = p.char(mount, **more).at(0, 0, 0)
        (x, y), turn = beside(horse)
        steve = p.char("human").at(x + aside, y, 0, rot_z=turn)
        ride(horse, start, (0, 200), "trot")
        Rider(steve, horse, on=on)
        p.save(Path(tempfile.mkdtemp()))
    wrong(saddle="true")
    for bad in (dict(mount="cow"), dict(), dict(saddle="true", start=on + 9), dict(saddle="true", aside=9)):
        try:
            wrong(**bad)
        except ValueError:
            continue
        raise AssertionError(f"no way up, no stirrups, a horse that goes, or he stands too far away: {bad}")


def test_mounts():
    def film(kind, riders=1, on=20, second=20, sets_off=0):
        p = Project("Mounts check", 1280, 720, 24, "balanced")
        mob, who = p.char(kind).at(30, 10, 0, rot_z=-90), []
        off = ride(mob, 20 + (sets_off or takes(mob)), (-20, 10), "walk") + 4
        for i in range(riders):
            steve = p.char("human")
            (x, y), turn = beside(mob, 0, i > 0)
            steve.at(x, y, 0, rot_z=turn)
            Rider(steve, mob, **(dict(on=second if i else on, off=off) if on else {}))
            who.append(steve)
            if on:
                walk(steve, off + takes(mob), (40 * i - 30, 90))
        p.folder("the film goes on").at(frame=off + takes(mob) + 30)
        p.save(Path(tempfile.mkdtemp()))
        return mob, who, on, off, off + takes(mob) + 31

    # in which frames a hand stays where it is on the mount, and a foot on the ground
    low = dict(left_hand=(8, 16), right_hand=(8, 11), left_foot=(0, 10), right_foot=(0, 9))
    for kind, riders, holds in (("pig", 1, low), ("wolf", 1, low), ("strider", 1, dict(left_hand=(15, 23), right_hand=(15, 20), left_foot=(0, 6), right_foot=(0, 6))),
                                ("camel", 2, dict(left_hand=(35, 38), right_hand=(34, 37), left_foot=(0, 27), right_foot=(0, 34)))):
        mob, who, on, off, n = film(kind, riders)
        long, (body, at), begins = takes(mob), places(mob, n)[0][SEATS[kind][0]], [(on, 1), (off + takes(mob), -1)]
        for i, (steve, sits) in enumerate(zip(who, film(kind, riders, on=0)[1])):
            where, sitting = places(steve, n)[0], places(sits, n)[0]
            assert all(np.allclose(a[on + long:off + 1], b[on + long:off + 1], atol=.02) for name in where for a, b in zip(where[name], sitting[name])), f"he sits as without on and off: {kind} {i}"
            for name, limb, deep in (("left_hand", "left_arm", 10), ("right_hand", "right_arm", 10), ("left_foot", "left_leg", 12), ("right_foot", "right_leg", 12), ("head", "head", 0)):
                turn, spot = where[limb + "'"]
                spot = spot - turn[:, :, 2] * deep
                step = np.linalg.norm(np.diff(spot, axis=0), axis=1)
                assert max(step[on:on + long].max(), step[off:off + long].max()) < 7, f"no jump: {kind} {i} {name}"
                assert max(step[f] for f in (on - 1, on, on + long - 1, on + long, off, off + long - 1)) < 1, f"one goes over into the other: {kind} {i} {name}"
                spot = np.einsum("fji,fj->fi", body, spot - at) if "hand" in name else spot
                for begin, way in begins if name in holds else ():
                    held = [begin + way * f for f in range(holds[name][0], holds[name][1] + 1)]
                    assert np.ptp(spot[held, :2], 0).max() < .06, f"it stays where it holds or stands: {kind} {i} {name}"
            meanwhile = [*range(on, on + long + 1), *range(off, off + long + 1)]
            assert min(box(steve, n, f"{side}_leg", where)[meanwhile, :, 2].min() for side in ("left", "right")) > -.75, f"no foot in the ground: {kind} {i}"
            for name in (None, *steve.parts):
                turn = where[name][0]
                assert np.trace(turn[1:] @ turn[:-1].transpose(0, 2, 1), axis1=1, axis2=2)[on:off + long].min() > 2, f"nothing turns more than 60 degrees from one frame to the next: {kind} {i} {name}"
        for name in mob.legs.names if kind == "camel" else ():
            leg = box(mob, n, name)[..., 2]
            low = np.minimum(leg[:, [0, 1, 4, 5]], (leg[:, [0, 1, 4, 5]] + leg[:, [2, 3, 6, 7]]) / 2).min(1)  # its hoof and its knee
            assert low[meanwhile].min() > -.3 and abs(low[[on, on + 17, on + 35, on + 60, on + long]]).max() < .1, "its feet stay on the ground, or its shins"
        for (x, y, z) in itertools.product(*zip(*(body_of(mob)[1]["body"]["shapes"][0][k] for k in ("from", "to")))) if kind == "camel" else ():
            assert (at + body @ (x, z, y))[meanwhile, 2].min() > -.3, "it lies on the ground, not in it"
        if kind == "camel":
            assert at[on + 40, 2] < 8 < 20 < at[on, 2] == at[on + long, 2], "it lies down, and stands again"
            back = body[on:on + long, 2, 1]
            assert back[12] < -.2 and back[70] < -.2 < .1 < back[81], "in front first, both times; and then he is thrown back"
    for bad in (dict(second=60, riders=2), dict(sets_off=60)):
        try:
            film("camel", **bad)
        except ValueError:
            continue
        raise AssertionError(f"it lies down for one of them while the other one climbs, or goes on its way: {bad}")


def test_server():
    assert "Posing" in server.guide() and "rot_x=-90" in server.guide("posing")
    assert "arms" in server.catalog("mob", "villager") and "Hamlet" in server.catalog("scenery")
    ask = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, {"jsonrpc": "2.0", "method": "notifications/initialized"},
           {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 3, "method": "nope"}]
    r = subprocess.run([sys.executable, "-m", "mineimator.server"], input="\n".join([*map(json.dumps, ask), "not json"]) + "\n", capture_output=True, text=True, timeout=30)
    got = [json.loads(line) for line in r.stdout.splitlines()]
    assert [g.get("id") for g in got] == [1, 2, 3, None] and "error" in got[2] and got[3]["error"]["code"] == -32700, r.stdout + r.stderr
    assert {t["name"] for t in got[1]["result"]["tools"]} == {"doctor", "guide", "catalog", "projects", "build", "check", "preview", "render", "status", "stop"}
    assert {t["name"] for t in got[1]["result"]["tools"] if not t["annotations"]["readOnlyHint"]} == {"build", "preview", "render", "stop"}, "programs may run what only reads without asking"


def test_strider_seat():
    """Whoever rides a strider has his legs on its head in every frame, be they thick or thin: no gap under them, and they don't sink in."""
    p, rides = Project("Strider check", 1280, 720, 24, "balanced"), []
    for kind, variant in (("piglin", "zombified_piglin"), ("human", "steve"), ("skeleton", "stray"), ("piglin", "piglin_baby")):
        for gait in (None, "trot", "gallop"):
            strider, who = p.char("strider").at(0, 0, 0, rot_z=90), p.char(kind, variant=variant)
            Rider(who, strider)
            rides.append((strider, who, ride(strider, 0, (pace(strider, gait) * 30, 0), gait) if gait else 1, f"{variant}, {gait or 'stands'}"))
    p.save(Path(tempfile.mkdtemp()))
    for strider, who, n, name in rides:
        (head, middle), top = places(strider, n)[0]["head"], body_of(strider)[1]["head"]["shapes"][0]["to"][1]
        for leg in ("right_leg", "left_leg"):
            low = np.einsum("fji,fcj->fci", head, box(who, n, leg) - middle[:, None])[..., 2].min(1) - top
            assert -.1 < low.min() and low.max() < -.01, f"{name}: his {leg} is {low.min():.2f} to {low.max():.2f} over the strider's head"


def test_wield():
    """The tip of a spear leads in every hold, the shaft stays in the fist from one to the next, and the left hand mirrors the right one."""
    p, (y, x) = Project("Wield check", 1280, 720, 24, "balanced"), np.nonzero(np.array(Image.open(assets_dir() / "textures/item/iron_spear_in_hand.png").convert("RGBA"))[..., 3])
    dots, tip, butt = np.column_stack((x / 2 - 7.75, 0 * x, 15.75 - y / 2)) * (1.7, .85, 1.7), (x + y).argmin(), (x + y).argmax()  # 32 dots a side, the tip in the upper left corner
    for who in ("zombie", "human"):
        spots = []
        for side, m in (("right", 1), ("left", -1)):
            mob = p.char(who)
            spear = held(mob, "iron_spear", side)
            assert wield(spear, 0, "rest") == 0 and wield(spear, 10, "charge") == 25 and wield(spear, 30, "rest") == 36 and wield(spear, 40, "stab") == 59, "as long as in the game"
            assert wield(spear, 62, "low") == 68 and wield(spear, 70, "upright") == 76
            (turn, at, _), (arm, shoulder) = stand(p, spear.d, 77), places(mob, 77)[0][f"{side}_arm'"]
            spots.append((at[:, None] + np.einsum("fij,pj->fpi", turn, dots)) * (m, 1, 1))
            fist = (shoulder + arm @ (0, 0, body_of(mob)[1][f"{side}_arm"]["shapes"][0]["from"][1] + 1)) * (m, 1, 1)
        assert np.allclose(*spots, atol=.01), f"{who}: the left hand is the mirror of the right one"
        off, way = np.linalg.norm(spots[1] - fist[:, None], axis=2).min(1), spots[1][:, tip] - spots[1][:, butt]
        up = np.degrees(np.arctan2(way[:, 2], way[:, 1]))
        assert off.max() < 2, f"{who}: the spear is {off.max():.1f} from the fist at frame {off.argmax()}"
        assert way[:69, 1].min() > 20 and way[69:, 1].min() > 5, f"{who}: the tip doesn't lead at frame {way[:, 1].argmin()}"
        assert np.allclose(up[[0, 10, 36, 40, 59]], 44, atol=1.5) and np.allclose(up[[25, 30, 45, 50]], 4, atol=1.5) and up[41] < -30 and abs(up[68]) < 1 and abs(up[76] - 80) < 1, f"{who}: aslant at rest, level in the charge, the thrust and low, drawn back before the thrust, upright at the end: {up.round()}"
        assert way[76, 0] < 0 < way[68, 0], f"{who}: upright it leans outwards, away from a rider's leg, else inwards"
    for spear, way in ((spear, "throw"), (held(mob, "iron_sword"), "rest")):
        try:
            wield(spear, 80, way)
        except ValueError:
            continue
        raise AssertionError("wield() a sword, or in a way there is not")


def test_version():
    """A release changes the version in four files: pyproject.toml, __init__.py, both install examples of the README and server.json."""
    project, readme, registry = ((Path(__file__).parent.parent / f).read_text(encoding="utf-8") for f in ("pyproject.toml", "README.md", "server.json"))
    registry = json.loads(registry)
    assert f'\nversion = "{__version__}"\n' in project and all(f"mineimator-mcp@{__version__}{after}" in readme for after in ("\n", '"')), f"not everywhere {__version__}"
    assert {registry["version"], registry["packages"][0]["version"]} == {__version__}, f"server.json is not {__version__}"
    assert f"<!-- mcp-name: {registry['name']} -->\n" in readme and len(registry["description"]) <= 100, "the registry would refuse it"


def test_floating():
    """A path is drawn one unit lower than grass: at grass height Steve floats over it. Right are one lower, a land raised by one, grass, and hopping across."""
    with tempfile.TemporaryDirectory() as folder:
        land = Land.flat(-8, -8, 8, 8)
        for x, name in ((-8, "dirt_path"), (-4, "farmland"), (0, "soul_sand")):  # each four wide, then grass
            land.b[63 - land.y0, :, x - land.x0:x + 4 - land.x0] = land.id({"Name": f"minecraft:{name}"})
        land.save(Path(folder))
        for x, z, up, found in ((-6, 0, 0, "dirt_path"), (-6, -1, 0, ""), (-6, 0, 1, ""), (-6, 1, 1, "dirt_path"), (-2, 0, 0, "farmland"), (2, 0, 0, ""), (6, 0, 0, ""), (-6, "hop", 0, ""), (20, 0, 0, "dirt_path"), (20, -1, 0, "")):
            p = Project("floating")
            p.world(Path(folder), (-8, 60, -8), (8, 70, 8), (0, 64 - up / 16, 0))
            p.block("dirt_path", (19, -1, -1), (2, 2, 1))  # a plain block too
            steve = p.char("human", "Steve").at(x * 16, 0, -1 if z == "hop" else z)
            if z == "hop":
                steve.key(12, pos_z=3).key(24, pos_z=-1)
            p.camera().look(0, (0, 200, 30), (0, 0, 16)).key(24)
            got = [line for line in check.project(p.data)[1] if "floats" in line]
            assert len(got) == bool(found) and all(line.startswith(f"frames 0-24: Steve floats 1 unit over the {found},") for line in got), (x, z, up, got)


STEADY = (  # what ride() makes of a steady ride: animal, gait, frames, and the angles of the three segments of a hind and a front leg in them
    ("horse", "walk", (3, 9, 18), [(-45.9, -0.3, -34.4), (-22.0, 37.4, 12.9), (-28.8, -3.5, -2.1), (27.1, -8.6, -6.5), (9.6, 3.5, 7.5), (-0.8, -36.8, -34.5)]),
    ("camel", "trot", (2, 8, 14), [(-47.9, 6.5, -27.9), (-12.8, 36.9, 17.2), (-33.6, -8.3, -48.0), (19.0, 8.6, 16.4), (-4.0, -35.3, -39.3), (41.8, -7.3, -22.0)]),
    ("cow", "gallop", (2, 7, 12), [(-3.8, 62.3, 19.8), (-64.1, -38.3, -68.6), (-15.1, 40.0, -4.4), (77.8, 42.7, 1.0), (43.8, -11.4, 3.8), (37.7, -52.3, -75.3)]),
)


def joints_places(mob, name, n):
    """A leg with one more joint in the first n frames, in the scene: how its pieces are turned and where they begin, and the four corners of the sole."""
    l1, l2, l3 = LONG[mob.legs.kind]["front" if "front" in name else "back"]
    joint, (half, wide) = dict(part="lower", axis="x"), (mob.legs.legs[0][5][1], mob.legs.parts[name]["shapes"][0]["to"][0])
    leg = {"upper": dict(owner=None, position=(0, 0, 0), bend=dict(joint, offset=-l1, invert="back" in name)), "lower": dict(owner="upper", position=(0, -l1 - l2 / 2, 0), bend=dict(joint, offset=-l2 / 2))}
    where = places(mob.joints.o[name], n, leg)[0]
    turn, at = where["lower'"]
    return where, np.stack([at + turn @ (x, y, -l2 / 2 - l3) for x in (-wide, wide) for y in (-half, half)], 1)


def test_joints():
    """ride() gives a horse legs with one more joint: the steady ones as they were when they were measured, no snap from standing to standing, hooves that stay put, and the mob's own legs back where it goes without knees."""
    names = "left_back_leg", "right_front_leg"
    p = Project("Joints check")
    llama = p.char("llama").at(0, 0, 0, rot_z=90)
    end = ride(llama, ride(llama, 0, (100, 0), "trot", stop=False), (160, 0), "walk", stiff=True)
    with tempfile.TemporaryDirectory() as folder:
        p.save(folder)
    for o in llama.joints.o.values():
        assert keys(o.d)[-1][1]["VISIBLE"] and max(abs(value(keys(o[part].d), end, k)) for part in ("upper", "lower") for k in ("ROT_X", "BEND_ANGLE_X")) < .1, "it stands, and its legs are as they were in the middle of the trot"

    for kind, gait, frames, want in STEADY:
        mob = Project("Joints check").char(kind).at(0, 0, 0, rot_z=90)
        ride(mob, 0, (pace(mob, gait) * _gait(mob, gait)[2] * 2, 0), gait, start=False, stop=False)
        mob.joints.swing()
        got = [mob.joints.poses[name][f] for name in names for f in frames]
        assert np.allclose(got, want, atol=2), f"{kind}, {gait}: {np.round(got, 1).tolist()}"

    wolf, x, f = Project("Joints check").char("wolf").at(0, 0, 0, rot_z=90), 0, 0  # over a change of gait a leg is in the air for long: it folds, and reaches out only at the end
    for gait, strides in (("gallop", 3), ("trot", 4)):
        x += pace(wolf, gait) * _gait(wolf, gait)[2] * strides
        f = ride(wolf, f, (x, 0), gait, stop=gait == "trot")
    wolf.joints.swing()
    for name in wolf.legs.names:
        way = np.array([wolf.joints.poses[name][k] for k in range(f + 1)])
        ahead = (way[:, 0] > 40) & (way[:, 1] > 15)
        assert not any(ahead[k:k + 8].all() for k in range(f - 6)), f"{name} hangs stretched out ahead"
        assert abs(np.diff(way[-4:], axis=0)).max() < 3, f"{name} still moves when the body all but stands"

    p = Project("Joints check")
    horse, foal, f, x = p.char("horse").at(0, 0, 0, rot_z=90).key(4), p.char("horse", variant="horse_white_baby").at(0, 60, 0, rot_z=90), 4, 0
    for gait, strides, how in (("walk", 2, dict(stop=False)), ("gallop", 3, dict(start=False)), ("walk", 2, dict(stiff=True))):
        x, begun = x + pace(horse, gait) * _gait(horse, gait)[2] * strides, f
        f = ride(horse, f, (x, 0), gait, **how)
    ride(foal, 0, (60, 60), "walk")
    with tempfile.TemporaryDirectory() as folder:
        first, again = (Path(p.save(folder)).read_text(encoding="utf-8") for _ in range(2))
    assert first == again, "saved twice it is the same film"
    assert not hasattr(foal, "joints"), "a foal has other legs"
    shown = lambda t: track(keys(t.d), "VISIBLE", f + 1, True) > .5
    for name, o in horse.joints.o.items():
        where, sole = joints_places(horse, name, begun + 1)
        turn = np.degrees(np.unwrap([np.arctan2(-where[k][0][:, 0, 2], where[k][0][:, 2, 2]) for k in ("upper", "upper'", "lower'")]))
        snap = abs(np.diff(turn, 2)).max()
        assert snap < 25, f"{name} snaps by {snap:.0f} degrees"
        assert abs(turn[:, [0, 4, -1]]).max() < .1, f"{name} isn't straight while it stands"
        heel, toe = sole[:, 0], sole[:, 1]
        down = np.minimum(heel[:, 2], toe[:, 2])
        assert -.1 < down.min() and down.max() > 1, f"{name} goes from {down.min():.2f} to {down.max():.2f} above the ground"
        flat = down < .02
        both = flat[:-1] & flat[1:] & np.append(flat[2:], False)  # and not the last frame of a stand, from which it leaves
        slip = np.minimum(abs(np.diff(heel[:, 0])), abs(np.diff(toe[:, 0])))[both].max()
        assert both.sum() > 20 and slip < .1, f"{name} slips by {slip:.2f} in a frame"
        old = shown(horse[name])
        assert (shown(o) != old).all() and not old[:begun].any() and old[begun:f].all(), f"{name}: the new leg up to the stiff ride, the mob's own in it"


def test_two_joints():
    """joints=2 keeps a cow on its own legs, whatever it does; and joints says so when a mob can't have what it asks for."""
    p = Project("Two joints check")
    cow, new = (p.char("cow", variant="cow_cold", **how).at(0, y, 0, rot_z=90) for y, how in ((0, {"joints": 2}), (60, {"joints": 3})))
    for mob, y in ((cow, 0), (new, 60)):
        ride(mob, jump(mob, ride(mob, 0, (150, y), "gallop", stop=False), (310, y)), (500, y), "trot")
    assert not hasattr(cow, "joints") and new.joints.rides
    assert all(t["model"]["state"]["variant"] == "cow_cold" and "joints" not in t["model"]["state"] for t in p.data["templates"])
    p.char("creeper", joints=2), p.char("horse", variant="horse_white_baby", joints=2)
    for name, how in (("pig", dict(joints=3)), ("horse", dict(joints=3, variant="horse_white_baby")), ("cow", dict(joints=4)), ("cow", dict(joints="2"))):
        try:
            p.char(name, **how)
        except ValueError as e:
            assert "joints" in str(e), e
        else:
            raise AssertionError(f"{name}: {how} went through")


def test_turned_legs():
    """ride() turns a cow's and a wolf's hind legs back to front, and yet each side of a leg looks the same all the time: a turned one wears a turned picture. A leg that is hidden doesn't, nor one with a picture of its own."""
    p = Project("Turned legs check")
    cow, calf, wolf, new, own = mobs = [p.char(kind, **how).at(0, 60 * i, 0, rot_z=90) for i, (kind, how) in enumerate((("cow", dict(joints=2)), ("cow", dict(variant="cow_warm_baby")), ("wolf", dict(joints=2, collar="blue")), ("cow", {}), ("cow", dict(joints=2))))]
    dress(own["left_back_leg"], "own", np.zeros((64, 64, 4), "u1"))
    ends = [ride(mob, 0, (120, 60 * i), "trot", stop=mob is not new) for i, mob in enumerate(mobs)]
    ride(new, ends[3], (200, 180), "walk", stiff=True)
    with tempfile.TemporaryDirectory() as folder:
        first, again = (Path(p.save(folder)).read_text(encoding="utf-8") for _ in range(2))
    assert first == again, "saved twice it is the same film"
    pictures = {i: np.array(Image.open(io.BytesIO(data))) for data, i in p.files.values() if isinstance(data, bytes) and data[1:4] == b"PNG"}
    for mob in (cow, calf, wolf, new):
        _, parts, skin = body_of(mob)
        for name in ("left_back_leg", "right_back_leg"):
            (box, *_), img, k = skin(parts[name])
            at = {side: (slice(int(v * k), int((v + h) * k)), slice(int(u * k), int((u + w) * k))) for side, (u, v, w, h, _) in box.sides().items()}
            seen = [(v, scene_turn(v.get("ROT_X", 0), 0, v.get("ROT_Z", 0))) for _, v in keys(mob[name].d) if v.get("VISIBLE", True)]
            assert {turn[1, 1] < 0 for _, turn in seen} == {True, False}, f"{name} never turns"
            for v, turn in seen:
                worn = pictures[v["TEXTURE_OBJ"]] if "TEXTURE_OBJ" in v else np.array(img)
                for (side, other), way in ((("front", "back"), turn[1, 1]), (("left", "right"), turn[0, 0])):
                    assert (worn[at[side if way > 0 else other]] == np.array(img)[at[side]]).all(), f"{mob.d['name']}: the {side} of its {name} changes"
    assert not any("TEXTURE_OBJ" in v for _, v in keys(new["left_back_leg"].d) if not v["VISIBLE"]), "a hidden leg needs no picture"
    assert len({v["TEXTURE_OBJ"] for _, v in keys(own["left_back_leg"].d)}) == 1, "a leg with a picture of its own keeps that one"
    collar = {part: next(t for t in p.data["templates"] if t["id"] == wolf[part].d["temp"])["model"]["state"]["collar"] for part in ("body", "left_back_leg")}
    assert collar == {"body": "blue", "left_back_leg": "none"}, "the picture would be painted on its collar as well"


def test_flush_legs():
    """In the project file no leg lies in one plane with the side of the body it goes up into, nor with the other leg of that side, or both flicker; whatever it does, and also while it stands."""
    p, mobs = Project("Flush legs check"), []
    for i, (kind, how) in enumerate((("pig", {}), ("cow", {"joints": 2}), ("cow", {}), *((k, {"variant": f"{k}{of}_baby"}) for k, of in (("camel", ""), ("polar_bear", ""), ("hoglin", ""))))):
        mob = p.char(kind, **how).at(0, 90 * i, 0, rot_z=90)
        f = ride(mob, 5, (90, 90 * i), "trot", stop=False)
        if not i:
            f = ride(mob, jump(mob, f, (190, 0), high=5), (290, 0), "walk", stop=False, stiff="rock")
        if kind != "hoglin":  # that one is always stiff
            ride(mob, f, (390, 90 * i), "gallop", stiff=True)
        mobs.append(mob)
    with tempfile.TemporaryDirectory() as folder:
        first, again = (Path(p.save(folder)).read_text(encoding="utf-8") for _ in range(2))
    assert first == again, "saved twice it is the same film"
    rows = {t["id"]: t["keyframes"] for t in json.loads(first)["timelines"]}
    for mob in mobs:
        parts, inside = body_of(mob)[1], {}
        body = parts[mob.legs.trunk]["shapes"][0]
        for name in mob.legs.names:
            at, wide = parts[name]["position"][0], parts[name]["shapes"][0]["to"][0]
            inside[name] = {f: body["to"][0] + body.get("inflate", 0) - abs(at) - wide - v.get("POS_X", 0) * math.copysign(1, at) for f, v in rows[mob[name].id].items() if v.get("VISIBLE", True) and abs(v.get("ROT_Y", 0)) < .1}  # one that is turned aside only crosses that plane
            assert inside[name] and min(map(abs, inside[name].values())) > .04, f"{mob.d['name']}: {name} lies in the side of the body"
        for side in ("right", "left"):
            hind, front = (inside[f"{side}_{end}_leg"] for end in ("back", "front"))
            assert mob[f"{side}_back_leg"].id not in p.inwards or min(abs(hind[f] - front[f]) for f in hind.keys() & front.keys()) > .04, f"{mob.d['name']}: its {side} legs lie in one plane"


def test_young_mounts():
    """What a grown one has and a young one lacks: a young chicken jumps though its head is one piece with its body, and nobody gets on a foal or a young strider, which has no reins and no hair to hold on to."""
    p = Project("Young mounts check")
    for y, stiff in enumerate((False, True, "rock")):
        chick = p.char("chicken", variant="chicken_temperate_baby").at(0, 40 * y, 0, rot_z=90)
        f = ride(chick, 0, (60, 40 * y), "trot", stop=False, stiff=stiff)
        assert jump(chick, f, (100, 40 * y), high=4) > f and max(v["POS_Z"] for _, v in keys(chick.d)) > 4, f"stiff={stiff}: it doesn't jump"
    for kind, how in (("horse", {"variant": "horse_white_baby", "saddle": "true"}), ("strider", {"variant": "strider_baby"})):
        try:
            Rider(p.char("human"), p.char(kind, **how), on=5)
        except ValueError as e:
            assert "grown" in str(e)
        else:
            raise AssertionError(f"somebody gets on a young {kind}")


def test_saved_twice():
    """What save() works out for riders, legs and hands is not taken for what was keyed: the second save gives the same file, and keys that come between two saves come out as if there had been only one."""
    def film(between=lambda p: None):
        p = Project("Saved twice check")
        camel, cow = p.char("camel").at(0, 0, 0, rot_z=90), p.char("cow", joints=2).at(0, 200, 0, rot_z=90)
        two = p.char("human", "Alex"), p.char("human", "Kai")
        for who, behind in zip(two, (False, True)):
            (x, y), turn = beside(camel, behind=behind)
            who.at(x, y, 0, rot_z=turn)
            Rider(who, camel, on=5, free=("right_arm",) * (not behind))
        Hands(two[0]).hold("right", p.item("iron_sword"))
        ride(camel, 5 + takes(camel), (70, 0), "trot")
        Stiff(cow, "head", p.folder("post").at(60, 240, 20), 10, 30)
        between(p)
        two[0]["right_arm"].key(0).key(90, rot_x=-60)
        ride(cow, 0, (60, 200), "trot")
        return p, two[1]
    with tempfile.TemporaryDirectory() as folder:
        def text(p):
            return Path(p.save(folder)).read_text(encoding="utf-8")
        rows = lambda t: sorted(json.dumps([o["name"], o["type"], {f: {k: x for k, x in v.items() if k != "TEXTURE_OBJ"} for f, v in o["keyframes"].items()}]) for o in json.loads(t)["timelines"])  # ids are new, and legs that were made earlier stand earlier in the list
        p, kai = film()
        first = text(p)
        assert text(p) == first, "saved twice it is another film"
        assert rows(text(film(text)[0])) == rows(first), "saved in between it is another film"
        kai["left_arm"].key(40, rot_x=-30)
        try:
            text(p)
        except ValueError as e:
            assert "you keyed the left_arm" in str(e)
        else:
            raise AssertionError("keyed what the rider needs, and no word of it")


def test_crossing_legs():
    """Straight legs of one side swing through each other in every stride, the usual ones in a jump. In the project file they lie in two planes, all the film long, and the new legs with three joints go along."""
    for kind, how in (("llama", {}), ("camel", {}), ("goat", {}), ("wolf", {}), ("cow", {}), ("llama", "llama_brown_baby"), ("goat", "goat_baby"), ("wolf", "wolf_pale_baby"), ("horse", "horse_white_baby"), ("ravager", {})):
        for stiff in (False, True):
            p = Project("Crossing legs check")
            mob = p.char(kind, **({"variant": how} if how else {})).at(0, 0, 0, rot_z=90)
            f = ride(mob, 5, (90, 0), "trot", stop=False)
            ride(mob, f, (190, 0), "gallop", stiff=True) if stiff else jump(mob, f, (290, 0), high=5)
            with tempfile.TemporaryDirectory() as folder:
                rows = {t["id"]: t["keyframes"] for t in json.loads(Path(p.save(folder)).read_text(encoding="utf-8"))["timelines"]}
            for side, out in (("right", -1), ("left", 1)):
                pairs = [[mob[f"{side}_{end}_leg"] for end in ("back", "front")]] if stiff or not hasattr(mob, "joints") else []  # hidden otherwise
                if hasattr(mob, "joints"):
                    pairs.append([mob.joints.o[f"{side}_{end}_leg"]["upper"] for end in ("back", "front")])
                for legs in pairs:
                    hind, front = (rows[leg.id] for leg in legs)
                    apart = [out * (front[f].get("POS_X", 0) - hind[f].get("POS_X", 0)) for f in hind.keys() & front.keys() if hind[f].get("VISIBLE", True) and front[f].get("VISIBLE", True)]
                    assert len(apart) > 9 and min(apart) > .04 and max(apart) < .06, f"{kind}, stiff={stiff}: its {side} legs are {min(apart):.2f} to {max(apart):.2f} apart"


def test_joints_in_a_bend():
    """The new legs lean into a bend with the mob's own, and their hooves stand on the ground beside the way all the same."""
    for kind, gait, radius, way in (("cow", "walk", 32, -1),):
        mob = Project("Joints check").char(kind).at(0, 0, 0, rot_z=90)
        turn = [(60 + radius * math.sin(math.radians(a)), way * radius * (1 - math.cos(math.radians(a)))) for a in (0, 30, 60, 90)]
        n = ride(mob, 0, [*turn, (turn[-1][0], turn[-1][1] + way * 20)], gait, start=False, stop=False) + 1
        mob.joints.swing()
        run = mob.joints._runs()[0]
        for name in mob.legs.names:
            sole = joints_places(mob, name, n)[1]
            low = sole[..., 2].min(1)
            mob.joints._walk(run, name)
            stands = [{f for f in range(n) if a <= run["t"][f] <= b} for a, b, *_ in run["stands"][name]]
            down = [f for those in stands for f in those]
            assert low.min() > -.05 and low[down].max() < .1, f"{kind}, {name}: a hoof that stands is {low[down].min():.2f} to {low[down].max():.2f} above the ground"
            slip = max(np.linalg.norm(np.diff(sole[f:f + 2, ..., :2], axis=0), axis=2).min() for those in stands for f in those if f + 1 in those)
            assert slip < .25, f"{kind}, {name} slips by {slip:.2f} in a frame"


def test_joints_in_a_jump():
    """The new legs jump too: they get over the same fence, no knee or hock folds flat, and landing is no snap; also when the film ends with the jump."""
    for kind, on in (("cow", True), ("horse", False)):
        mob = Project("Joints check").char(kind).at(0, 0, 0, rot_z=90)
        begins = ride(mob, 0, (100, 0), "gallop", start=False, stop=False)
        end = jump(mob, begins, (260, 0))
        n = (ride(mob, end, (mob.last["POS_X"] + 100, 0), "gallop", stop=False) if on else end) + 1
        mob.joints.swing()
        assert len(mob.joints._runs()) == 1 and not any(v["VISIBLE"] for name in mob.legs.names for v in mob[name].d["keyframes"].values()), f"{kind}: its own legs show"
        for name in mob.legs.names:
            sole, a = joints_places(mob, name, n)[1], np.array([mob.joints.poses[name][f] for f in range(n)])
            fine = np.array([np.interp(np.arange(0, n - 1, .25), range(n), row) for row in sole.reshape(n, -1).T]).T.reshape(-1, 4, 3)
            over = fine[abs(fine[..., 0] - 260) < 2][:, 2].min()
            assert over > 16 and sole[..., 2].min() > -.05, f"{kind}, {name} is {over:.1f} high over the fence and {sole[..., 2].min():.2f} over the ground"
            bend, snap = abs(a[:, 0] - a[:, 1]).max(), abs(np.diff(a, 2, axis=0))[begins - 2:].max()
            assert bend < 91 and snap < 55, f"{kind}, {name} bends by {bend:.0f} and snaps by {snap:.0f} degrees"


def test_joints_getting_on():
    """While somebody gets on, hooves stay where they stand; a camel lies down on its new legs, turned any way and on any height, and the caps on its folded knees are gone again before it goes on."""
    for kind, off in (("horse", None), ("camel", 260)):
        p = Project("Joints check")
        mob = p.char(kind, **{"saddle": "true"} if kind == "horse" else {}).at(30, -20, 16, rot_z=40)
        steve, up = p.char("human"), 5 + takes(mob)
        (x, y), turn = beside(mob)
        steve.at(x, y, 16, rot_z=turn)
        ride(mob, up, (30 + 80 * math.sin(math.radians(40)), -20 + 80 * math.cos(math.radians(40))), "walk")
        Rider(steve, mob, on=5, off=off)
        with tempfile.TemporaryDirectory() as folder:
            p.save(folder)
        n, folds = up + 1, {"camel": 170, "horse": 11}[kind]
        assert not any(v["VISIBLE"] for name in mob.legs.names for v in mob[name].d["keyframes"].values()), f"{kind}: its own legs show"
        for name in mob.legs.names:
            sole, a, last = joints_places(mob, name, n)[1], np.array([mob.joints.poses[name][f] for f in range(5, n)]), last_frame(p)
            assert abs(sole[..., 2].min() - 16) < .05 and abs(a[:, 0] - a[:, 1]).max() > folds, f"{kind}, {name}: {sole[..., 2].min() - 16:.2f} over the ground, bends by {abs(a[:, 0] - a[:, 1]).max():.0f}"
            assert kind == "camel" or np.ptp(sole, 0).max() < .05, f"{kind}, {name}: the hoof moves"
            if kind == "camel":
                cap = keys(mob.joints.o[name]["cap"].d)
                assert {value(cap, f, "VISIBLE", True) for f in (0, 6, *range(up, off + 1, 5), last)} == {False} and value(cap, 5 + 40, "VISIBLE") and value(cap, off + 50, "VISIBLE"), f"{name}: the cap shows where it doesn't lie, or not where it does"
                boxes = {q["name"]: np.add(q["position"], [q["shapes"][0][end] for end in ("from", "to")]) for q in json.loads(p.files[f"{name}_joints_{mob.id[:8].lower()}.mimodel"][0])["parts"][0]["parts"]}
                low, high = boxes["cap"][0], boxes["lower"][1]  # they meet in one plane, or the upper piece flickers between them; and the lower one not before the inside of a knee that is bent by 90
                assert low[1] < high[1] and np.allclose(boxes["cap"][:, ::2], boxes["lower"][:, ::2]) and high[1] < -LONG[kind]["front" if "front" in name else "back"][0] - high[2], f"{name}: the cap ends at {low[1]:.2f}, the lower piece begins at {high[1]:.2f}"


def test_glimpse():
    """With a texture pack the hidden copy opens at a moment between two frames where everything is in sight. At the frames themselves nothing changes, and the film gets no longer."""
    p = Project("selfcheck", tempo=24)
    p.char("creeper").at(0, 0, 0, visible=False, ease="instant").key(14, "instant", visible=True)
    p.block("stone", parent=p.folder("inside").at(0, 0, 0, visible=False))
    p.char("pig").key(0, "instant", visible=True).key(1, "instant", visible=False).key(8, "instant", visible=True)
    cow = p.char("cow").at(0, 0, 0, visible=False).key(5, pos_x=0).key(20, pos_x=99, visible=True)
    p.camera().at(0, 0, 0).d["parent"] = cow.id  # it rides on something hidden: a key between 5 and 20 would jolt it
    now = lambda ks, f: max((k for k in ks.items() if float(k[0]) <= f), key=lambda k: float(k[0]))[1]
    for first in (0, 1, 7, 14, 15):
        d = json.loads(json.dumps(p.data))
        at = glimpse(d, first)
        assert at == (first - .005 if first > 1 else 2.995), (first, at)  # not at 1: that frame is in the film, and the pig has a key there
        assert max(float(k) for t in d["timelines"] for k in t["keyframes"]) == 20
        for old, new in zip(p.data["timelines"], d["timelines"]):
            u, v = old["keyframes"], new["keyframes"]
            if u:
                assert all(now(u, f).get("VISIBLE", True) == now(v, f).get("VISIBLE", True) for f in range(first, 21)) and len({int(float(k)) for k in v}) == len(v), (first, old["name"])
                assert u == v if old["id"] == cow.id and first > 5 else now(v, at).get("VISIBLE", True), (first, old["name"])
    d["timelines"] = [t for t in d["timelines"] if t["type"] == "camera"]
    assert glimpse(d, 5) == 5  # nothing is ever hidden


def test_interface_scale():
    """Only a custom scale in Mine-imator's settings stands in the way; the automatic one is switched off in the hidden copy."""
    from mineimator import config
    with tempfile.TemporaryDirectory() as folder, mock.patch.object(config, "app", lambda: Path(folder)):
        assert config.interface().startswith("100%"), "never started yet"
        (Path(folder) / "Data").mkdir()
        for auto, scale, fine in ((True, 2, True), (False, 1, True), (False, 1.5, False)):
            (Path(folder) / "Data/settings.midata").write_text(json.dumps({"interface": {"scale_auto": auto, "scale": scale}}), encoding="utf-8")
            try:
                assert config.interface().startswith("100%") and fine, (auto, scale)
            except OSError as e:
                assert not fine and "150%" in str(e), (auto, scale, e)


def test_newcomer():
    """What a newcomer gets wrong: the message says how it goes. And a word he looks up finds the one section about it."""
    p = Project("newcomer")
    steve = p.char("human")
    steve["head"].key(40)
    for wrong, *words in ((lambda: p.char("steve"), '"human" with variant="steve"'), (lambda: server.catalog("mob", "husk"), '"zombie" with variant="husk"'),
                          (lambda: act(steve, 45, "wave"), "human, head: a key at 37 was added after one at 40", "call them first"), (lambda: server.build("my_film.py"), "my_film.py; looked in", "scenes")):
        try:
            wrong()
        except ValueError as e:
            assert all(w in str(e) for w in words), e
        else:
            raise AssertionError(words)
    for word, title in (("walking", "Walk, run, fight"), ("hop", "Keyframes"), ("Steve", "Mobs"), ("wave", "Calm poses"), ("preset", "Quality")):
        assert server.guide(word).startswith(f"### {title}") and server.guide(word).count("\n###") == 0, word


def test_moved_documents():
    """With OneDrive, Documents is not in the user's own folder any more."""
    from mineimator import config
    with tempfile.TemporaryDirectory() as folder, mock.patch.object(config, "moved", lambda number: Path(folder) / "OneDrive" / {5: "Documents", 16: "Desktop"}[number]), mock.patch.dict(os.environ, MINEIMATOR_WORK=folder):
        os.environ.pop("MINEIMATOR_DIR", None)
        there = Path(folder) / "OneDrive/Documents/Mine-imator"
        there.mkdir(parents=True)
        (there / "Mine-imator.exe").touch()
        assert config.app.__wrapped__() == there
    assert all(config.moved(number).is_dir() for number in (5, 16))


def test_sweep():
    """A starting server clears what killed ones left behind: nothing of a living one, however old, and nothing else."""
    with tempfile.TemporaryDirectory() as folder, mock.patch.object(server, "TMP", Path(folder) / "mineimator-server-own"):
        for name in ("server-dead", "server-living", "server-empty", "other"):
            (Path(folder) / f"mineimator-{name}").mkdir()
        for name in ("server-dead", "server-living", "other"):
            (Path(folder) / f"mineimator-{name}/alive").touch()
        (Path(folder) / "mineimator-server-dead/preview.mp4").touch()
        with open(Path(folder) / "mineimator-server-living/alive", "w"):
            for f in (Path(folder) / "mineimator-server-living", Path(folder) / "mineimator-server-living/alive"):
                os.utime(f, (0, 0))
            server.sweep()
            assert {f.name for f in Path(folder).iterdir()} == {"mineimator-server-living", "mineimator-server-empty", "mineimator-other"}


def test_wind():
    """check warns of a wind whose speed or direction changes in the middle of a shot, and of nothing else."""
    def said(**second):
        p = Project("wind")
        p.camera().look(0, (0, 99, 20), (0, 0, 20), "instant").look(48, (99, 0, 20), (0, 0, 20), "instant").key(96, "instant")
        p.sky().key(0, "instant", bg_wind_speed=.5).key(f0, ease, **first).key(f1, "instant", **second)
        return [x for x in check.project(p.data)[1] if "plants" in x]
    first, f0, f1, ease = {}, 12, 36, "linear"
    assert "frames 12-36: bg_wind_speed changed" in said(bg_wind_speed=.6)[0] and "race" in said(bg_wind_direction=90)[0]
    assert not said(bg_wind_strength=3, bg_wind_directional_strength=9), "a gust is keyed with the strengths"
    ease = "instant"
    assert "frame 36: bg_wind_directional_speed changed" in said(bg_wind_directional_speed=1)[0]
    f1 = 48
    assert not said(bg_wind_speed=.9, bg_wind_direction=-90), "at a cut nobody sees it"
    first, f1, ease = dict(bg_wind_strength=0), 36, "linear"
    assert not said(bg_wind_speed=.9), "nor in a calm"
    p = Project("wind")
    sky = p.sky().key(0).key(5, bg_wind_strength=.3).key(9, bg_sky_time=5).key(19, bg_wind_strength=0)
    assert [k["BG_WIND_STRENGTH"] for k in sky.d["keyframes"].values()] == [p.data["background"]["wind_strength"], .301, .301, 0] and p.data["background"]["wind_strength"] == .501, "never the number of a wind_influence"


def test_item_pictures():
    """An item's picture changes by name or by number, is switched on by itself, and what Mine-imator would show wrongly without a word is refused."""
    def refused(words, do):
        try:
            do()
        except ValueError as e:
            assert all(w in str(e) for w in words), e
        else:
            raise AssertionError(words)
    with tempfile.TemporaryDirectory() as folder:
        strip = Image.new("RGBA", (64, 32), "red")
        strip.paste((0, 0, 0, 0), (3, 0, 16, 13))  # only the first picture has a see-through part
        strip.save(Path(folder) / "strip.png")
        Image.new("RGBA", (16, 16)).save(Path(folder) / "one.png")
        p = Project("pictures")
        pail = p.item("bucket").at(0, 0, 0).key(10, "instant", item_name="water_bucket").key(20, item_name="item/bucket")  # until 10 it is the template's picture, so a soft key before that does no harm
        on = [(k.get("CUSTOM_ITEM_SLOT"), k.get("ITEM_NAME")) for _, k in check.keys(pail.d)]
        assert on == [(None, None), (True, "item/water_bucket"), (True, "item/bucket")], on
        refused(("frame 20 to 30", "instant"), lambda: pail.key(30, item_name="lava_bucket"))
        refused(("watter_bucket", "nearest: water_bucket"), lambda: pail.key(30, item_name="watter_bucket"))
        refused(("item_name",), lambda: pail.key(30, item_slot=3))
        p.item("clock_00").key(0, "linear", item_name="clock_00").key(63, item_name="clock_63")  # neighbors: the hands run
        bow = p.item("bow").key(0, "linear", item_name="bow_pulling_0")
        refused(("flash",), lambda: bow.key(9, item_name="bow_pulling_1"))  # no neighbors in the program's list
        p.pack(Path(folder) / "one.png")  # any file does here
        pail.key(20, "instant").key(40, "instant", item_name="water_bucket")

        cake = p.item("cake", image=Path(folder) / "strip.png", sheet=(4, 2)).key(0, "linear", item_slot=0).key(56, "instant", item_slot=7)
        made = next(t["item"] for t in p.data["templates"] if t["id"] == cake.d["temp"])
        sheet = next(r for r in p.data["resources"] if r["id"] == made["tex"])
        assert (sheet["type"], sheet["item_sheet_size"], made["slot"], "name" in made, cake.last["CUSTOM_ITEM_SLOT"]) == ("itemsheet", [4, 2], 0, False, True)
        refused(("no picture 8", "0 to 7"), lambda: cake.key(60, item_slot=8))
        refused(("no picture -1",), lambda: cake.key(60, item_slot=-1))
        refused(("a picture of its own",), lambda: cake.key(60, item_name="cake"))
        refused(("strip.png", "64 / 3"), lambda: p.item("cake", image=Path(folder) / "strip.png", sheet=(3, 2)))
        refused(("sheet=",), lambda: p.item("one", image=Path(folder) / "one.png").key(0, item_slot=0))
        refused(("not an item",), lambda: p.folder("box").key(0, item_name="apple"))
        hands = Hands(p.char("human"))
        hands.both(p.item("blade", image=Path(folder) / "strip.png", sheet=(4, 2)))
        assert len(hands.pixels) == 16 * 16 - 13 * 13, "two hands measure the first picture of a sheet, not the whole strip"


def test_camera_rides():
    p = Project("ride along")
    plain = p.camera().look(0, (0, -400, 100), (0, 0, 20), "instant")
    horse = p.char("horse").at(-100, 0, 0, rot_z=90, sca_x=2, sca_y=2, sca_z=2, ease="linear").key(60, pos_x=-40)  # twice its size, and it faces +X
    steve = p.char("human").at(0, 300, 0, rot_z=180)
    cam = p.camera("ride", horse).key(0, "instant", visible=False).key(20, "instant", visible=True).look(20, (0, -30, 20), (0, 30, 20)).key(40, "instant", visible=False)

    def sight(c, f):
        turn, at, size = stand(p, c.d, 61)
        return [np.round(v, 3).tolist() for v in check.eye(keys(c.d), f, (turn, at, size))]
    assert sight(cam, 30) == [[-130, 0, 40], [1, 0, 0]], "it is behind the horse, in its size, and looks the way the horse does"
    shots, problems = check.project(p.data)
    assert ([s[:2] for s in shots], problems) == ([(0, 19), (20, 39), (40, 60)], []), "the last one made films as long as it is visible"
    assert shots[1][2] == ["horse"], "from behind only the horse is in the picture"

    cam.set(inherit={"rotation": False})
    assert sight(cam, 30) == [[-130, 0, 40], [0, 1, 0]], "its place still swings round with the horse, its view does not"
    side = p.camera("side", p.folder("still", horse).set(inherit={"rotation": False})).key(0, "instant", visible=False).look(20, (0, -30, 20), (0, 30, 20))
    assert sight(side, 30) == [[-70, -60, 40], [0, 1, 0]], "in a folder that does not turn it keeps its side"
    circle = p.camera("circle", horse).set(inherit={"rotation": False}).key(0, "instant", visible=False).orbit(20, (0, 0, 10), 50, 0, 0)
    assert sight(circle, 20) == [[-80, -50, 20], [0, 1, 0]], "the circle keeps its size"
    eyes = p.camera("eyes", steve["head"]).look(0, (0, 0, 4), (0, 40, 4))
    shots, problems = check.project(p.data)
    assert [s[:2] for s in shots] == [(0, 60)] and not problems, "the one who looks is no obstacle"

    def refused(words, do):
        try:
            do()
        except ValueError as e:
            assert words in str(e), e
        else:
            raise AssertionError(words)
    refused("inherit", lambda: eyes.orbit(10, (0, 0, 0), 50, 0))
    refused("hangs on nothing", lambda: p.impact(eyes, p.folder("fighters"), 10, (0, 0, 0)))

    steve.key(50, "instant", visible=False)
    plain.key(50, "instant", visible=False)
    assert any("50-60: no camera is visible" in t for t in check.project(p.data)[1]), "a hidden mob takes its camera along"
    way = p.camera("way", p.folder("cart").key(0, path_obj=plain.id))
    assert check.project(p.data)[0][0][2] == ["not worked out, the camera rides on a path or a model"], way.d["name"]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tempfile.tempdir:  # all folders the tests make go in here, and go with it
        for f in (*(f for name, f in list(globals().items()) if name.startswith("test_")), check_structures):  # all there are: a list by hand forgets some
            f()
    print("ok")
