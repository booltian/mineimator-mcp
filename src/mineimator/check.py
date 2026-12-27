"""Finds mistakes in a project without rendering it, and in a finished film without watching it.

python -m mineimator.check "Project name"      shots, who is in the picture, likely mistakes
python -m mineimator.check film.mp4            loudness, black and frozen parts

It knows positions, not walls: a mob behind a house counts as seen. Moves are taken as straight and folders as not turned, so "who" is a good guess.
"""
import json
import math
import re
import subprocess
import sys
from pathlib import Path

from .config import HIDE, app

LOUD = 1.6       # sounds that start together add up; above this they clip
DRIFT = 2.0      # seconds: a limb that takes longer than this for one move was probably forgotten
MIXED = 25       # degrees a limb has to turn in that time to count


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


def forward(ks, f):
    x, z = (math.radians(value(ks, f, k)) for k in ("ROT_X", "ROT_Z"))
    return math.sin(z) * math.cos(x), math.cos(z) * math.cos(x), -math.sin(x)


def eye(ks, f):
    at, look = [value(ks, f, k) for k in ("POS_X", "POS_Y", "POS_Z")], forward(ks, f)
    if value(ks, f, "CAM_ROTATE", False):
        far = value(ks, f, "CAM_ROTATE_DISTANCE", 0)
        at = [p - far * d for p, d in zip(at, look)]
    return at, look


def project(d):
    """(shots as (first, last, names seen in the middle), problems) of a loaded project."""
    lines, fps = d["timelines"], d["project"]["tempo"]
    by, problems = {t["id"]: t for t in lines}, []
    every = {t["id"]: keys(t) for t in lines}
    cams = [t for t in lines if t["type"] == "camera" and every[t["id"]]]
    cam = next((t for t in cams if t["id"] == d["project"].get("view_main_camera")), cams[0] if cams else None)
    if not cam:
        return [], ["there is no camera with keys: the film would show the free view"]
    ck = every[cam["id"]]
    shots, end = cuts(ck), ck[-1][0]
    if len(ck) == 1:  # a camera that never moves films until the last thing has happened
        end = max(ks[-1][0] for t in lines if t["type"] != "audio" and (ks := every[t["id"]]))
        shots = [(ck[0][0], end)]
    late = max(((ks[-1][0], t["name"]) for t in lines if t["type"] != "audio" and (ks := every[t["id"]])), default=(0, ""))
    if len(ck) > 1 and late[0] > end + fps:
        problems.append(f"the film runs on to frame {late[0]}, {(late[0] - end) / fps:.1f} s after the camera's last key, because of {late[1]}")
    if ck[0][0] > 0:
        problems.append(f"the camera's first key is at frame {ck[0][0]}, not 0")

    def place(t, f):
        at = [0, 0, 0]
        while t:
            at = [p + value(every[t["id"]], f, k) for p, k in zip(at, ("POS_X", "POS_Y", "POS_Z"))]
            t = by.get(t["parent"])
        return at

    def seen(t, f):
        while t:
            if value(every[t["id"]], f, "VISIBLE", True) is False or t.get("hide"):
                return False
            t = by.get(t["parent"])
        return True
    mobs = [t for t in lines if t["type"] == "char"]
    wide = d["project"]["video_width"] / d["project"]["video_height"]
    out = []
    for a, b in shots:
        mid, names = (a + b) // 2, []
        at, (fx, fy, fz) = eye(ck, mid)
        flat = math.hypot(fx, fy) or 1e-9
        right, up = (fy / flat, -fx / flat, 0), (-fx * fz / flat, -fy * fz / flat, flat)
        tan = math.tan(math.radians(value(ck, mid, "CAM_FOV", 45)) / 2)
        for m in mobs:
            if not seen(m, mid):
                continue
            x, y, z = place(m, mid)
            v = x - at[0], y - at[1], z + 20 * value(every[m["id"]], mid, "SCA_Z", 1) - at[2]  # about chest height
            deep = v[0] * fx + v[1] * fy + v[2] * fz
            if deep < 4 and math.hypot(v[0], v[1]) < 8 and abs(v[2]) < 20:
                problems.append(f"frame {mid}: the camera is inside {m['name']}")
            elif deep > 0 and abs(sum(p * q for p, q in zip(v, right))) < deep * tan * wide and abs(sum(p * q for p, q in zip(v, up))) < deep * tan:
                names.append((deep, m["name"]))
        names = [n for _, n in sorted(names)]
        out.append((a, b, names))
        if mobs and not names:
            problems.append(f"frames {a}-{b}: no mob in the middle of this shot")
        if b - a > 8 * fps:
            problems.append(f"frames {a}-{b}: one shot of {(b - a) / fps:.1f} s without a cut")
        if value(every.get(next((t["id"] for t in lines if t["type"] == "background"), ""), []), mid, "BG_GROUND_SHOW", True) and at[2] < 0:
            problems.append(f"frame {mid}: the camera is under the ground")

    for t in lines:
        if t["type"] != "bodypart":
            continue
        owner = by.get(t.get("part_of"), {}).get("name", "?")
        for (a, u), (b, v) in zip(every[t["id"]], every[t["id"]][1:]):
            turn = max((abs(u.get(k, 0) - v.get(k, 0)) for k in ("ROT_X", "ROT_Y", "ROT_Z", "BEND_ANGLE_X")), default=0)
            if b - a > DRIFT * fps and turn > MIXED and u.get("TRANSITION") != "instant" and seen(by[t["part_of"]], (a + b) // 2):
                problems.append(f"frames {a}-{b}: {owner}'s {t['model_part_name']} drifts {turn:.0f} degrees over {(b - a) / fps:.1f} s; repeat the pose with key({b} - a few frames)")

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


def report(name):
    _, d = load(name)
    shots, problems = project(d)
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
