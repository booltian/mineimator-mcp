"""Finds mistakes in a project without rendering it, and in a finished film without watching it.

python -m mineimator.check "Project name"      shots, who is in the picture, likely mistakes
python -m mineimator.check film.mp4            loudness, black and frozen parts

"Who" is a good guess: a mob behind a house counts as seen, moves are taken as straight and folders as not turned.
Mobs standing in walls, steps and pillars are found in worlds (p.world) and plain blocks (p.block), not in ready-made scenery. Arms are only looked at for hands inside the own head.
In the same worlds and blocks it finds who floats over a path or farmland, which are one unit lower than grass.
"""
import json
import math
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from .config import HIDE, app

LOUD = 1.6       # sounds that start together add up; above this they clip
LONG = 3.0       # seconds: a sound that plays longer than this was probably meant to be shorter
DRIFT = 2.0      # seconds: a limb that takes longer than this for one move was probably forgotten
MIXED = 25       # degrees a limb has to turn in that time to count
WIND = dict(BG_WIND_SPEED=.1, BG_WIND_DIRECTIONAL_SPEED=.2, BG_WIND_DIRECTION=45)  # what Mine-imator takes without a key. It multiplies these by the time since frame 0: a small change is a big jump


def load(name):
    f = app() / "Projects" / name / f"{name}.miproject"
    if f.parent.parent != app() / "Projects" or not f.is_file():
        raise ValueError(f"no project called {name!r}")
    return f, json.loads(f.read_text(encoding="utf-8-sig"))


def keys(t):
    return sorted((int(k), v) for k, v in t.get("keyframes", {}).items())


def value(ks, frame, name, default=0.0):
    """A value at a frame, on a straight line between its keys."""
    before, after = None, None
    for f, v in ks:
        if f <= frame:
            before = f, v
        elif after is None:
            after = f, v
    if before is None:
        before = after
    if before is None:
        return default
    a = before[1].get(name, default)
    if after is None or before[1].get("TRANSITION") == "instant" or not isinstance(a, (int, float)) or isinstance(a, bool):
        return a
    return a + (after[1].get(name, default) - a) * max(0, frame - before[0]) / max(1, after[0] - before[0])


def cuts(ks):
    """(first, last frame) of every shot: a new one starts where two camera keys are one frame apart and the camera jumps."""
    starts = [ks[0][0]] if ks else []
    for (a, u), (b, v) in zip(ks, ks[1:]):
        if b - a == 1 and any(abs(u.get(k, 0) - v.get(k, 0)) > 1 for k in ("POS_X", "POS_Y", "POS_Z", "ROT_X", "ROT_Z")):
            starts.append(b)
    return [(a, b - 1) for a, b in zip(starts, [*starts[1:], ks[-1][0] + 1])] if ks else []


SOFT = ("air", "grass", "fern", "flower", "poppy", "dandelion", "cornflower", "tulip", "torch", "carpet", "rail", "fence", "door", "pane", "bars", "button", "lever", "sign", "slab", "stairs",
        "vine", "sapling", "ladder", "water", "lantern", "chain", "banner", "rug", "candle", "pot", "plate", "string", "fire", "cobweb", "snow", "bush", "roots", "wheat", "carrots", "potatoes", "beetroots", "cane", "wall")
BODY = {"enderman": (6, 42), "creeper": (3, 24), "slime": (3, 7), "spider": (6, 9), "chicken": (2, 9)}  # half as wide as this, this tall, in units; a little less than the real mob
LOW = ("dirt_path", "farmland")  # drawn 15 of 16 units high; soul sand and mud are drawn full height, you only sink into them
UPRIGHT = ("human", "zombie", "skeleton", "villager", "witch", "piglin", "husk", "stray", "drowned", "pillager", "vindicator", "evoker", "illusioner")


def soft(name):
    name = name.split(":")[-1]
    return name != "grass_block" and any(re.search(rf"(^|_){w}(_|$)", name) for w in SOFT)


