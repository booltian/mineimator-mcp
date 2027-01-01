"""MCP server: lets Claude build, look at and render Mine-imator projects without the program being open.

Speaks MCP over stdin/stdout (JSON-RPC, one message per line), so it needs no MCP package. Start: mineimator-mcp
Self-check, about two minutes: python tests/server_check.py
"""
import base64
import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from . import __version__, check as checks, config
from .config import HERE, HIDE, app, game_sounds, small, work as folder

IDLE = 600  # seconds without work before the hidden Mine-imator is closed
TMP = Path(tempfile.mkdtemp(prefix="mineimator-server-"))
ALIVE = open(TMP / "alive", "w")  # never closed while this server lives, and Windows deletes no open file: see sweep()
INSTRUCTIONS = f"""Makes Minecraft animations in Mine-imator. The program does not have to be open: a hidden copy is started when needed.
Call `guide` before writing a scene, and `catalog` for the names of mobs, blocks, items and particles. If anything fails at the start, call `doctor`.
Scenes are Python scripts in {folder() / 'scenes'} that use `from mineimator import B, PaintedFace, Project, hop`.
Usual order: build (writes the project) -> check (mistakes, without rendering) -> preview (look at the frames, fix, repeat) -> render -> status until it is done.
The first preview or render takes about 45 s longer, because Mine-imator has to start. Rebuilding overwrites a project."""


class Worker(threading.Thread):
    """The only thread that touches Mine-imator; one job at a time."""

    def __init__(self):
        super().__init__(daemon=True)
        self.jobs, self.todo, self.app = [], queue.Queue(), None
        self.start()

    def add(self, name, out, high, **changes):
        job = {"project": name, "out": str(out), "state": "waiting", "done": threading.Event()}
        self.jobs.append(job)
        self.todo.put((job, name, out, high, changes))
        return job

    def run(self):
        while True:
            try:
                job, name, out, high, changes = self.todo.get(timeout=IDLE)
            except queue.Empty:
                self.close()
                continue
            if job["state"] == "stopped":
                continue
            try:
                from .background import App  # Windows only; the other tools work without it
                if not self.app or not self.app.alive():
                    job["state"] = "starting Mine-imator"
                    self.app = App()
                job["state"] = "opening the project"
                try:
                    self.app.open(name, **changes)
                except (TimeoutError, RuntimeError) as e:  # once more with a fresh copy: now and then it misses a click, and it often crashes on closing a project with a texture pack, and p.glow() makes two
                    if job["state"] == "stopped" or isinstance(e, RuntimeError) and self.app.alive():
                        raise
                    self.close()
                    self.app = App()
                    self.app.open(name, **changes)
                job["state"] = "starting the export"
                job["result"] = self.app.export(out, high, lambda s: job.update(state=s))
                if not str(out).startswith(str(TMP)):
                    job["state"] = "checking the film"
                    job["result"] += "; " + checks.film(out)
                job["state"] = "done"
            except Exception as e:
                if job["state"] != "stopped":
                    job["state"] = f"failed: {e}{self.picture()}"
                self.close()  # start clean next time
            job["done"].set()

    def picture(self):
        """What the hidden program shows, saved for finding out why something failed."""
        try:
            from PIL import Image
            out = TMP / f"failed-{time.time_ns()}.png"
            Image.fromarray(self.app.shot(self.app.h)).save(out)
            return f" (what it showed: {out})"
        except Exception:
            return ""  # closed already, or not started

    def close(self):
        app, self.app = self.app, None
        if app:
            app.close()

    def stop(self):
        n = 0
        for j in self.jobs:
            if not j["done"].is_set():
                j["state"] = "stopped"
                j["done"].set()
                n += 1
        self.close()
        return n


def sweep():
    """Clears the previews of servers that were killed. If its file "alive" can't be deleted, a server still lives."""
    for old in TMP.parent.glob("mineimator-server-*"):
        try:
            (old / "alive").unlink()
        except OSError:
            continue
        shutil.rmtree(old, ignore_errors=True)


work = Worker()
cache = {}


