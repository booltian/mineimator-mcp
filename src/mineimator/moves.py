"""Walking, running and fighting for every body with arms, knees and elbows: people, zombies, skeletons, piglins.

    end = walk(steve, 24, (0, 160))                       # from where it stands to there, turning first; run() the same
    act(steve, 90, "punch", at=zombie), act(zombie, 90, "hit")   # the frame is the moment of the blow: the wind-up comes before it
    act(steve, 99, "hook", "left", at=zombie)             # breaks off the way back from the punch

The feet are placed and the knees follow, so a foot on the ground stays there. Angles: arms and legs - forwards, body and head + forwards; z + turns to its own left; y + tips body and head to its own right, and takes a hanging arm or leg to its own left.
"""
import math
from itertools import zip_longest

# one leg over a whole cycle of two steps, from the moment its foot lands in front: (part of the cycle, swing, knee)
_LEG = ((0, -28, 5), (.125, -19, 17), (.25, 1, 5), (.5, 26, 12), (.625, 15, 50), (.75, -13, 58), (.875, -33, 26))
GAITS = {  # frames and units of a cycle; arm: back, in front; nod: head when low, high
    "walk": dict(frames=24, stride=23, legs=(_LEG, _LEG), arm=(25, -27), elbow=(13, 27), out=5, lean=2, twist=5, nod=(-1, 2), bob=(-1, 0), roll=2),
    "run": dict(frames=14, stride=45, legs=(((0, -46, 22), (.125, -20, 30), (.25, 14, 12), (.4, 42, 22), (.55, 32, 88), (.7, -14, 112), (.85, -62, 88)),) * 2,
                arm=(58, -52), elbow=(62, 92), out=10, lean=20, twist=9, nod=(-22, -15), bob=(-1.2, 1.8), roll=3),
    "limp": dict(frames=30, stride=14, legs=(((0, -24, 8), (.2, -10, 18), (.5, 14, 6), (.65, 4, 40), (.85, -26, 22)), ((0, -9, 2), (.25, 0, 3), (.55, 20, 4), (.8, 5, 12))),  # the left leg is dragged
                 arm=(-76, -90), elbow=(12, 22), out=0, lean=9, twist=8, nod=(4, -4), bob=(-1.3, 0), roll=7),
}

