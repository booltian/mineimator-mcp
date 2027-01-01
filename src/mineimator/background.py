"""Runs Mine-imator on a second Windows desktop, so it never takes the user's screen, mouse or keyboard.

    python -m mineimator.background "Mob knocking" scenes/film.mp4          full quality
    python -m mineimator.background "Mob knocking" scenes/draft.mp4 draft   small and quick, to judge before the full quality

Everything goes to that one copy as window messages. Only the copy started here is ever touched or closed.
"""
import bisect
import ctypes as c
import json
import math
import os
import platform
import subprocess
import sys
import time
from ctypes import wintypes as w
from pathlib import Path

import numpy as np

from .config import HIDE, app, interface, small

user, gdi, kernel = c.WinDLL("user32", use_last_error=True), c.WinDLL("gdi32"), c.WinDLL("kernel32", use_last_error=True)
NAME = "Mineimator"
ENUM = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
for f, res, args in (
    (user.CreateDesktopW, w.HANDLE, (w.LPCWSTR, c.c_void_p, c.c_void_p, w.DWORD, w.DWORD, c.c_void_p)),
    (user.SetThreadDesktop, w.BOOL, (w.HANDLE,)),
    (user.EnumDesktopWindows, w.BOOL, (w.HANDLE, ENUM, w.LPARAM)),
    (user.EnumChildWindows, w.BOOL, (w.HWND, ENUM, w.LPARAM)),
    (user.PostMessageW, w.BOOL, (w.HWND, w.UINT, w.WPARAM, w.LPARAM)),
    (user.SendMessageW, c.c_ssize_t, (w.HWND, w.UINT, w.WPARAM, c.c_void_p)),
    (user.SendMessageTimeoutW, c.c_ssize_t, (w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.c_void_p)),
    (user.GetWindowDC, w.HDC, (w.HWND,)),
    (user.ReleaseDC, c.c_int, (w.HWND, w.HDC)),
    (user.PrintWindow, w.BOOL, (w.HWND, w.HDC, w.UINT)),
    (user.GetDlgItem, w.HWND, (w.HWND, c.c_int)),
    (user.GetWindowDpiAwarenessContext, c.c_void_p, (w.HWND,)),
    (user.SetThreadDpiAwarenessContext, c.c_void_p, (c.c_void_p,)),
    (gdi.CreateCompatibleDC, w.HDC, (w.HDC,)),
    (gdi.CreateCompatibleBitmap, w.HBITMAP, (w.HDC, c.c_int, c.c_int)),
    (gdi.SelectObject, w.HGDIOBJ, (w.HDC, w.HGDIOBJ)),
    (gdi.GetDIBits, c.c_int, (w.HDC, w.HBITMAP, w.UINT, w.UINT, c.c_void_p, c.c_void_p, w.UINT)),
    (gdi.DeleteObject, w.BOOL, (w.HGDIOBJ,)),
    (gdi.DeleteDC, w.BOOL, (w.HDC,)),
    (kernel.CreateJobObjectW, w.HANDLE, (c.c_void_p, w.LPCWSTR)),
    (kernel.SetInformationJobObject, w.BOOL, (w.HANDLE, c.c_int, c.c_void_p, w.DWORD)),
    (kernel.AssignProcessToJobObject, w.BOOL, (w.HANDLE, w.HANDLE)),
    (kernel.WaitForSingleObject, w.DWORD, (w.HANDLE, w.DWORD)),
    (kernel.TerminateProcess, w.BOOL, (w.HANDLE, w.UINT)),
    (kernel.CloseHandle, w.BOOL, (w.HANDLE,)),
    (kernel.GetProcAddress, c.c_void_p, (w.HMODULE, c.c_char_p)),
    (kernel.WriteProcessMemory, w.BOOL, (w.HANDLE, c.c_void_p, c.c_char_p, c.c_size_t, c.c_void_p)),
):
    f.restype, f.argtypes = res, args


class STARTUPINFO(c.Structure):
    _fields_ = [("cb", w.DWORD), ("r", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR)] + [(n, w.DWORD) for n in ("x", "y", "xs", "ys", "xc", "yc", "fill", "flags")] + [("show", w.WORD), ("r2", w.WORD), ("r3", c.c_void_p)] + [(n, w.HANDLE) for n in ("i", "o", "e")]


class PROCESS(c.Structure):
    _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