def doctor():
    rows = config.doctor()
    bad = sum(s == "MISSING" for _, s, _ in rows)
    return "\n".join(f"{s:8} {what}: {detail}" for what, s, detail in rows) + ("\nEverything needed is there." if not bad else f"\n{bad} thing(s) to fix first.")


def guide(topic=""):
    text = "\n".join((HERE / "docs" / f).read_text(encoding="utf-8") for f in ("GUIDE.md", "MODS.md", "APP.md"))
    parts = [p for p in re.split(r"(?m)^(?=#{2,3} )", text) if p.startswith("##")]
    titles = [p.splitlines()[0].lstrip("# ") for p in parts]
    if topic == "all":
        return text
    if topic.lower() in ("mods", "app"):
        return (HERE / "docs" / f"{topic.upper()}.md").read_text(encoding="utf-8")
    if not topic:
        return parts[0] + "\nTopics: " + "; ".join(titles[1:]) + "\nAsk for one or more with `topic`, by a word from the title or the text, or 'all'."
    hits = [p for p, n in zip(parts, titles) if topic.lower() in n.lower()] or [p for p in parts if topic.lower() in p.lower()]
    if not hits:
        raise ValueError(f"nothing about {topic!r}. Topics: {'; '.join(titles)}")
    return "\n".join(hits)


KINDS = {"mob": "characters", "block": "blocks", "special": "special_blocks", "item": "item_textures"}


def catalog(kind, search=""):
    """Names to use in a scene; with one exact hit also its settings and body parts."""
    from .scene import Project, _as_variant, assets
    if kind in ("particles", "scenery"):
        names = sorted(f.stem for f in (app() / {"particles": "Particles", "scenery": "Schematics"}[kind]).rglob("*.miparticles" if kind == "particles" else "*.schematic"))
    elif kind in KINDS:
        names = sorted({a.removeprefix("item/") if isinstance(a, str) else a["name"] for a in assets()[KINDS[kind]] if isinstance(a, str) or a.get("name")})
    elif kind == "sound":
        names = sorted(game_sounds())
    else:
        raise ValueError(f"kind is one of {[*KINDS, 'particles', 'scenery', 'sound']}")
    hits = [n for n in names if search.lower() in n.lower()]
    if not hits:
        raise ValueError(f"no {kind} with {search!r} in its name{_as_variant(KINDS[kind], search) if kind in ('mob', 'block', 'special') else ''}")
    text = f"{len(hits)} of {len(names)}: {', '.join(hits[:400])}{' ...' if len(hits) > 400 else ''}"
    one = search if search in hits else hits[0] if len(hits) == 1 else None
    if one and kind in ("mob", "block", "special"):
        a = next(a for a in assets()[KINDS[kind]] if a.get("name") == one)
        states = {k: [v["value"] if isinstance(v, dict) else v for v in vs] for k, vs in a.get("states", {}).items()}
        text += f"\n{one}: settings {json.dumps(states)}, normally {a.get('default_state') or 'none'}"
        if kind != "block":
            text += f"\nbody parts: {', '.join(getattr(Project('catalog'), 'char' if kind == 'mob' else 'special')(one).parts)}"
    return text


def info(name):
    f, d = checks.load(name)
    last = max((int(k) for t in d["timelines"] for k in t.get("keyframes", {})), default=0)
    return f, d["project"], last


def projects():
    out = []
    for f in sorted((app() / "Projects").glob("*/*.miproject"), key=lambda f: -f.stat().st_mtime):
        if f.stem == f.parent.name:
            _, p, last = info(f.stem)
            out.append(f"{f.stem}: {p['video_width']}x{p['video_height']}, last key at frame {last} ({last / p['tempo']:.1f} s), saved {time.strftime('%d %b %H:%M', time.localtime(f.stat().st_mtime))}")
    return "\n".join(out) or "no projects yet"


def check(project):
    return checks.report(project)