# A pose: root (forwards, sink, up in the air, tipped over), feet (forwards, up, and out to the side if wanted), body and head (x, z, y), arms (x, z, bend, y)
POSES = {
    "stand": dict(root=(0, 0, 0, 0), right_foot=(0, 0), left_foot=(0, 0), body=(0, 0, 0), head=(0, 0, 0), right_arm=(0, 0, 8, -3), left_arm=(0, 0, 8, 3)),
    "guard": dict(root=(0, 1.5, 0, 0), right_foot=(-4.5, 0), left_foot=(4.5, 0), body=(8, -22, 0), head=(-5, 20, 0), right_arm=(-42, 10, 104, 8), left_arm=(-62, -4, 84, -6)),
    # calm ones. The right arm acts; nothing hangs quite straight, and the head tips to one side
    "wave": dict(root=(0, .3, 0, 0), right_foot=(-1, 0, .8), left_foot=(1, 0, 1), body=(-2, 6, -4), head=(-2, -4, -8), right_arm=(-142, -90, 42, 0), left_arm=(3, 0, 16, 9)),
    "point": dict(root=(1.5, .7, 0, 0), right_foot=(-2, 0, .8), left_foot=(4, 0, .8), body=(5, 16, 0), head=(-3, -14, 4), right_arm=(-94, -14, 3, 0), left_arm=(10, 0, 22, 8)),
    "think": dict(root=(0, .3, 0, 0), right_foot=(1.5, 0, 1), left_foot=(-1, 0, .6), body=(3, 4, 2), head=(7, -10, 7), right_arm=(-42, 38, 92, -15), left_arm=(-24, -46, 80, 0)),
    "scratch": dict(root=(0, .3, 0, 0), right_foot=(0, 0, .8), left_foot=(1, 0, .8), body=(2, 0, -4), head=(9, -10, -9), right_arm=(-155, -65, 66, -25), left_arm=(2, 0, 14, 8)),
    "look_up": dict(root=(0, .3, 0, 0), right_foot=(1, 0, .6), left_foot=(-1.5, 0, 1), body=(-7, 6, 0), head=(-24, 10, 0), right_arm=(-141, -82, 60, 20), left_arm=(6, 0, 12, 10)),
    "shrug": dict(root=(0, .2, 0, 0), right_foot=(0, 0, .8), left_foot=(0, 0, .8), body=(-3, 0, 0), head=(4, 0, 12), right_arm=(-16, -52, 100, -10), left_arm=(-16, 52, 100, 10)),
    "hips": dict(root=(0, .3, 0, 0), right_foot=(0, 0, 1.6), left_foot=(.5, 0, 1.6), body=(-4, 0, 0), head=(0, 6, 4), right_arm=(46, 53, 94, -18), left_arm=(46, -53, 94, 18)),
    "behind_head": dict(root=(0, .3, 0, 0), right_foot=(1.5, 0, .8), left_foot=(-1, 0, 1), body=(-6, 0, 2), head=(-3, 0, 3), right_arm=(-164, -59, 83, -69), left_arm=(-164, 59, 83, 69)),
    "cheer": dict(root=(0, .2, 0, 0), right_foot=(0, 0, 1.5), left_foot=(0, 0, 1.5), body=(-9, 0, 3), head=(-14, 0, 4), right_arm=(-158, -90, 14, 0), left_arm=(-148, 90, 18, 0)),
    "dance": dict(root=(0, 2.2, 0, 0), right_foot=(1, 0, 4.5), left_foot=(0, 0, 3), body=(3, 8, 10), head=(2, -8, -14), right_arm=(-84, -80, 84, 0), left_arm=(-42, 80, 14, 0)),
    "push": dict(root=(3, 3.6, 0, 0), right_foot=(-5.2, 0, .6), left_foot=(7, 0, .6), body=(28, 0, 0), head=(-14, 0, 5), right_arm=(-124, 5, 10, 0), left_arm=(-120, -5, 14, 0)),
    "carry": dict(root=(0, .5, 0, 0), right_foot=(-1.5, 0, .6), left_foot=(1.5, 0, .6), body=(-8, 0, 0), head=(4, 0, 3), right_arm=(-40, 3, 26, 0), left_arm=(-40, -3, 26, 0)),
    # on the slab or stair behind him, 8 high, its front edge 2 behind his middle; his feet hang
    "sit": dict(root=(-5, 2, 0, 0), right_foot=(1, 4, .6), left_foot=(.2, 4, .6), body=(7, 0, 0), head=(-4, 6, 3), right_arm=(-18, 8, 35, 0), left_arm=(-18, -8, 35, 0)),
    "sit_floor": dict(root=(0, 10, 0, 0), right_foot=(8.4, 2, 1), left_foot=(11, 2, 1.4), body=(-16, 0, 0), head=(6, 8, 4), right_arm=(45, 4, 2, -8), left_arm=(45, -4, 2, 8)),
    # both hands on the lid of a chest whose middle is 17 before him
    "open": dict(root=(-2, 3, 0, 0), right_foot=(-5.5, 0, .8), left_foot=(3, 0, .8), body=(38, 0, 0), head=(-4, 0, 4), right_arm=(2, 21, 106, -5), left_arm=(2, -21, 106, 5)),
    "torch": dict(root=(0, .3, 0, 0), right_foot=(-1, 0, .6), left_foot=(1.5, 0, 1), body=(-2, 8, 0), head=(-2, 14, -4), right_arm=(-48, -27, 55, -6), left_arm=(5, 0, 18, 9)),
    # on his back on a bed 9 high, his feet where he stands, his head behind him
    "sleep": dict(root=(0, 0, 11, -90), right_foot=(0, 2.4, .8), left_foot=(0, 0, 1), body=(0, 0, 0), head=(4, 22, 5), right_arm=(-4, 67, 51, -22), left_arm=(-2, 0, 10, 12)),
    "climb": dict(root=(0, 1, 0, 0), right_foot=(4.4, 0, .4), left_foot=(4.4, 8, .4), body=(6, 0, 0), head=(-20, 0, 0), right_arm=(-122, 7, 34, 2), left_arm=(-27, -13, 93, -2)),
}
# Moves: (frames before or after the blow, how it goes there, what changes). What strikes is the right arm or leg; "left" mirrors it. The last step is the way home, "root" its distance from where it began
_out, _in, _back, _soft = "easeoutcubic", "easeincubic", "easeoutback", "easeinoutsine"
MOVES = {
    "punch": ((-12, _soft, {}), (-4, _soft, dict(root=(-1.5, 2.4, 0, 0), body=(3, -44, 0), head=(-2, 40, 0), right_arm=(32, 0, 118, 14), left_arm=(-80, 6, 48, -4))), (-2, "linear", {}),
              (0, _in, dict(root=(5, 3, 0, 0), left_foot=(9.5, 0), right_foot=(-2, .5), body=(16, 34, 0), head=(-14, -28, 0), right_arm=(-104, -32, 2, 0), left_arm=(-24, 4, 122, -8))),
              (4, _back, dict(root=(6, 3.4, 0, 0), body=(19, 42, 0), head=(-16, -36, 0), right_arm=(-107, -40, 0, 0))), (10, "linear", {}), (19, _soft, 3)),
    "hook": ((-10, _soft, {}), (-3, _soft, dict(root=(0, 2.8, 0, 0), body=(8, -52, 0), head=(-4, 46, 0), right_arm=(-62, -56, 78, 0))), (-1, "linear", {}),
             (1, _in, dict(root=(4, 2.6, 0, 0), left_foot=(8, 0), right_foot=(-2, .5), body=(10, 46, 0), head=(-8, -34, 0), right_arm=(-92, 4, 62, 0), left_arm=(-40, 0, 116, -8))),
             (4, _back, dict(root=(4.5, 3, 0, 0), body=(12, 62, 0), head=(-10, -44, 0), right_arm=(-74, 10, 52, 0))), (9, "linear", {}), (18, _soft, 2)),
    "uppercut": ((-12, _soft, {}), (-4, _soft, dict(root=(1, 5, 0, 0), body=(24, -34, 0), head=(-18, 30, 0), right_arm=(24, 0, 92, 6))), (-2, "linear", {}),
                 (0, _in, dict(root=(5, .6, 0, 0), left_foot=(8, 0), right_foot=(-1, .8), body=(-4, 26, 0), head=(-6, -18, 0), right_arm=(-122, -26, 58, 0), left_arm=(-20, 0, 110, -10))),
                 (4, _back, dict(root=(5.5, 0, .8, 0), body=(-12, 34, 0), head=(-10, -10, 0), right_arm=(-152, -18, 25, 0))), (11, "linear", {}), (21, _soft, 3)),
    "kick": ((-12, _soft, {}), (-3, _soft, dict(root=(1.5, .8, 0, 0), right_foot=(4, 7), body=(2, -14, 0), head=(-4, 12, 0), right_arm=(-20, -14, 70, 14), left_arm=(-70, 0, 60, -10))), (-2, "linear", {}),
             (0, _in, dict(root=(3, .4, 0, 0), right_foot=(14.3, 10.5), body=(-20, 16, 0), head=(14, -12, 0), right_arm=(30, -10, 30, 16), left_arm=(-60, 10, 70, -18))),
             (3, _back, dict(root=(3.5, .4, 0, 0), right_foot=(15, 11), body=(-25, 20, 0))), (8, "linear", {}), (12, _soft, dict(root=(3, 1, 0, 0), right_foot=(6, 6), body=(0, -6, 0), head=(0, 4, 0))), (20, _soft, 3)),
    "swing": ((-13, _soft, {}), (-4, _soft, dict(root=(-1.5, 1, 0, 0), body=(-7, -40, 0), head=(4, 34, 0), right_arm=(-152, -30, 28, 0), left_arm=(-74, 8, 40, -6))), (-2, "linear", {}),
              (0, _in, dict(root=(4, 2.6, 0, 0), left_foot=(8.5, 0), right_foot=(-2.5, .4), body=(14, 18, 0), head=(-10, -14, 0), right_arm=(-88, 0, 8, 0), left_arm=(10, -10, 50, -14))),
              (2, "linear", dict(root=(5, 3.4, 0, 0), body=(22, 46, 0), head=(-14, -34, 0), right_arm=(-36, 26, 6, 0), left_arm=(34, -12, 40, -18))),
              (6, _out, dict(root=(5.4, 3.7, 0, 0), body=(25, 54, 0), head=(-16, -40, 0), right_arm=(-24, 34, 8, 0))), (12, "linear", {}), (22, _soft, 2)),
    "slam": ((-20, _soft, {}), (-9, _soft, dict(root=(-2, .4, 0, 0), body=(-20, 0, 0), head=(10, 0, 0), right_arm=(-158, -6, 22, 0), left_arm=(-158, 6, 22, 0))), (-3, "linear", dict(body=(-24, 0, 0))),
             (0, _in, dict(root=(5, 5, 0, 0), left_foot=(10, 0), right_foot=(-1.5, .4), body=(44, 0, 0), head=(-26, 0, 0), right_arm=(-62, 16, 4, 0), left_arm=(-62, -16, 4, 0))),
             (4, _back, dict(root=(5, 5.6, 0, 0), body=(50, 0, 0))), (16, "linear", {}), (30, _soft, 3)),
    "block": ((-7, _soft, {}), (-1, _out, dict(root=(0, 2, 0, 0), body=(10, -6, 0), head=(8, 6, 0), right_arm=(-84, 6, 78, 0), left_arm=(-58, -20, 74, 0))),
              (1, "linear", dict(root=(-2.5, 3, 0, 0), right_foot=(-6, 0), body=(-4, -10, 0), head=(12, 10, 0), right_arm=(-76, 4, 92, 0), left_arm=(-50, -18, 86, 0))), (8, _out, dict(root=(-3.5, 2.6, 0, 0))), (17, _soft, -3)),
    "dodge": ((-7, _soft, {}), (0, _out, dict(root=(-4.5, 3, 0, 0), right_foot=(-9, 0), body=(-30, -14, -10), head=(16, 14, 0), right_arm=(-30, -10, 90, 16), left_arm=(-50, 10, 90, -18))), (5, _out, dict(body=(-34, -14, -12))), (15, _soft, -4)),
    "duck": ((-7, _soft, {}), (0, _out, dict(root=(1, 6, 0, 0), right_foot=(-5.5, 0), left_foot=(5.5, 0), body=(34, -10, 0), head=(-26, 10, 0), right_arm=(-60, 6, 110, 0), left_arm=(-66, -6, 98, 0))), (4, _out, dict(root=(1.5, 6.4, 0, 0))), (13, _soft, 0)),
    "hit": ((-1, "linear", {}), (1, "linear", dict(root=(-1, 1.2, 0, 0), body=(-10, 16, 0), head=(-34, 34, 10), right_arm=(-30, -10, 70, 10), left_arm=(-46, 8, 64, -10))),
            (5, _out, dict(root=(-5.5, 1.4, 0, 0), right_foot=(-11, 0), left_foot=(1, 0), body=(-20, 26, 4), head=(-26, 38, 14), right_arm=(-14, -34, 40, 24), left_arm=(-38, 34, 34, -26))), (10, _out, dict(root=(-6.5, 2, 0, 0))), (21, _soft, -6)),
    "gut": ((-1, "linear", {}), (1, "linear", dict(root=(-2, 2, 0, 0), body=(34, 0, 0), head=(20, 0, 0), right_arm=(-62, 0, 20, 0), left_arm=(-62, 0, 20, 0))),
            (6, _out, dict(root=(-6, 3.6, 0, 0), right_foot=(-9.5, 0), left_foot=(-1, 0), body=(46, 6, 0), head=(14, 0, 6), right_arm=(-22, 34, 88, 0), left_arm=(-26, -34, 92, 0))), (17, "linear", dict(root=(-6, 4, 0, 0), body=(50, 4, 0))), (30, _soft, -6)),
    "fall": ((-1, "linear", {}), (1, "linear", dict(root=(-1, 0, .6, -8), body=(-14, 12, 0), head=(-34, 20, 0), right_arm=(-70, -20, 30, 0), left_arm=(-70, 20, 30, 0))),
             (7, "linear", dict(root=(-13, 0, 7.5, -50), right_foot=(5, 2), left_foot=(2, .5), body=(10, 0, 0), head=(8, 0, 0), right_arm=(-118, -24, 14, 0), left_arm=(-126, 22, 10, 0))),
             (13, "linear", dict(root=(-23, 0, 2, -92), right_foot=(1, 0), left_foot=(0, 0), body=(0, 0, 0), head=(-4, 0, 0), right_arm=(-150, -30, 8, 0), left_arm=(-156, 26, 8, 0))),
             (16, _out, dict(root=(-25, 0, 3.4, -86), right_foot=(4, 1.5), body=(4, 0, 0), head=(14, 0, 0))), (20, _in, dict(root=(-26, 0, 2, -90), right_foot=(1, 0), body=(0, 0, 0), head=(-2, 12, 0), right_arm=(-140, -34, 10, 0), left_arm=(-150, 30, 8, 0)))),
    "rise": ((0, _soft, {}), (9, _soft, dict(root=(0, 0, 2, -90), right_foot=(6, 3), body=(74, 0, 0), head=(-6, 0, 0), right_arm=(18, -8, 14, 12), left_arm=(-30, 0, 40, -6))),
             (17, _soft, dict(root=(0, 6.8, 0, -8), right_foot=(-3, .6), left_foot=(4, 0), body=(46, 0, 0), head=(-26, 0, 0), right_arm=(-14, 0, 40, 6), left_arm=(-46, -10, 40, 0))), (30, _soft, 0)),
}
REACH = {"punch": 28, "hook": 17, "uppercut": 19, "kick": 20, "swing": 32, "slam": 27}  # from the middle of one to the middle of the other when it just lands
_TURNS = {**dict.fromkeys(("body", "head"), ("rot_x", "rot_z", "rot_y")), **dict.fromkeys(("right_arm", "left_arm"), ("rot_x", "rot_z", "bend_angle_x", "rot_y"))}
_LATE = {"head": 1, "right_arm": 1, "left_arm": 2}  # not everything starts at once; but a blow lands at once