def walls(d, every, by):
    """For every land and block box: when it is there, and a function that names the solid block at a point of the scene, or None."""
    from .world_map import Land
    temps, res = ({x["id"]: x for x in d.get(k, [])} for k in ("templates", "resources"))
    lands, out = {}, []
    for t in d["timelines"]:
        temp, ks = temps.get(t.get("temp"), {}), every[t["id"]]
        up, at = by.get(t["parent"]), [value(ks, 0, "POS_" + a) for a in "XYZ"]
        if t["type"] == "scenery" and (r := res.get(temp.get("scenery"), {})).get("type") == "fromworld" and any(Path(r["world_regions_dir"]).glob("*.mca")):
            (x0, z0, y0), (x1, z1, _) = r["world_box_start"], r["world_box_end"]
            where = r["world_regions_dir"]
            land = lands[where] = lands.get(where) or Land(Path(where))
            hard = np.array([not soft(s["Name"]) for s in land.states])
            turn, base = (math.radians(value(every[up["id"]], 0, "ROT_Z")), [value(every[up["id"]], 0, "POS_" + a) for a in "XYZ"]) if up else (0, (0, 0, 0))

            def block(x, y, z, land=land, hard=hard, turn=turn, base=base, at=at, mid=((x0 + x1) / 2, (z0 + z1) / 2, y0)):
                x, y = x - base[0], y - base[1]
                x, y = x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn)
                i = [math.floor(v) for v in ((z - base[2] - at[2]) / 16 + mid[2] - land.y0, (y - at[1]) / 16 + mid[1] - land.z0, (x - at[0]) / 16 + mid[0] - land.x0)]
                if all(0 <= k < n for k, n in zip(i, land.b.shape)) and hard[n := land.b[tuple(i)]]:
                    return land.states[n]["Name"].split(":")[-1]
        elif t["type"] == "block" and not up and not soft(temp.get("block", {}).get("name", "air")) and len(ks) < 3 and not any(value(ks, 0, "ROT_" + a) for a in "XYZ"):
            b = temp["block"]
            w, h, l = (n * value(ks, 0, "SCA_" + a, 1) for n, a in zip(b["repeat"] if b.get("repeat_enable") else (1, 1, 1), "XZY"))

            def block(x, y, z, at=at, w=w * 8, l=l * 8, h=h * 16, name=b["name"]):
                return name if abs(x - at[0]) < w and abs(y - at[1]) < l and 0 < z - at[2] < h else None
        else:
            continue
        out.append((t, block))
    return out


def stuck(d, shots, every, solid, seen):
    """Mobs that stand in something solid: one line per mob and shot."""
    temps, out = {x["id"]: x for x in d.get("templates", [])}, []
    for m in d["timelines"]:
        if m["type"] != "char" or m["parent"] not in ("root", None):
            continue
        name, ks = temps.get(m.get("temp"), {}).get("model", {}).get("name", ""), every[m["id"]]
        legs = [every[t["id"]] for t in d["timelines"] if t.get("part_of") == m["id"] and t.get("model_part_name") in ("right_leg", "left_leg")] if name.endswith(UPRIGHT) else []
        half, tall = BODY.get(name) or ((6, 28) if name.endswith(UPRIGHT) else (2, 8))
        for a, b in shots:
            hits = {}
            for f in sorted({*range(a, b, 6), b}):
                if not seen(m, f) or max(abs(value(ks, f, k)) for k in ("ROT_X", "ROT_Y")) > 30:
                    continue
                x, y, z = (value(ks, f, "POS_" + k) for k in "XYZ")
                turn, wide, high = math.radians(value(ks, f, "ROT_Z")), half * value(ks, f, "SCA_X", 1), tall * value(ks, f, "SCA_Z", 1)
                bent = lambda ks: 12 - 6 * math.cos(math.radians(value(ks, f, "ROT_X"))) - 6 * math.cos(math.radians(value(ks, f, "ROT_X") + value(ks, f, "BEND_ANGLE_X")))
                low = 3 + min(map(bent, legs), default=0) * value(ks, f, "SCA_Z", 1)  # with bent knees the hips come down, not the feet
                for side in (-1, 0, 1):
                    for up in (17 if name == "enderman" else low, high / 2, high):  # crouching, his folded legs are under the floor
                        for t, block in solid:
                            if seen(t, f) and (what := block(x + side * wide * math.cos(turn), y - side * wide * math.sin(turn), z + up)):
                                hits.setdefault(what, []).append(f)
            for what, fs in hits.items():
                out.append(f"frames {min(fs)}-{max(fs)}: {m['name']} stands in {what}")
    return out


