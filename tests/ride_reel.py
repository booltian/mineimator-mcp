"""Riding: every mount with somebody on it, standing, from the side and from the front; then a horse from a walk to a trot, a gallop and a halt, and every mount at full speed.

python tests/ride_reel.py [width height], then render "Ride reel"
"""
import sys

from mineimator import Project
from mineimator.ride import Rider, cycle, pace, ride

MOUNTS = (  # mount, rider, how high the camera looks, states of both
    ("horse", "human", 26, dict(saddle="true"), {}), ("pig", "human", 20, dict(saddle="true"), {}), ("camel", "human", 40, dict(saddle="true"), {}), ("strider", "piglin", 34, dict(saddle="true"), dict(variant="zombified_piglin")),
    ("ravager", "illager", 42, {}, dict(variant="vindicator")), ("spider", "skeleton", 18, {}, {}), ("chicken", "zombie", 14, {}, dict(variant="zombie_baby")), ("zombie", "zombie", 28, {}, dict(variant="zombie_baby")),
    ("polar_bear", "human", 24, {}, {}), ("llama", "human", 28, {}, {}), ("wolf", "zombie", 17, {}, dict(variant="zombie_baby")), ("goat", "zombie", 20, {}, dict(variant="zombie_baby")),
    ("cow", "zombie", 24, {}, dict(variant="zombie_baby")), ("hoglin", "piglin", 30, {}, {}))


def main():
    w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (1280, 720)
    p = Project("Ride reel", w, h, 24, "balanced")
    p.block("grass_block", (-20, -10, -1), (140, 170, 1))
    cam, f, all_ = p.camera(), 0, []
    p.sky().key(0, bg_ground_show=False)
    for i, (mount, who, high, a, b) in enumerate(MOUNTS):
        y = i * 170
        m = p.char(mount, **a).at(0, y, 0, rot_z=90)
        Rider(p.char(who, f"{who} on the {mount}", **b), m)
        all_.append((m, y, high))
        for x, side, up in ((.1, 1, .05), (.75, .65, .2)):
            far = 130 if high > 30 else 85
            cam.look(f, (x * far, y + side * far, high + up * far), (0, y, high), "instant", cam_fov=34)
            f += 6
    horse = all_[0][0]
    end = f
    for to, gait, stop in ((60, "walk", False), (220, "trot", False), (640, "gallop", True)):
        end = ride(horse, end, (to, 0), gait, stop=stop)
    keys = horse.d["keyframes"]
    for t in [*range(f, end, 3), end]:
        cam.look(t, (keys[str(t)]["POS_X"] + 4, 95, 24), (keys[str(t)]["POS_X"] + 4, 0, 22), "linear" if t < end else "instant", cam_fov=34)
    f = end + 6
    for m, y, high in all_[1:]:
        if m.d["name"] == "zombie":
            continue
        gait = "walk" if m.d["name"] == "llama" else "gallop"
        v = 2.6 if m.d["name"] == "spider" else pace(m, gait)
        cycle(m, f, (v * 24, y), v) if m.d["name"] == "spider" else ride(m, f, (v * 24, y), gait, start=False, stop=False)
        far = 130 if high > 30 else 85
        for t in (f, f + 23):
            x = v * (t - f)
            cam.look(t, (x + .6 * far, y + .75 * far, high + 6), (x, y, high), "linear" if t == f else "instant", cam_fov=36)
        f += 24
    print(p.save(), f, "frames")


if __name__ == "__main__":
    main()