def _ease(name, t):
    c = 1.70158
    return {"linear": t, "easeinoutsine": (1 - math.cos(math.pi * t)) / 2, "easeincubic": t ** 3, "easeoutcubic": 1 - (1 - t) ** 3, "easeoutback": 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2}[name]


def _at(track, frame):
    """The value of a track [(frame, ease on the way there, values)] at a frame."""
    before = track[0]
    for step in track:
        if step[0] >= frame:
            t = _ease(step[1], (frame - before[0]) / (step[0] - before[0])) if step[0] > before[0] else 1
            return tuple(a + (b - a) * t for a, b in zip_longest(before[2], step[2], fillvalue=0))
        before = step
    return before[2]


class _Body:
    """What a mob does: where it stands, and a track for every part of it."""

    def __init__(self, mob):
        missing = {"body", "head", "right_arm", "left_arm", "right_leg", "left_leg"} - mob.parts.keys()
        if missing:
            raise ValueError(f"{mob.d['name'] or 'this mob'} can't do this: it has no {', '.join(sorted(missing))}")
        self.mob, self.keyed, self.blow = mob, {}, -1
        self.here(POSES["stand"], 0)

    def here(self, pose, frame):
        last = self.mob.last
        self.x, self.y, self.z, self.turn, self.big = last.get("POS_X", 0), last.get("POS_Y", 0), last.get("POS_Z", 0), last.get("ROT_Z", 0), last.get("SCA_Z", 1)
        self.track, self.placed = {k: [(frame, "linear", v)] for k, v in pose.items()}, None

    def where(self, frame):
        """The place it stands at, without a lunge or a lean."""
        go, turn = _at(self.track["root"], frame)[0] * self.big, math.radians(self.turn)
        return self.x + go * math.sin(turn), self.y + go * math.cos(turn)

    def objects(self):
        return {"": self.mob, **{k: self.mob[k] for k in ("right_leg", "left_leg", "body", "head", "right_arm", "left_arm")}}

    def start(self, frame):
        """Break off what goes on at `frame` and stay in the pose it has then."""
        self.mob.p.undo()
        if self.placed and any(abs(self.mob.last.get(k, 0) - v) > .01 for k, v in self.placed.items()):
            self.here(POSES["stand"], frame)  # moved by hand in between
        for name, o in self.objects().items():  # only keys made here are taken back
            for f in [f for f in self.keyed.get(name, ()) if f >= frame]:
                o.d["keyframes"].pop(str(f), None)
                self.keyed[name].discard(f)
            if o.d["keyframes"]:
                o.last = {k: v for k, v in o.d["keyframes"][max(o.d["keyframes"], key=int)].items() if k != "TRANSITION"}
        self.track = {k: [(frame, "linear", _at(v, frame))] for k, v in self.track.items()}
        for part, names in _TURNS.items():  # or in the pose it was given by hand
            o = self.mob[part]
            if o.d["keyframes"] and max(map(int, o.d["keyframes"])) not in self.keyed.get(part, ()):
                self.track[part] = [(frame, "linear", tuple(o.last.get(n.upper(), 0) for n in names))]

    def key(self, part, frame, ease, **values):
        self.objects()[part].key(frame, ease, **values)
        self.keyed.setdefault(part, set()).add(frame)

    def write(self, free=()):
        """The tracks as keys: head, body and arms with Mine-imator's own eases, the way of the root and the legs in small steps."""
        for part, names in _TURNS.items():
            steps = self.track[part] if part not in free else ()
            for (f, _, v), after in zip(steps, [*steps[1:], None]):
                self.key(part, f, after[1] if after else "instant", **dict(zip(names, map(float, v))))
        ends = sorted({s[0] for k in ("root", "right_foot", "left_foot") for s in self.track[k]})
        frames = sorted({*ends, *(f for a, b in zip(ends, ends[1:]) for f in range(a, b, 2 if b - a > 7 else 1))})  # in a fast blow every frame, or a foot dips into the ground
        for f in frames:
            go, sink, up, tip = _at(self.track["root"], f)
            ease, turn = "linear" if f < frames[-1] else "instant", math.radians(self.turn)
            for side in ("right", "left"):
                on, high, wide = (*_at(self.track[f"{side}_foot"], f), 0)[:3]
                step = next(((a, b) for a, b in zip(self.track[f"{side}_foot"], self.track[f"{side}_foot"][1:]) if a[0] < f < b[0] and a[2][1] == b[2][1] == 0), None)
                if step:  # a foot that goes somewhere is lifted
                    a, b = step
                    high += min(1.6, abs(b[2][0] - a[2][0]) * .3) * math.sin(math.pi * (f - a[0]) / (b[0] - a[0]))
                far, down = on - go, 12 - sink - high
                knee = math.acos(min(11.99, math.hypot(far, down, wide)) / 12)  # thigh and shin are both 6 long
                aside = math.asin(min(1, wide / 12 / math.cos(knee) ** 2))
                self.key(f"{side}_leg", f, ease, rot_x=-math.degrees(math.atan2(far, down) + math.atan2(math.tan(knee), math.cos(aside))), bend_angle_x=2 * math.degrees(knee),
                         **{"rot_y": math.degrees(aside) * (1 if side == "left" else -1)} if any(len(s[2]) > 2 for s in self.track[f"{side}_foot"]) or self.mob[f"{side}_leg"].last.get("ROT_Y") else {})
            go, sink, up = (v * self.big for v in (go, sink, up))
            self.placed = dict(POS_X=self.x + go * math.sin(turn), POS_Y=self.y + go * math.cos(turn), POS_Z=self.z + up - sink)
            self.key("", f, ease, pos_x=self.placed["POS_X"], pos_y=self.placed["POS_Y"], pos_z=self.placed["POS_Z"], rot_x=tip)


