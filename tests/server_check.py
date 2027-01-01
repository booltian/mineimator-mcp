"""Talks to the server like Claude does: build, check, preview, render, status, and the refusals. Starts Mine-imator; about two minutes.

python tests/server_check.py      works in a temporary folder, but writes the project "Server check"
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np

from mineimator.config import app

WORK = Path(tempfile.mkdtemp(prefix="mineimator-check-"))
(WORK / "scenes").mkdir()
s = subprocess.Popen([sys.executable, "-m", "mineimator.server"], env={**os.environ, "MINEIMATOR_DIR": str(app()), "MINEIMATOR_WORK": str(WORK)}, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
n = 0


def ask(method, **params):
    global n
    n += 1
    s.stdin.write(json.dumps({"jsonrpc": "2.0", "id": n, "method": method, "params": params}) + "\n")
    s.stdin.flush()
    r = json.loads(s.stdout.readline())
    assert r["id"] == n, r
    return r.get("result", r)


def tool(name, bad=False, **args):
    t = time.time()
    r = ask("tools/call", name=name, arguments=args)
    word = " ".join(c.get("text", "[picture]") for c in r["content"])
    print(f"{name} {time.time() - t:.1f} s: {word[:300]}", flush=True)
    assert bool(r.get("isError")) == bad, word
    return r["content"]


def pictures(film):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(WORK / "scenes" / film), "-vf", "scale=96:54", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 54, 96, 3).astype(int)


def jump(pics):
    """The picture that differs most from the one before."""
    return 1 + int(abs(np.diff(pics, axis=0)).mean((1, 2, 3)).argmax())


CODE = """from mineimator import Project, B
p = Project('Server check', 1920, 1080, 24, 'balanced')
p.block('grass_block', (-4, -4, -1), (8, 8, 1))
z = p.char('zombie').at(-2 * B, 0, 0, rot_z=90)
z.key(48, pos_x=2 * B)
p.char('creeper').at(0, 3 * B, 0, visible=False, ease='instant').key(14, 'instant', visible=True)
p.camera().look(0, (0, 6 * B, 2.5 * B), (0, 0, B))
print(p.save())"""
try:
    assert ask("initialize", protocolVersion="2025-06-18")["serverInfo"]["name"] == "mineimator"
    assert len(ask("tools/list")["tools"]) == 10
    tool("build", code=CODE)
    assert "Server check: 1920x1080" in tool("projects")[0]["text"]
    assert "0-48 (2.0 s): creeper, zombie" in tool("check", project="Server check")[0]["text"]
    pic = tool("preview", project="Server check", frames=[0, 12, 24, 40])
    (WORK / "server-check.jpg").write_bytes(base64.b64decode(pic[0]["data"]))
    t = time.time()
    tool("preview", project="Server check", frames=[20])
    assert time.time() - t < 5, "the second look should come from the first"
    film = f"server-check-{int(time.time())}.mp4"
    tool("render", project="Server check", out=film, first=10, last=19)
    assert "1920x1080, 24 fps, 10 frames" in tool("status", wait=60)[0]["text"]
    at = 10 + jump(pictures(film))
    assert at == 14, f"the creeper shows up in frame {at}, not 14: in every project after the first, things came one frame late once"
    with zipfile.ZipFile(WORK / "pack.zip", "w") as z:
        z.writestr("pack.mcmeta", '{"pack": {"pack_format": 46, "description": "empty"}}')
    tool("build", code=CODE.replace("print(", f"p.pack({str(WORK / 'pack.zip')!r})\nprint("))
    whole = film.replace("check-", "check-whole-")
    tool("render", project="Server check", out=whole, draft=True)  # must not keep the selection of the one before
    got = tool("status", wait=60)[0]["text"].split(whole)[1]
    assert "960x540, 24 fps" in got and int(got.split(" frames")[0].split()[-1]) >= 48, got
    at = jump(pictures(whole))
    assert at == 14, f"the creeper shows up in frame {at}, not 14: with a texture pack everything came one frame late at first"
    tool("render", bad=True, project="Server check", out=film)
    tool("preview", bad=True, project="No such project", frames=[1])
    tool("build", bad=True, code="1 / 0")
    tool("stop")
    print("ok")
finally:
    s.stdin.close()
    s.wait(15)
shutil.rmtree(WORK)  # only if all went well: else its films are worth a look