def floating(d, shots, every, solid, seen):
    """Mobs that stand on a path as if it were as high as grass: one line per mob, about the shots where it does so in more than half of the frames that show it. Less is a hop, or a few steps across."""
    out = []
    for m in d["timelines"]:
        if m["type"] != "char" or m["parent"] not in ("root", None):
            continue
        ks, hits = every[m["id"]], []
        for a, b in shots:
            there, over = [f for f in sorted({*range(a, b, 3), b}) if seen(m, f)], {}  # closer than in stuck(): every sixth could always be the same moment of a hop
            for f in there:
                x, y, z = (value(ks, f, "POS_" + k) for k in "XYZ")
                for t, block in solid:  # walls() calls every block 16 high, so on its top is one unit over a path, at whatever height that is
                    if (what := block(x, y, z - .5)) in LOW and not block(x, y, z + .3) and seen(t, f):
                        over[f] = what
            if 2 < len(there) < 2 * len(over):  # seen in two or less: only switched on ahead of a cut
                hits.append((min(over), max(over), over[max(over)]))
        if hits:
            out.append(f"frames {hits[0][0]}-{hits[0][1]}{f' and in {len(hits) - 1} more shot(s)' if hits[1:] else ''}: {m['name']} floats 1 unit over the {hits[0][2]}, which is lower than grass; put it 1 lower there")
    return out


def _turn(x, y, z):
    """Mine-imator turns y, then x, then z, each the other way round than in school."""
    (a, d), (b, e), (c, f) = ((math.cos(v), math.sin(v)) for v in map(math.radians, (-x, -y, -z)))
    return np.array([[c, -f, 0], [f, c, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, a, -d], [0, d, a]]) @ np.array([[b, 0, e], [0, 1, 0], [-e, 0, b]])


def longer(d, mob, side):
    """How much longer Hands(longer=) made this arm: the hand hangs so far under its place."""
    from .limbs import body_of
    arm = next(t["id"] for t in d["timelines"] if t.get("part_of") == mob["id"] and t.get("model_part_name") == f"{side}_arm")
    hand = next((t for t in d["timelines"] if t["parent"] == arm and t["type"] == "model" and t["name"] == f"{side} hand"), None)
    return -body_of(SimpleNamespace(p=SimpleNamespace(data=d, files={}), d=mob))[1][f"{side}_arm"]["bend"]["offset"] - value(keys(hand), 0, "POS_Z") if hand else 0


def in_head(arm, head, side, thick=4, more=0):
    """How deep the lower arm with its hand is inside the own head, in units; below 0 it is outside. arm: x, y, z, bend; head: x, y, z; more: how much longer it is than Minecraft's."""
    g = np.linspace(-thick / 2, thick / 2, 5)
    p = np.stack(np.meshgrid(g, g, np.linspace(-6 - more, 0, 7 + math.ceil(more))), -1).reshape(-1, 3) @ _turn(-arm[3], 0, 0).T + (0, 0, -4)  # from the elbow down
    p = (p @ _turn(*arm[:3]).T + (6 if side == "left" else -6, 0, -2)) @ _turn(*head)
    return float(np.minimum(4 - abs(p[:, :2]).max(1), 4 - abs(p[:, 2] - 4)).max())


def own_head(d, shots, every, seen):
    """Hands that go into the own head: one line per hand and time."""
    temps, out = {x["id"]: x for x in d.get("templates", [])}, []
    for m in (t for t in d["timelines"] if t["type"] == "char"):
        name = temps.get(m.get("temp"), {}).get("model", {}).get("name", "")
        parts = {t["model_part_name"]: every[t["id"]] for t in d["timelines"] if t.get("part_of") == m["id"] and t["type"] == "bodypart"}
        for side in ("right", "left") if name.endswith(UPRIGHT) and "head" in parts else ():
            ks, run = parts.get(f"{side}_arm"), []
            more = longer(d, m, side) if ks else 0
            for f in range(shots[0][0], shots[-1][1] + 2) if ks else ():
                arm = [value(ks, f, k) for k in ("ROT_X", "ROT_Y", "ROT_Z", "BEND_ANGLE_X")]
                deep = in_head(arm, [value(parts["head"], f, "ROT_" + a) for a in "XYZ"], side, 2 if name.endswith("skeleton") else 4, more) if abs(arm[0]) + abs(arm[3]) > 60 and f <= shots[-1][1] else 0  # else it hangs down
                if deep > .75 and seen(m, f):
                    run.append((deep, f))
                elif run:
                    out.append(f"frames {run[0][1]}-{run[-1][1]}: {m['name']}'s {side} hand is {max(run)[0]:.1f} units inside the head at {max(run)[1]}; bend that arm less or turn it further out")
                    run = []
    return out