def _body(mob):
    if not hasattr(mob, "moves"):
        mob.moves = _Body(mob)
    return mob.moves


def _mirror(pose, feet):
    out, other = {}, {"right": "left", "left": "right"}
    for k, v in pose.items():
        side, _, what = k.partition("_")
        if what == "arm":
            out[f"{other[side]}_arm"] = v[0], -v[1], v[2], -v[3]
        elif what == "foot":
            out[f"{other[side]}_foot" if feet else k] = v
        else:
            out[k] = (v[0], -v[1], -v[2]) if k != "root" else v
    return out


def act(mob, frame, move, side="right", home="guard", at=None):
    """A move from MOVES, or a pose from POSES. `frame` is the moment of the blow, struck or taken; a pose is reached there, 8 frames after it began, and held. Returns the frame when it is over; the next move may start earlier.

    at: the mob it is meant for. The lunge is made as long as it has to be, so that the blow just lands. Give the one who is hit its moves up to there first.
    """
    if move not in MOVES and move not in POSES or home not in POSES:
        raise ValueError(f"no move {move if move not in POSES else home!r}; there are {', '.join((*MOVES, *POSES))}")
    b, steps = _body(mob), MOVES.get(move) or ((-8, _soft, {}), (0, _soft, 0))
    home = home if move in MOVES else move
    first = max((f for f in map(int, mob.d["keyframes"]) if f not in b.keyed.get("", ())), default=0)  # keys set by hand stay
    begin = max(frame + steps[0][0], first, b.track["root"][0][0], b.blow + 1)  # a blow lands before the next one begins
    if begin > frame + min(0, steps[1][0]):
        raise ValueError(f"no time for a {move} at {frame}: {mob.d['name']} is busy until {begin}, and it needs {-steps[0][0]} frames before it, at least {-steps[1][0]}")
    b.start(begin)
    extra = 0
    if at:
        if move not in REACH:
            raise ValueError(f"a {move} is not meant for anybody; {', '.join(REACH)} are")
        extra = math.dist(b.where(frame), _body(at).where(frame - 1)) - REACH[move] * b.big
        if not -9 < extra < 16:
            raise ValueError(f"{mob.d['name']} stands {extra + REACH[move]:.0f} units from {at.d['name'] or 'the other'} at {frame}; a {move} lands from {REACH[move] - 9} to {REACH[move] + 16}")
    pose, place = {k: v[0][2] for k, v in b.track.items()}, b.track["root"][0][2][0]
    for i, (after, ease, change) in enumerate(steps[1:], 1):
        last = isinstance(change, int)
        ways = place + (steps[-1][2] if last else 0) + extra * (.35 if i == 1 else 1)
        change = (_mirror(POSES[home], True) if side == "left" and move in POSES else POSES[home]) if last else _mirror(change, move == "kick") if side == "left" else change
        if "root" in change and abs(change["root"][3]) > 1:  # off its feet: they are counted from the hips
            change = {k: (v[0] + change["root"][0], *v[1:]) if k.endswith("foot") else v for k, v in change.items()}
        if extra and i > 1 and not change:
            change = {k: (v[0] - ways, *v[1:]) for k, v in pose.items() if k == "root"}
        pose = {**pose, **{k: (v[0] + ways, *v[1:]) if k == "root" or k.endswith("foot") else v for k, v in change.items()}}
        for k, track in b.track.items():
            late = _LATE.get(k, 0) * (steps[0][0] < after < -4 or after > 8) if not last or len(steps) > 2 else 0
            if k in change or not change or last:
                f = frame + after + late
                if f > track[-1][0]:
                    track.append((f, ease, pose[k]))
    b.write()
    b.blow = frame
    return frame + steps[-1][0]