def text(h):
    b = c.create_unicode_buffer(512)
    user.GetWindowTextW(w.HWND(h), b, 512)
    return b.value


def kind(h):
    b = c.create_unicode_buffer(256)
    user.GetClassNameW(w.HWND(h), b, 256)
    return b.value


def find_button(area, green):
    """The Save button in the strip x 1020 to 1140, y 250 to 950: green rows with the flat grey of the box to their left. A slime in the view is just as green."""
    left, right = area[:, :16], area[:, 20:]
    hit = np.min([abs(right - c).max(2) for c in (green, green + (255 - green) * .2)], 0) < 8  # a fifth lighter once it has been pressed
    rows = np.nonzero((hit.mean(1) > .5) & (np.ptp(left, 1).max(1) < 6) & (abs(left - green).max(2).min(1) > 60))[0]
    if len(rows):
        rows = rows[abs(left[rows, 0] - np.median(left[rows, 0], 0)).max(1) < 6]
    if len(rows) < 15 or rows[-1] - rows[0] > 40:
        return None
    ys, xs = np.nonzero(hit[rows[0]:rows[-1] + 1])
    return 1040 + int(np.median(xs)), 250 + int(rows[0]) + int(np.median(ys))


class App:
    """One hidden Mine-imator. Use it from the thread that made it; only `close` and `alive` may come from another."""

    def __init__(self):
        self.count, self.h = 0, None
        interface()
        self.desk = user.CreateDesktopW(NAME, None, None, 0, 0x10000000, None)
        if not self.desk or not user.SetThreadDesktop(self.desk):
            raise c.WinError(c.get_last_error())
        self.job = kernel.CreateJobObjectW(None, None)  # Windows closes Mine-imator when this script ends, however it ends
        limits = (c.c_uint32 * 36)()
        limits[4] = 0x2000
        kernel.SetInformationJobObject(self.job, 9, limits, c.sizeof(limits))
        os.environ.update(QT_FONT_DPI="96", QT_SCALE_FACTOR="1")  # the copy inherits them: from 200% Windows scaling on it would draw everything twice as big
        s, self.p = STARTUPINFO(desktop=NAME, flags=1, show=3), PROCESS()
        s.cb = c.sizeof(s)
        if not kernel.CreateProcessW(str(app() / "Mine-imator.exe"), None, None, None, False, 0, None, str(app()), c.byref(s), c.byref(self.p)):
            raise c.WinError(c.get_last_error())
        if not kernel.AssignProcessToJobObject(self.job, self.p.process):
            self.close()
            raise c.WinError(c.get_last_error())

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def alive(self):
        return kernel.WaitForSingleObject(self.p.process, 0) == 0x102

    def close(self):
        kernel.TerminateProcess(self.p.process, 0)  # our own copy, working on a copy of the project: nothing is lost

    def hush(self):
        """Mine-imator dings after every export, so after every preview, and has no setting for it. In the memory of this one copy MessageBeep now does nothing."""
        if platform.machine() == "AMD64":  # Windows keeps user32 at the same address in every program
            kernel.WriteProcessMemory(self.p.process, kernel.GetProcAddress(user._handle, b"MessageBeep"), b"\xb8\x01\0\0\0\xc3", 6, None)  # mov eax, 1; ret

    def windows(self):
        out = []

        def add(h, _):
            pid = w.DWORD()
            user.GetWindowThreadProcessId(w.HWND(h), c.byref(pid))
            if pid.value == self.p.pid and user.IsWindowVisible(w.HWND(h)):
                out.append(h)
            return True
        user.EnumDesktopWindows(self.desk, ENUM(add), 0)
        return out

    def shot(self, h):
        """The picture inside the window as an array of height x width x RGB. Without the frame, which grows with Windows scaling."""
        r = w.RECT()
        user.GetClientRect(w.HWND(h), c.byref(r))
        wd, hg = r.right, r.bottom
        dc = user.GetWindowDC(h)
        mem = gdi.CreateCompatibleDC(dc)
        bmp = gdi.CreateCompatibleBitmap(dc, wd, hg)
        old = gdi.SelectObject(mem, bmp)
        user.PrintWindow(h, mem, 3)
        gdi.SelectObject(mem, old)
        head = (c.c_int32 * 10)(40, wd, -hg, 1 | 32 << 16)
        px = np.empty((hg, wd, 4), np.uint8)
        gdi.GetDIBits(mem, bmp, 0, hg, px.ctypes.data, head, 0)
        gdi.DeleteObject(bmp), gdi.DeleteDC(mem), user.ReleaseDC(h, dc)
        return px[..., 2::-1].copy()

    def click(self, h, x, y):
        """x, y in the window's client area."""
        at = int(y) << 16 | int(x)
        for msg, wp in ((0x200, 0), (0x201, 1), (0x202, 0)):  # move, press, let go
            user.PostMessageW(h, msg, wp, at)
            # an empty message that waits for its answer: with a big landscape one frame takes long, and a press and its release in the same frame are lost
            user.SendMessageTimeoutW(h, 0, 0, 0, 0, 15000, None)
            time.sleep(.2)

    def ctrl_o(self):
        for msg, key, at in ((0x100, 0x11, 0x1D0001), (0x100, 0x4F, 0x180001), (0x101, 0x4F, 0xC0180001), (0x101, 0x11, 0xC01D0001)):  # Ctrl and O down, O and Ctrl up
            user.PostMessageW(self.h, msg, key, at)
            user.SendMessageTimeoutW(self.h, 0, 0, 0, 0, 15000, None)
            time.sleep(.2)

    def main(self):
        for h in self.windows():
            if kind(h).startswith("Qt"):
                user.SetThreadDpiAwarenessContext(user.GetWindowDpiAwarenessContext(h))  # count in the window's own pixels: with Windows scaling Python gets others
                if self.shot(h).shape[1] > 900:  # the loading window is smaller
                    return h

    def fit(self):
        """Gives the inside of the window the size all button places were measured at, whatever the screen and its scaling are."""
        h, r, whole = w.HWND(self.h), w.RECT(), w.RECT()
        user.ShowWindow(h, 9)
        user.GetClientRect(h, c.byref(r)), user.GetWindowRect(h, c.byref(whole))
        user.SetWindowPos(h, None, -8, -8, 1920 + whole.right - whole.left - r.right, 1057 + whole.bottom - whole.top - r.bottom, 0x414)  # 0x400: may be larger than the screen
        time.sleep(1)
        user.GetClientRect(h, c.byref(r))
        if (r.right, r.bottom) != (1920, 1057):
            raise RuntimeError(f"Mine-imator's window is {r.right}x{r.bottom} inside instead of 1920x1057, so its buttons can't be found")

    def welcome(self):
        """Closes the message of a first start, and reads the colour of the buttons, which depends on the user's theme."""
        def plain(px, x, y):  # an even patch, not a picture of a project
            p = px[y:y + 20, x:x + 6].reshape(-1, 3).astype(int)
            return p.mean(0) if np.ptp(p, 0).max() < 12 else None
        for _ in range(3):
            px = self.shot(self.h)
            button, panel = plain(px, 1086, 573), plain(px, 1062, 573)
            if button is None or panel is None or button[1] - max(button[0], button[2]) < 40 or np.ptp(panel) > 40:
                break
            self.click(self.h, 1120, 583)  # Continue
            time.sleep(1)
        self.green = plain(self.shot(self.h), 1347, 198)  # the edge of New project
        if self.green is None:
            raise RuntimeError("the start screen of Mine-imator looks different from what was measured; is it the 2.0.2 Continuation Build?")

    def press_until_dialog(self, press):
        """Presses again if no file window comes, since a program that is still busy starting misses clicks."""
        for _ in range(4):
            press()
            try:
                return self.wait(self.file_window, 8, "the file window")
            except TimeoutError:
                pass
        raise TimeoutError("Mine-imator does not open its file window. Start it once by hand and close any message it shows")

    def file_window(self):
        return next((h for h in self.windows() if kind(h) == "#32770"), None)

    def dialog(self, path):
        """Fills in the Open or Save window of Windows itself."""
        d = self.wait(self.file_window, 20, "the file window")
        time.sleep(.5)
        kids = []
        user.EnumChildWindows(d, ENUM(lambda k, _: kids.append(k) or True), 0)
        edit = next(k for k in kids if kind(k) == "Edit" and user.GetDlgCtrlID(w.HWND(k)) in (1148, 1001))  # name field: open, save
        user.SendMessageW(edit, 0x0C, 0, c.cast(c.c_wchar_p(str(path)), c.c_void_p))
        time.sleep(.3)
        user.PostMessageW(d, 0x111, 1, user.GetDlgItem(d, 1))
        self.wait(lambda: d not in self.windows(), 20, "the file window to close")

    def wait(self, check, seconds, what):
        end = time.time() + seconds
        while time.time() < end:
            if not self.alive():
                raise RuntimeError("Mine-imator was closed")
            got = check()
            if got:
                return got
            time.sleep(.3)
        raise TimeoutError(f"Mine-imator: waited {seconds} s for {what}")

    def open(self, name, width=None, height=None, first=None, last=None):
        """Opens a copy of a project, if wanted at another size or with only frames first..last selected."""
        folder = app() / "Projects" / name
        d = json.loads((folder / f"{name}.miproject").read_text(encoding="utf-8-sig"))
        self.count += 1
        title = f"hidden {self.count}"  # tells by the window's title when it has loaded
        d["project"]["name"] = title
        if width:
            d["project"].update(video_width=width, video_height=height)
        part = first is not None
        # "null" is how Mine-imator writes no selection; left out, it keeps the one of the project before
        d["project"]["timeline"] = {"marker": first or 0, "region_start": first if part else "null", "region_end": last if part else "null"}
        end = max((int(k) for t in d["timelines"] for k in t.get("keyframes", {})), default=0)
        self.expect = exported(last - first + 1, d["project"]["tempo"]) if part else (exported(end, d["project"]["tempo"])[0], 10 ** 9)  # sounds can make a film longer
        if any(r["type"] == "pack" for r in d["resources"]):
            d["project"]["timeline"]["marker"] = glimpse(d, first or 0)
        copy = folder / "_hidden.miproject"
        copy.write_text(json.dumps(d), encoding="utf-8")
        if not self.h:
            self.h = self.wait(self.main, 180, "the start screen")
            self.hush()
            time.sleep(2)
            self.fit()
            self.welcome()
            self.press_until_dialog(lambda: self.click(self.h, 1278, 207))  # Browse
        else:
            self.press_until_dialog(self.ctrl_o)  # not File > Open project: that draws a picture before all textures are looked up, and what is hidden in it comes one frame late in the film
        self.dialog(copy)
        self.wait(lambda: text(self.h).startswith(title), 180, "the project")
        time.sleep(3)

    def save_button(self):
        """Middle of the green Save button: the box grows with its settings, the rest hangs at fixed distances above it."""
        px = self.shot(self.h).astype(int)
        return find_button(px[250:950, 1020:1140], self.green)

    def box_open(self):
        """The Save button's place, once the box has stopped sliding in."""
        a = self.save_button()
        time.sleep(.3)
        return a if a and a == self.save_button() else None

    def export(self, out, high=True, tell=lambda s: None):
        """Renders the open project, always 24 fps with sound. Returns its size, frame rate and number of frames as text."""
        h, out = self.h, Path(out).resolve()
        if out.exists():
            raise FileExistsError(out)
        for left in (3, 2, 1, 0):
            self.click(h, 109, 15)  # Render
            time.sleep(1)
            self.click(h, 166, 68)  # Render animation
            try:
                x, y = self.wait(self.box_open, 8, "the export box")
                break
            except TimeoutError:
                if not left:
                    raise
        self.click(h, x - 120, y - 163)  # frame rate: it always starts at 30
        time.sleep(.8)
        self.click(h, x - 200, y - 135)  # 24
        time.sleep(.8)
        box = lambda: abs(self.shot(h).astype(int)[y - 67, 798:812] - self.green).max(1).min() < 40
        if box() != high:
            self.click(h, 805, y - 67)
            time.sleep(.8)
        if box() != high:
            raise RuntimeError("could not set high quality rendering")
        self.click(h, x, y)
        self.dialog(out)
        self.wait(lambda: "%" in text(h) or out.exists(), 60, "the export to start")
        quiet = 0
        while quiet < 6:  # a heavy frame can leave the title empty for a moment: only two seconds without % mean finished
            now = text(h)
            quiet = 0 if "%" in now else quiet + 1
            if not quiet:
                tell(now.split(" - ")[0])
            time.sleep(.3)
        got = self.wait(lambda: probe(out), 20, "the finished video")
        if "24/1" not in got:
            raise RuntimeError(f"wrong frame rate: {got}")
        if not self.expect[0] <= int(got.split(",")[3]) <= self.expect[1]:
            raise RuntimeError(f"wrong number of frames: {got}, expected {self.expect[0]}")
        self.wait(self.box_open, 20, "the export box after the export")  # it comes back a moment later
        for up in (436, 363):  # the X, for a custom size and for a standard one
            if self.save_button():
                self.click(h, x + 28, y - up)
                time.sleep(.8)
        if self.save_button():
            raise RuntimeError("the export box did not close")
        width, height, _, frames = got.split(",")[:4]
        return f"{width}x{height}, 24 fps, {frames} frames"


