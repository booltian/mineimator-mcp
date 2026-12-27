"""Where things are: Mine-imator, the user's work folder and ffmpeg.

MINEIMATOR_DIR   the folder with Mine-imator.exe; without it the usual places are searched
MINEIMATOR_WORK  the folder that holds scenes/ and worlds/; without it, the folder the server or script was started in
"""
import json
import os
import shutil
import sys
from functools import cache
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"
HIDE = 0x08000000 if sys.platform == "win32" else 0  # no console window for helper programs


def small(w, h):
    """The size of previews and drafts: 960 on the long side."""
    k = min(1, 960 / max(w, h))
    return round(w * k / 2) * 2, round(h * k / 2) * 2


def work():
    return Path(os.environ.get("MINEIMATOR_WORK") or Path.cwd()).resolve()


@cache
def app():
    """Mine-imator's folder."""
    if given := os.environ.get("MINEIMATOR_DIR"):
        if not (Path(given) / "Mine-imator.exe").is_file():
            raise FileNotFoundError(f"MINEIMATOR_DIR is {given}, but there is no Mine-imator.exe in it")
        return Path(given)
    home = Path.home()
    for place in (work(), home / "Desktop", home / "Documents", home / "Downloads", Path("C:/"), Path("C:/Program Files"), Path("C:/Program Files (x86)"), home / "AppData/Roaming", home / "AppData/Local"):
        for depth in ("Mine-imator*/Mine-imator.exe", "Mine-imator*/*/Mine-imator.exe"):
            if found := sorted(place.glob(depth)):
                return found[-1].parent  # the highest version number
    raise FileNotFoundError("Mine-imator was not found. Set MINEIMATOR_DIR to the folder that holds Mine-imator.exe")


@cache
def version():
    """The Minecraft version whose blocks and mobs Mine-imator uses, such as 26.2."""
    try:
        v = json.loads((app() / "Data/settings.midata").read_text(encoding="utf-8-sig"))["assets"]["version"]
        if (app() / f"Data/Minecraft/{v}.midata").is_file():
            return v
    except (OSError, KeyError, ValueError):
        pass  # not started yet: take what it came with
    found = sorted((app() / "Data/Minecraft").glob("*.midata"), key=lambda f: [int(n) if n.isdigit() else 0 for n in f.stem.split(".")])
    if not found:
        raise FileNotFoundError(f"no Minecraft assets in {app() / 'Data/Minecraft'}")
    return found[-1].stem


def assets_dir():
    """Mine-imator unpacks these itself the first time it starts."""
    return Path(os.environ.get("APPDATA", "")) / f"Mine-imator/Minecraft_unzip/{version()}/assets/minecraft"


@cache
def game_sounds():
    """{"mob/villager/no1": its file} out of the Minecraft on this PC, all versions together; the one played last wins."""
    out = {}
    for home in (Path.home() / ".gradle/caches/fabric-loom/assets", Path.home() / "AppData/Roaming/.minecraft/assets"):
        for index in sorted(home.glob("indexes/*.json"), key=lambda f: f.stat().st_mtime):
            for name, o in json.loads(index.read_text(encoding="utf-8"))["objects"].items():
                if name.startswith("minecraft/sounds/") and name.endswith(".ogg"):
                    out[name[17:-4]] = home / "objects" / o["hash"][:2] / o["hash"]
    if not out:
        raise FileNotFoundError("no Minecraft sounds on this PC: start the game once in its launcher")
    return out


def doctor():
    """(what, is it fine, detail) for everything that is needed."""
    out = []

    def test(what, fn, needed=True):
        try:
            out.append((what, "OK", str(fn())))
        except Exception as e:
            out.append((what, "MISSING" if needed else "optional", str(e)))

    def windows():
        if sys.platform != "win32":
            raise OSError("rendering needs Windows; writing scenes works anywhere")
        return sys.getwindowsversion().build

    def screen():
        import ctypes as c
        w, h = (c.windll.user32.GetSystemMetrics(i) for i in (0, 1))
        if w < 1920 or h < 1080:
            raise OSError(f"{w}x{h}: the main screen must be at least 1920x1080 (with Windows scaling at 100%)")
        return f"{w}x{h}"

    def tool(name):
        if not (path := shutil.which(name)):
            raise OSError("not on PATH: winget install Gyan.FFmpeg, then restart this program")
        return path

    def unpacked():
        if not (d := assets_dir() / "models/character").is_dir():
            raise OSError(f"{d} is not there: start Mine-imator once by hand and let it finish loading")
        return d

    def jar():
        from .structures import jar
        return jar().filename
    test("Windows", windows), test("Screen", screen), test("Mine-imator", app), test("Minecraft assets", version), test("Unpacked models", unpacked)
    test("ffmpeg", lambda: tool("ffmpeg")), test("ffprobe", lambda: tool("ffprobe"))
    test("Minecraft Java (only for villages, houses and its sounds)", jar, False)
    test("Work folder", work)
    return out