def forward(ks, f):
    x, z = (math.radians(value(ks, f, k)) for k in ("ROT_X", "ROT_Z"))
    return math.sin(z) * math.cos(x), math.cos(z) * math.cos(x), -math.sin(x)


def eye(ks, f, ride=None):
    """Where a camera is and where it looks. ride: for one that hangs on something, its turn and place in every frame, from stand()."""
    at, look = [value(ks, f, k) for k in ("POS_X", "POS_Y", "POS_Z")] if ride is None else ride[1][f], forward(ks, f)
    if value(ks, f, "CAM_ROTATE", False):
        far = value(ks, f, "CAM_ROTATE_DISTANCE", 0)
        at = [p - far * d for p, d in zip(at, look)]  # the circle is the scene's, whatever it hangs on
    return at, look if ride is None else ride[0][f][:, 1]


def project(d):
    """(shots as (first, last, names seen in the middle), problems) of a loaded project."""
    lines, fps = d["timelines"], d["project"]["tempo"]
    by, problems = {t["id"]: t for t in lines}, []
    every = {t["id"]: keys(t) for t in lines}
    cams = [t for t in lines if t["type"] == "camera"]
    if not any(every[t["id"]] for t in cams):
        return [], ["there is no camera with keys: the film would show the free view"]

    def chain(t):
        """A row and all that it hangs on."""
        while t:
            yield t
            t = by.get(t["parent"])

    def place(t, f):
        at = [0, 0, 0]
        while t:
            at = [p + value(every[t["id"]], f, k) for p, k in zip(at, ("POS_X", "POS_Y", "POS_Z"))]
            t = by.get(t["parent"])
        return at

    def seen(t, f):
        for t in chain(t):
            if value(every[t["id"]], f, "VISIBLE", True) is False or t.get("hide"):
                return False
            if not t.get("inherit", {}).get("visibility", True):
                break
        return True

    late = max(((ks[-1][0], t["name"]) for t in lines if t["type"] != "audio" and (ks := every[t["id"]])), default=(0, ""))
    end = max(ks[-1][0] for t in cams if (ks := every[t["id"]]))
    films = lambda f: next((t for t in reversed(cams) if seen(t, f)), None)  # of all that are visible the one made last
    last = films(end)
    if not last or len(every[last["id"]]) < 2 or last["parent"] in by:  # a camera that never moves, or rides on something, films until the last thing has happened, and so does none at all
        end = late[0]
    if late[0] > end + fps:
        problems.append(f"the film runs on to frame {late[0]}, {(late[0] - end) / fps:.1f} s after the camera's last key, because of {late[1]}")
    film = [films(f) for f in range(end + 1)]
    new = {t["id"]: {a for a, _ in cuts(every[t["id"]])[1:]} for t in cams}
    starts = [f for f, t in enumerate(film) if f == 0 or t is not film[f - 1] or t and f in new[t["id"]]]
    shots = [(a, b - 1) for a, b in zip(starts, [*starts[1:], end + 1])]
    if film[0] and (first := every[film[0]["id"]]) and first[0][0] > 0:
        problems.append(f"the camera's first key is at frame {first[0][0]}, not 0")
    rides, lost = {}, set()
    for t in cams:
        if t["parent"] in by and t in film:
            if any(x["type"] == "bodypart" and by[x["part_of"]]["type"] != "char" or any(v.get(k) for _, v in every[x["id"]] for k in ("PATH_OBJ", "IK_TARGET")) for x in chain(t)):
                lost.add(t["id"])  # shortcut: stand() knows neither paths, limbs that reach nor the parts of other models; teach it when films often hang cameras there
            else:
                from .wear import stand  # here, because wear needs this file
                rides[t["id"]] = stand(SimpleNamespace(data=d, files={}), t, end + 1)
    mobs = [t for t in lines if t["type"] == "char"]
    wide = d["project"]["video_width"] / d["project"]["video_height"]

    def aim(m, f):
        """Where the mob is for the camera: (the way to it, how deep in the picture, is it in the picture)."""
        ck = every[film[f]["id"]]
        at, (fx, fy, fz) = eye(ck, f, rides.get(film[f]["id"]))
        flat = math.hypot(fx, fy) or 1e-9
        right, up = (fy / flat, -fx / flat, 0), (-fx * fz / flat, -fy * fz / flat, flat)
        tan = math.tan(math.radians(value(ck, f, "CAM_FOV", 45)) / 2)
        x, y, z = place(m, f)
        v = x - at[0], y - at[1], z + 20 * value(every[m["id"]], f, "SCA_Z", 1) - at[2]  # about chest height
        deep = v[0] * fx + v[1] * fy + v[2] * fz
        return v, deep, deep > 0 and abs(sum(p * q for p, q in zip(v, right))) < deep * tan * wide and abs(sum(p * q for p, q in zip(v, up))) < deep * tan
    out = []
    for a, b in shots:
        mid, names = (a + b) // 2, []
        cam = film[mid]
        if not cam or cam["id"] in lost:
            out.append((a, b, ["not worked out, the camera rides on a path or a model"] if cam else []))
            if not cam:
                problems.append(f"frames {a}-{b}: no camera is visible: the film shows the free view")
            continue
        at = eye(every[cam["id"]], mid, rides.get(cam["id"]))[0]
        for m in mobs:
            if not seen(m, mid):
                continue
            v, deep, inside = aim(m, mid)
            if deep < 4 and math.hypot(v[0], v[1]) < 8 and abs(v[2]) < 20:
                if m not in chain(cam):  # it looks through his eyes
                    problems.append(f"frame {mid}: the camera is inside {m['name']}")
            elif inside:
                names.append((deep, m["name"]))
        names = [n for _, n in sorted(names)]
        out.append((a, b, names))
        if mobs and not names:
            problems.append(f"frames {a}-{b}: no mob in the middle of this shot")
        if b - a > 8 * fps:
            problems.append(f"frames {a}-{b}: one shot of {(b - a) / fps:.1f} s without a cut")
        if value(every.get(next((t["id"] for t in lines if t["type"] == "background"), ""), []), mid, "BG_GROUND_SHOW", True) and at[2] < 0:
            problems.append(f"frame {mid}: the camera is under the ground")

    solid = walls(d, every, by)
    problems += stuck(d, shots, every, solid, seen) + floating(d, shots, every, solid, seen) + own_head(d, shots, every, seen)
    for t in lines:
        if t["type"] != "bodypart":
            continue
        owner = by.get(t.get("part_of"), {}).get("name", "?")
        for (a, u), (b, v) in zip(every[t["id"]], every[t["id"]][1:]):
            turn = max((abs(u.get(k, 0) - v.get(k, 0)) for k in ("ROT_X", "ROT_Y", "ROT_Z", "BEND_ANGLE_X")), default=0)
            if b - a > DRIFT * fps and turn > MIXED and u.get("TRANSITION") != "instant" and seen(by[t["part_of"]], (a + b) // 2):
                problems.append(f"frames {a}-{b}: {owner}'s {t['model_part_name']} drifts {turn:.0f} degrees over {(b - a) / fps:.1f} s; repeat the pose with key({b} - a few frames)")

    starts = {a for a, _ in shots} | {b for t in cams for (_, u), (b, _) in zip(every[t["id"]], every[t["id"]][1:]) if u.get("TRANSITION") == "instant" and b <= end and film[b] is t}  # a cut may also be keyed only where a shot begins
    for t in lines:
        for (a, u), (b, v) in zip(every[t["id"]], every[t["id"]][1:]) if t["type"] == "background" else ():
            instant, blows = u.get("TRANSITION") == "instant", [w.get("BG_WIND", True) and w.get("BG_WIND_STRENGTH", .5) for w in (u, v)]
            if (changed := [k.lower() for k, usual in WIND.items() if u.get(k, usual) != v.get(k, usual)]) and (all(blows) and b not in starts if instant else any(blows)):
                problems.append(f"{f'frame {b}' if instant else f'frames {a}-{b}'}: {' and '.join(changed)} changed while the wind blows: all plants {'jump' if instant else 'race'}. Key only the strengths inside a shot, the rest at a cut with \"instant\"")

    loud = {}
    for t in lines:
        if t["type"] == "audio":
            for f, v in every[t["id"]]:
                loud.setdefault(f, []).append((v.get("SOUND_VOLUME", 1), t["name"]))
    for f, s in sorted(loud.items()):
        if sum(v for v, _ in s) > LOUD:
            problems.append(f"frame {f}: {len(s)} sounds together reach {sum(v for v, _ in s):.1f}, more than {LOUD}: {', '.join(n for _, n in s)}")
        if f > end:
            problems.append(f"frame {f}: {s[0][1]} starts after the last camera key ({end})")
    return out, problems


def seconds(path):
    """How long a sound is, decoded as Mine-imator does it; 0 if ffmpeg can't read it. For many .ogg files ffprobe says 3 ms more, which can be a frame."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True, stdin=subprocess.DEVNULL, creationflags=HIDE)
    return len(r.stdout) / 16000


def ringing(folder, d, shots):
    """Sounds that go on for long: their first frame says nothing about how loud they get later. And the one that ends last, if that is after the last key: Mine-imator films until then."""
    files, fps, out = {r["id"]: r["filename"] for r in d["resources"] if r["type"] == "sound"}, d["project"]["tempo"], []
    with ThreadPoolExecutor() as pool:
        long = dict(zip(files, pool.map(lambda f: seconds(folder / f), files.values())))
    end, late = max((int(k) for t in d["timelines"] if t["type"] != "audio" for k in t.get("keyframes", {})), default=0), []
    for t in d["timelines"]:
        for f, v in keys(t) if t["type"] == "audio" else ():
            time = long.get(v.get("SOUND_OBJ"), 0) / (v.get("SOUND_PITCH") or 1) - v.get("SOUND_START", 0) + v.get("SOUND_END", 0)
            last = round(f + time * fps)
            late.append((math.floor(f + max(0, time) * fps) - end, f, t["name"]))
            if time > LONG:
                out.append(f"frame {f}: {t['name']} goes on for {time:.1f} s, until frame {last}, over {sum(f < s[0] <= last for s in shots)} cut(s); fine for music, else cut it: p.sound(..., length=1.5)")
    more, f, name = max(late, default=(0, 0, ""))
    if more > 0:
        out.append(f"frame {f}: {name} ends after the last key ({end}) and makes the film {more} frame(s) longer, in which nobody moves; fine for an end that fades out, else start it earlier or cut it with length= and fade=")
    return out


def gone(folder, d):
    """Files the project needs that are not beside it: Mine-imator shows their places pink and black, or not at all."""
    out = []
    for name in (r["filename"] for r in d["resources"] if r.get("filename") and r["type"] != "fromworld"):
        if not (folder / name).is_file():
            out.append(f"{name} is missing: no picture, model or sound there")
        elif name.endswith((".mimodel", ".json")):  # a model names its own pictures
            for picture in sorted(set(re.findall(r'"texture"\s*:\s*"([^"]+)"', (folder / name).read_text(encoding="utf-8-sig")))):
                if not ((folder / name).parent / picture).is_file():
                    out.append(f"{picture}, a texture of {name}, is missing: it will be pink and black")
    return out


def report(name):
    file, d = load(name)
    shots, problems = project(d)
    problems = gone(file.parent, d) + problems + ringing(file.parent, d, shots)
    fps = d["project"]["tempo"]
    text = [f"{name}: {len(shots)} shots"] + [f"  {a}-{b} ({(b - a + 1) / fps:.1f} s): {', '.join(who[:8]) or 'nobody'}{f' and {len(who) - 8} more' if len(who) > 8 else ''}" for a, b, who in shots]
    return "\n".join(text + [f"{len(problems)} thing(s) to look at:" if problems else "nothing suspicious found; still look at a preview"] + [f"  {p}" for p in problems[:40]])


def film(path):
    """One line about a finished film: how loud, and whether parts are black or stand still."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vf", "scale=480:-2,blackdetect=d=0.2:pic_th=.98,freezedetect=n=.0005:d=1.5", "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL, creationflags=HIDE)
    if r.returncode:
        raise RuntimeError(f"ffmpeg could not read {path}: {r.stderr[-300:]}")
    peak = re.search(r"max_volume: (-?[\d.]+)", r.stderr)
    out = ["no sound" if not peak else "silent" if float(peak[1]) < -60 else f"loudest {peak[1]} dB" + (" (at the limit: may crackle)" if float(peak[1]) >= -.1 else "")]
    out += [f"black {a}-{b} s" for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", r.stderr)]
    out += [f"picture stands still from {a} s" for a in re.findall(r"freeze_start: ([\d.]+)", r.stderr)]
    return ", ".join(out)


if __name__ == "__main__":
    print(film(sys.argv[1]) if sys.argv[1].lower().endswith(".mp4") else report(sys.argv[1]))