def place(mob, frame, at, turn=None, pose="stand"):
    """At a cut: everything it does is broken off, and from `frame` on it stands at the point `at` in another pose. turn: rot_z, 0 looks to +Y, 90 to +X."""
    b = _body(mob)
    if frame > 0:
        b.start(frame - 1)
        b.write()
    b.x, b.y = at
    b.turn = b.turn if turn is None else turn
    b.track = {k: [(frame, "linear", v)] for k, v in POSES[pose].items()}
    mob.last["ROT_Z"] = b.turn
    b.write()
    return mob


def go(mob, frame, to, gait="walk", home="stand", free=(), on=None, volume=.35):
    """From where the mob stands to the point `to`, as many steps as it takes. Returns the frame when it stands there in the pose `home`. free=("right_arm",): parts left alone, for things to do on the way.

    on="grass": the sound of its steps, Minecraft's own ("stone", "wood", "gravel", "sand", "snow").
    """
    if gait not in GAITS or home not in POSES:
        raise ValueError(f"no gait {gait!r} or pose {home!r}; there are {', '.join(GAITS)} and {', '.join(POSES)}")
    b, c = _body(mob), GAITS[gait]
    b.start(frame)
    b.write(free)
    x, y, big = mob.last.get("POS_X", 0), mob.last.get("POS_Y", 0), b.big
    far = math.hypot(to[0] - x, to[1] - y)
    half = max(1, round(2 * far / c["stride"] / big))  # steps
    turn = math.degrees(math.atan2(to[0] - x, to[1] - y)) if far > .1 else b.turn
    turn = b.turn + (turn - b.turn + 180) % 360 - 180
    end = frame + round(half * c["frames"] / 2 * min(1.25, max(.8, 2 * far / c["stride"] / big / half)))
    when = lambda t: round(frame + t * 2 / half * (end - frame))
    keys = {k: [] for k in ("right_leg", "left_leg", "right_arm", "left_arm", "body", "head")}
    for n in range(-1, half // 2 + 2):
        for i, (side, later, m) in enumerate((("right", 0, 1), ("left", .5, -1))):
            for t, swing, knee in c["legs"][i]:
                keys[f"{side}_leg"].append((n + t + later, dict(rot_x=swing, bend_angle_x=knee, rot_y=0), "easeinoutsine" if t in (0, .5) else "linear"))
            for t, j in ((0, 0), (.5, 1)):  # the arm is back when its leg is in front, a little late
                keys[f"{side}_arm"].append((n + t + later + .04, dict(rot_x=c["arm"][j], bend_angle_x=c["elbow"][j], rot_y=-m * c["out"], rot_z=m * (-3 if j == 0 else 8)), "easeinoutsine"))
        for t, s in ((0, 1), (.5, -1)):
            keys["body"].append((n + t, dict(rot_x=c["lean"], rot_z=s * c["twist"], rot_y=s * c["roll"]), "easeinoutsine"))
        for i in range(4):
            keys["head"].append((n + i / 4 + .05, dict(rot_x=c["nod"][i % 2], rot_z=-c["twist"] * (1, 0, -1, 0)[i], rot_y=-c["roll"] * .6 * (1, 0, -1, 0)[i]), "easeinoutsine"))
    high = mob.last.get("POS_Z", b.z)
    for part, moves in keys.items():
        if part in free:
            continue
        b.key(part, frame, "easeinoutsine")
        for t, v, ease in sorted(moves, key=lambda k: k[0]):
            if when(.2) <= when(t) <= when(half / 2 - .1):  # it sets off from the pose it has, and stops in the next one
                b.key(part, when(t), ease, **{k: float(q) for k, q in v.items()})
    way = end - frame
    marks = sorted({frame, *(q for i in range(2 * half) if frame < (q := when(i / 4 + .06)) < end)})
    for i, f in enumerate(marks):  # lowest just after a foot lands, highest when the legs pass
        t = (f - frame) / way
        b.key("", f, "linear", pos_x=x + (to[0] - x) * t, pos_y=y + (to[1] - y) * t, pos_z=b.z + c["bob"][round(2 * half * t) % 2] * big if i else high, rot_x=0.0,
              rot_z=b.turn + (turn - b.turn) * min(1, (f - frame) / min(8, way)))
    b.key("", end, "easeinoutsine", pos_x=to[0], pos_y=to[1], pos_z=b.z, rot_z=turn)
    if on:
        for i in range(half):
            mob.p.sound(f"minecraft:step/{on}{i % 6 + 1}", when(i / 2 + .02), volume)
    b.x, b.y, b.turn = to[0], to[1], turn
    b.track = {k: [(end + 5, "linear", v)] for k, v in POSES[home].items()}
    b.write(free)
    return end + 5


def climb(mob, frame, high, home="climb"):
    """Up a ladder or a vine right in front of him, `high` units from where he is, 8 at a time with hand and foot in turn; down if below 0. Returns the frame when he is there, in the pose `home`."""
    b = _body(mob)
    b.start(frame)
    n = max(1, round(abs(high) / 8 / b.big))
    for i in range(n + 1):
        pose = POSES["climb"] if i % 2 == 0 else _mirror(POSES["climb"], True)
        for k, v in pose.items():
            b.track[k].append((frame + 8 + 8 * i, "easeinoutsine", (*v[:2], high / b.big * i / n, 0) if k == "root" else v))
    end = frame + 8 + 8 * n
    b.write()
    b.z += high
    b.track = {k: [(end, "linear", (*v[-1][2][:2], 0, 0) if k == "root" else v[-1][2])] for k, v in b.track.items()}
    b.write()
    return end if home == "climb" else act(mob, end + 8, home)


def walk(mob, frame, to, **more):
    return go(mob, frame, to, "walk", **more)


def run(mob, frame, to, **more):
    return go(mob, frame, to, "run", **more)


walk.__doc__ = run.__doc__ = go.__doc__
