"""Hair and clothes in one short film: four players in the wind, seen from both sides; a run; a fight. Look at it after every change in wear.py."""
from mineimator import Hands, PaintedFace, Project, Wear, act, place, run, walk

p = Project("Wear reel", 1280, 720, 24, "balanced")
p.sky().key(0, bg_sky_time=-40, bg_sky_rotation=-25)
cam = p.camera()


def player(name, *worn, wind=(0, 0), kind="wide", face="block", mood="neutral"):
    m = p.char("human", name, variant=name, type=kind)
    f = PaintedFace(m, face)
    f.pose(0, mood, over=0)
    Hands(m, style="block")
    for w in worn:
        Wear(m, *(w if isinstance(w, tuple) else (w,)), wind=wind)
    return m, f


# 0-120: a row in the wind; halfway they turn round one after the other
row = [player("alex", "long hair", ("coat", "#4F7A3A"), wind=(45, 10), kind="slim", mood="happy"), player("steve", "hair", "cape", wind=(45, 10), mood="proud"),
       player("ari", "ponytail", ("scarf", "#2F6FB0"), wind=(45, 10), mood="happy"), player("kai", "hair", "coat", wind=(45, 10))]
for i, (m, f) in enumerate(row):
    x = -39 + 26 * i
    m.at(x, 0, 0).key(54 + 5 * i, "easeinoutquad").key(66 + 5 * i, rot_z=180)
    f.blink(20 + 7 * i)
    place(m, 120, (30 * i, 3000), 90)
cam.look(0, (-52, 74, 30), (-30, 0, 19), "easeinoutsine", cam_fov=42).look(119, (44, 80, 30), (26, 0, 18), "instant", cam_fov=42)

# 120-200: a run past the camera, a stop, a look back
alex, face = player("alex", "long hair", ("cape", "#3B6E8F"), kind="slim", mood="proud")
place(alex, 0, (-170, 400), 90)
end = run(alex, 118, (20, 400))
alex["head"].key(end + 6).key(end + 14, rot_z=-55)
face.pose(end + 8, "surprised")
cam.look(120, (-120, 480, 26), (-120, 400, 18), "linear", cam_fov=42).look(end, (12, 476, 26), (14, 400, 18), "easeoutsine", cam_fov=42).look(end + 30, (22, 470, 28), (18, 400, 19), "instant", cam_fov=42)

# a fight: punch, hook, the other one goes down
t = end + 31
a, fa = player("makena", "ponytail", "scarf", kind="slim", mood="angry")
b, fb = player("steve", "hair", "coat", mood="angry")
place(a, 0, (-17, 800), 90, "guard")
place(b, 0, (17, 800), -90, "guard")
f = act(a, t + 14, "punch", at=b)
act(b, t + 14, "hit")
fb.pose(t + 14, "shocked", over=2)
act(a, t + 48, "uppercut", at=b)
act(b, t + 48, "fall")
fb.pose(t + 48, "dead", over=3)
place(alex, t, (200, 3000), 90)
fa.pose(t + 80, "happy")
cam.look(t, (-24, 876, 30), (0, 800, 19), "easeinoutsine", cam_fov=40).look(t + 46, (-14, 878, 28), (2, 800, 18), "easeinoutquad", cam_fov=40).look(t + 62, (24, 884, 28), (24, 800, 14), "instant", cam_fov=42).look(t + 100, (24, 884, 28), (24, 800, 14), "instant", cam_fov=42)
print("last frame", t + 100)
p.save()