def glimpse(d, first):
    """Changes a project with a texture pack so that everything is in sight for a moment between two frames, and gives back that moment: open the project there.

    Mine-imator looks up a texture only while the thing is in sight, and a pack is still loading when the project opens: what is hidden then comes one frame late.
    The moment is never rendered: at 24 pictures a second the frames of an export are whole ones or up to 23/24 on.
    """
    by, rows, seen = {t["id"]: t for t in d["timelines"]}, {}, {}

    def climb(t, into):
        while t and t["id"] not in into:
            into[t["id"]] = t
            t = by.get(t["parent"])
    for t in d["timelines"]:
        if t["type"] in ("bodypart", "block", "scenery"):  # what has a texture to look up, and all that can hide it
            climb(t, rows)
        if t["type"] in ("camera", "particles", "path") or not t.get("inherit", {}).get("visibility", True):  # in the film even if what carries it is hidden
            climb(t, seen)
        for v in t.get("keyframes", {}).values():
            for x in v.values():
                if isinstance(x, str):  # the target of a hand or a foot, the path something runs on
                    climb(by.get(x), seen)
    shown = lambda t, v: v.get("VISIBLE", t.get("default_values", {}).get("VISIBLE", True))
    rows = [(t, sorted(map(int, t["keyframes"]))) for t in rows.values() if not all(shown(t, v) for v in t.get("keyframes", {}).values())]

    def hidden(at):
        """What is hidden at a frame: the row, its key that counts there and the one it goes to in the export."""
        for t, fs in rows:
            i = bisect.bisect_right(fs, at)
            v = t["keyframes"][str(fs[max(i - 1, 0)])]
            if not shown(t, v):
                yield t, v, t["keyframes"][str(fs[i])] if 0 < i < len(fs) and fs[i] > first else v

    def still(t, v, then):
        """If a new key does no harm: it cuts a move in two, and a camera that rides on the hidden thing would jolt. shortcut: such a thing comes late as before; to change that, key every frame of its move here."""
        usual = t.get("default_values", {})
        return t["id"] not in seen or v.get("TRANSITION") == "instant" or all(v.get(k, usual.get(k)) == then.get(k, usual.get(k)) for k in {*v, *then} - {"VISIBLE", "TRANSITION"})
    if not rows or d["project"]["tempo"] % 1:  # with a tempo like 29.97 the frames fall anywhere
        return first
    if first > 1:
        at = first - 1
    else:
        free = [f for f in range(1, max((fs[-1] for _, fs in rows), default=0)) if not any(str(f) in t["keyframes"] for t, *_ in hidden(f))]
        at = next((f for f in free if all(still(*r) for r in hidden(f))), free[0] if free else None)
        if at is None:
            return first
    for t, v, then in list(hidden(at)):
        if still(t, v, then):
            ks = t["keyframes"]
            ks.pop(str(at), None)  # Mine-imator keeps one key for each whole number; this frame is not in the export
            if min(map(int, ks), default=at) >= at:
                ks["0"] = v
            ks[f"{at}.99"] = {**v, "VISIBLE": True}
            ks.setdefault(str(at + 1), v)
    return at + .995


def exported(frames, tempo):
    """Fewest and most frames that so many frames of a project become: every export has 24 a second."""
    return math.floor(frames * 24 / tempo), math.ceil(frames * 24 / tempo)


def size(name):
    p = json.loads((app() / "Projects" / name / f"{name}.miproject").read_text(encoding="utf-8-sig"))["project"]
    return p["video_width"], p["video_height"]


def probe(film):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height,r_frame_rate,nb_frames", "-of", "csv=p=0", str(film)], capture_output=True, text=True, stdin=subprocess.DEVNULL, creationflags=HIDE)
    return r.stdout.strip() if r.returncode == 0 else ""


if __name__ == "__main__":
    name, out = sys.argv[1:3]
    if Path(out).exists():
        raise FileExistsError(out)
    draft = "draft" in sys.argv[3:]
    with App() as a:
        a.open(name, *(small(*size(name)) if draft else ()))
        print(out, a.export(out, not draft, lambda s: print(s, end="\r", flush=True)))