def build(script="", args="", code=""):
    if bool(script) == bool(code):
        raise ValueError("give either script or code")
    if script:
        path = (folder() / "scenes" / script).resolve()
        if not path.is_file():
            path = (folder() / script).resolve()
        if not path.is_file():
            raise ValueError(f"no such script: {script}; looked in {folder() / 'scenes'} and {folder()}")
        cmd = [sys.executable, str(path), *args.split()]
    else:
        cmd = [sys.executable, "-c", code]
    paths = os.pathsep.join(p for p in (str(HERE.parent), os.environ.get("PYTHONPATH")) if p)
    start = time.time()
    r = subprocess.run(cmd, cwd=folder(), env={**os.environ, "PYTHONPATH": paths, "PYTHONIOENCODING": "utf-8"}, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, stdin=subprocess.DEVNULL, creationflags=HIDE)
    text = (r.stdout + r.stderr).strip()[-6000:]
    if r.returncode:
        raise RuntimeError(text)
    saved = [str(f) for f in (app() / "Projects").glob("*/*.miproject") if f.stem == f.parent.name and f.stat().st_mtime >= start]
    return "\n".join([text or "ok", *(f"saved: {f}" for f in saved if f not in text)])


def preview(project, frames=None, high=False):
    f, p, _ = info(project)
    if not frames:
        shots = checks.project(checks.load(project)[1])[0]
        frames = [(a + b) // 2 for a, b, _ in shots[::-(-len(shots) // 20) or 1]]
    frames = sorted({int(i) for i in frames})
    if not frames or frames[0] < 0 or len(frames) > 20:
        raise ValueError("give 1 to 20 frame numbers")
    w, h = small(p["video_width"], p["video_height"])
    stamp = f.stat().st_mtime_ns
    film, first = next((v for (n, s, q, a, b), v in cache.items() if (n, s, q) == (project, stamp, high) and a <= frames[0] and b >= frames[-1]), (None, 0))
    if not film:
        first, film = frames[0], TMP / f"{len(work.jobs)}-{time.time_ns()}.mp4"
        job = work.add(project, film, high, width=w, height=h, first=first, last=max(frames[-1], first + 1))
        job["done"].wait()
        if job["state"] != "done":
            raise RuntimeError(job["state"])
        cache[project, stamp, high, first, frames[-1]] = film, first
    at = [int((i - first) * 24 / p["tempo"]) for i in frames]  # an export has 24 frames a second, whatever the project has
    own = sorted(set(at))
    pick = "+".join(f"eq(n\\,{i})" for i in own)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(film), "-vf", f"select='{pick}'", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True, stdin=subprocess.DEVNULL, creationflags=HIDE).stdout
    pics = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    pics = [pics[own.index(i)] for i in at if own.index(i) < len(pics)]
    cols = 1 if len(pics) == 1 else 2 if len(pics) <= 4 else 3 if len(pics) <= 9 else 4
    tw = min(w, 1800 // cols)
    th = round(h * tw / w)
    sheet = Image.new("RGB", (cols * tw, -(-len(pics) // cols) * th))
    for i, (n, px) in enumerate(zip(frames, pics)):
        im = Image.fromarray(px).resize((tw, th))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, 14 + 9 * len(str(n)), 20), fill="black")
        d.text((6, 2), str(n), fill="white", font_size=15)
        sheet.paste(im, (i % cols * tw, i // cols * th))
    b = io.BytesIO()
    sheet.save(b, "JPEG", quality=88)
    note = "" if len(pics) == len(frames) else f"; the film ends before frame {frames[len(pics)]}"
    return [{"type": "image", "mimeType": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}, {"type": "text", "text": f"{project}, frames {frames[:len(pics)]}{note}"}]


def render(project, out, first=None, last=None, draft=False):
    _, p, _ = info(project)
    if (first is None) != (last is None):
        raise ValueError("give both first and last, or neither")
    if first is not None and not 0 <= first <= last:
        raise ValueError(f"first={first}, last={last}: first has to come before last")
    path = (folder() / "scenes" / out).resolve()
    if path.suffix != ".mp4" or not path.parent.is_dir():
        raise ValueError(f"out must be an .mp4 in an existing folder; {path.parent} was looked for")
    if path.exists() or any(j["out"] == str(path) and not j["done"].is_set() for j in work.jobs):
        raise ValueError(f"{path} exists already; choose a new name")
    size = dict(zip(("width", "height"), small(p["video_width"], p["video_height"]))) if draft else {}
    work.add(project, path, not draft, first=first, last=last, **size)
    return f"Started: {path}. Ask status for progress."


def status(wait=0):
    films = [j for j in work.jobs if not j["out"].startswith(str(TMP))]
    end = time.time() + min(wait, 100)
    while time.time() < end and any(not j["done"].is_set() for j in films):
        time.sleep(.5)
    lines = [f"{j['out']}: {j['state']}{'  ' + j['result'] if j.get('result') else ''}" for j in films[-10:]]
    return "\n".join(lines or ["no renders yet"]) + f"\nhidden Mine-imator: {'open' if work.app else 'closed'}"


def stop():
    return f"stopped {work.stop()} job(s); the hidden Mine-imator is closed"


S, I, B = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
NAME = {**S, "description": "Name of the project, as `build` and `projects` give it"}
TOOLS = {  # function: what it does, its inputs, which are required
    doctor: ("Look whether everything needed is here: Windows, Mine-imator, its interface scale and unpacked files, ffmpeg, the work folder, and Minecraft Java as an extra. Returns a line for each, OK, MISSING (with what is wrong) or optional, and then how many things to fix. Installs and changes nothing. Call it first on a new computer or when something fails; mistakes in a scene are found by `check`.", {}, []),
    guide: ("Read how to write scenes: the tested values for posing, walking, camera, light, faces, worlds, particles and sound. Returns Markdown: without `topic` a first scene and the list of topics, with one every chapter about it, or an error with the list if there is none. Changes nothing. Call it before writing a scene; the names of mobs, blocks and items are in `catalog`.",
            {"topic": {**S, "description": "A word such as 'posing', 'camera' or 'villager', or 'all' for the whole guide, which is long"}}, []),
    catalog: ("Look up the names a scene can use: mobs, blocks, special blocks, items, particle effects, scenery or Minecraft's own sounds. Returns the names that contain `search`, at most 400, or an error if there are none. An exact name, or the only one found, also gives the settings of a mob or block, and the body parts of a mob or special block. Changes nothing. How to use the names in a scene is in `guide`.",
              {"kind": {**S, "enum": ["mob", "block", "special", "item", "particles", "scenery", "sound"], "description": "special: things with a shape of their own, such as a chest, a boat or a sign. scenery: buildings and landscapes that come with Mine-imator"}, "search": {**S, "description": "Part of the name, such as 'camel' or 'villager'; without it, all names"}}, ["kind"]),
    projects: ("List the projects in Mine-imator's `Projects` folder, also those made by hand in the program. Returns a line for each, the last saved first: its name, the size of the picture, the last keyframe with its time in seconds, and when it was saved; or 'no projects yet'. Changes nothing. Call it for the exact name that `check`, `preview` and `render` need, or before `build`, which overwrites a project of the same name. `check` says what is in a project.", {}, []),
    build: ("Run a scene script, which writes its Mine-imator project. Give either `script` (a file in scenes/, or a full path) with optional `args`, or `code` for a quick test, not both. Returns what the script printed and where the project was saved, or its error. Overwrites a project of the same name without asking, with all changes made by hand in the program. The script runs like any program on this computer, for 5 minutes at most. Then call `check`.",
            {"script": {**S, "description": "A Python file in scenes/, such as 'hello.py', or its full path"}, "args": {**S, "description": "Space-separated, for example '1920 1080'"}, "code": {**S, "description": "Python, starting with: from mineimator import B, Project"}}, []),
    check: ("Find mistakes in a built project without rendering it, usually in a few seconds. Returns every shot with its frames, length and who is in it, then up to 40 problems with their frames: mobs inside blocks or floating over a path, hands inside the own head, limbs that drift, sounds that clip, go on too long or make the film longer, missing textures, a camera inside a mob or under the ground. Changes nothing. Call it after `build` and before `preview`, which shows the real picture; for trouble with the installation there is `doctor`.", {"project": NAME}, ["project"]),
    preview: ("See frames of a project as one JPEG with the frame numbers on it; without `frames`, the middle of every shot (from one cut of the camera to the next), 20 at most. Changes nothing in the project. Waits until the picture is there: about 45 s longer when the hidden Mine-imator has to start first. For a film there is `render`. Everything from the first to the last of them is rendered: more frames inside that stretch are instant until the project is rebuilt, and with `high` keep them within about 40 frames.",
              {"project": NAME, "frames": {"type": "array", "items": I, "minItems": 1, "maxItems": 20}, "high": {**B, "description": "With real shadows and light; slower"}}, ["project"]),
    render: ("Render a project to an MP4 with sound, in the background. The picture has the size the scene gave the project, such as 1920x1080 or 1080x1920; `projects` shows it. It always has 24 frames a second. Never overwrites a file. First with `draft` for the user's notes; in full quality only when they are happy with it.",
             {"project": NAME, "out": {**S, "description": "New file name; lands in scenes/"}, "first": {**I, "description": "Only from this frame"}, "last": {**I, "description": "up to and including this one"}, "draft": {**B, "description": "Small (960 on the long side) and with plain light, but with all sound: a film of 30 s takes about a minute. Show the user this one first"}}, ["project", "out"]),
    status: ("Report how far the films started with `render` are. Returns a line for each of the last 10: the file, and whether it is waiting, rendering (in percent), done (with its loudest sound and any black or frozen parts), stopped or failed (with the reason); then whether the hidden Mine-imator is open. Answers at once, or with `wait` when all are finished or the time is up. Changes nothing; `stop` ends them. Previews are not in it.", {"wait": {**I, "description": "Wait up to this many seconds (100 at most) for them to finish"}}, []),
    stop: ("Stop all renders and previews and close the hidden Mine-imator. What is not finished is lost and has to be started again; finished films stay, and a Mine-imator that the user opened is not touched. Returns how many were stopped. The next `preview` or `render` starts the hidden one again.", {}, []),
}
READS = doctor, guide, catalog, projects, check, status
BY_NAME = {f.__name__: f for f in TOOLS}
lock = threading.Lock()


def send(msg):
    with lock:
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", **msg}) + "\n")
        sys.stdout.flush()


def call(i, name, args):
    try:
        got = BY_NAME[name](**args)
        res = {"content": got if isinstance(got, list) else [{"type": "text", "text": got}]}
    except Exception as e:
        res = {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}
    send({"id": i, "result": res})


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.platform == "win32":  # elsewhere an open file can be deleted
        sweep()
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            m = json.loads(line)
        except ValueError:
            send({"id": None, "error": {"code": -32700, "message": "not valid JSON"}})
            continue
        i, method, params = m.get("id"), m.get("method"), m.get("params") or {}
        if i is None:
            continue  # notifications need no answer
        if method == "initialize":
            send({"id": i, "result": {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}}, "serverInfo": {"name": "mineimator", "version": __version__}, "instructions": INSTRUCTIONS}})
        elif method == "ping":
            send({"id": i, "result": {}})
        elif method == "tools/list":
            send({"id": i, "result": {"tools": [{"name": f.__name__, "description": d, "inputSchema": {"type": "object", "properties": p, "required": r},
                                                    "annotations": {"readOnlyHint": f in READS, "destructiveHint": f in (build, stop), "openWorldHint": f is build}} for f, (d, p, r) in TOOLS.items()]}})
        elif method == "tools/call" and params.get("name") in BY_NAME:
            threading.Thread(target=call, args=(i, params["name"], params.get("arguments") or {}), daemon=True).start()
        else:
            send({"id": i, "error": {"code": -32601, "message": f"unknown: {method} {params.get('name', '')}"}})
    work.stop()
    ALIVE.close()
    shutil.rmtree(TMP, ignore_errors=True)  # its own previews
    lock.acquire()  # and never given back: Python crashes if it ends while a thread is still writing an answer


if __name__ == "__main__":
    main()
