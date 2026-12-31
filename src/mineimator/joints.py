"""Legs with one more joint, for horse, camel, llama, cow and wolf: elbow - knee - fetlock in front, stifle - hock - fetlock behind.

Nothing to do: ride(), and Rider() for getting on and off, put them on by themselves, and p.save() moves them, in a jump too. The body, the speed and where every hoof stands stay what ride() made of them; new is how a leg gets from one to the next. A camel also lies down on them, with a cap on each folded knee. The mob's own legs keep their keys but are hidden; they are shown again wherever they go without knees (stiff=True, stiff="rock") or are posed by hand. p.char(..., joints=2) keeps them all through the film.
Young ones keep their own legs, and so does a mob whose legs carry something, wear a picture of their own or follow a Stiff().

A leg is a chain of two bending pieces, cut in the middle of the middle segment, so each joint gets Mine-imator's own sharp bend. Angles as in ride.py: 0 is straight down, + the lower end towards the head.
"""
import math

import numpy as np

from .check import _turn, keys
from .limbs import Stiff, _angles, body_of, build, colour
from .ride import GAITS, LIE, _gait, _place, _soft, _way, takes
from .wear import places, track

# How long the three segments are, from the hip down. The box of a leg begins at the belly, where a real elbow and stifle are
LONG = {
    "horse": {"front": (5, 3.5, 2.5), "back": (4.5, 4, 2.5)}, "camel": {"front": (10, 7, 4), "back": (9, 8, 4)}, "llama": {"front": (5.5, 4, 2.5), "back": (5, 4.5, 2.5)},
    "cow": {"front": (6, 3.5, 2.5), "back": (5.5, 4, 2.5)}, "wolf": {"front": (4.5, 2, 1.5), "back": (3.5, 3, 1.5)},
}
# For hind and front legs. land, off: how the lowest segment stands when the hoof comes down, on its heel, and when it leaves, on its toe; flat: by which part of the stand it is down flat; roll: from which part of the stand on the heel comes up; hang: how far it hangs back from the shin in the air, and top: when the most, as a part of the time in the air
HOOF = {
    "walk": dict(land=(14, 12), flat=(.25, .25), off=(-38, -38), roll=(.6, .62), hang=(26, 34), top=(.35, .42)),
    "trot": dict(land=(18, 14), flat=(.4, .7), off=(-45, -45), roll=(.5, .55), hang=(32, 40), top=(.35, .42)),
    "gallop": dict(land=(20, 14), flat=(.6, .6), off=(-48, -45), roll=(.4, .45), hang=(34, 40), top=(.35, .4)),
}
LETGO = .2, .6  # in this part of its time in the air a leg lets go of the swing in ride.SWING and heads for its landing
CARRY = 45  # how far a knee gives at most when it takes off or lands with a jump
LEAPS = .5, .9  # the same over a fence: its legs stay folded until they are past it
CALM = {"walk": 10, "trot": 1.5, "gallop": 1.5}  # how much an even turn counts beside that swing
BEYOND = 12  # so many degrees further than in that swing a segment may go for an even turn
TRIES, EVEN = 80, 15  # so many rounds of solving a swing; in the first ones it also learns where to spread its change of turn
HARD = 1000, 10  # how hard the ground pushes a hoof up that would go into it, and the other bounds a leg that goes past them
MOST = -100  # further back a hoof never points: beyond, the short last box looks like a curled up paw
BEND = 90  # nor does a knee or a hock bend further: forearm and shin stay two pieces with air between them, and the bend stays a corner
ABOVE = {"front": 1, "back": 2}  # so far a leg whose hip is right at the belly goes on up in the body, so that no gap opens where it swings far; a front one less, or it comes out of the chest
RISE = {"llama": (15, 2.5), "cow": (15, 2.5)}  # a front leg in the first part of its swing in the gallop: so many degrees further forwards the forearm comes, and so far up the elbow goes into the body. Without it these two hardly lift their hooves
HEEL = 48  # so far a hoof tips up at most to reach where it stands; then the hip comes down out of the body
THIN = .02  # the upper piece is so much thinner on every side: folded flat it disappears in the lower one, and two faces in the same place would flicker
FOOT = (1, 90), (4, 84), (8, 66), (12, 42), (16, 15), (19, 0)  # a camel that lies down: how its hind hoof tips up on its heel when the hip is so high
SHIN = (1, 90), (5, 86), (9, 74), (13, 56), (17, 36), (21, 0)  # and the shin above it
LEAN = 12  # degrees that its forearm leans forwards when it kneels
POSE = "ROT_X", "ROT_Y", "ROT_Z", "POS_X", "POS_Y", "POS_Z"


def _in(x, a, b):
    """0 before a, 1 after b, soft in between."""
    return _soft(np.clip((x - a) / np.maximum(b - a, 1e-9), 0, 1))


def _least(x, a):
    """x, but it comes to rest at a instead of going below it."""
    return np.where(x > a + 20, x, a + 20 * np.exp(np.minimum(0, x - a - 20) / 20))


def _dir(a):
    """Where a segment with this angle goes: forwards, up."""
    return np.array((np.sin(np.radians(a)), -np.cos(np.radians(a))))


def _two(x, y, upper, lower, side):
    """The angles of two segments that reach so far forwards and up from the hip, the joint out to its side: 1 forwards (a knee), -1 back (a hock)."""
    d = np.clip(np.hypot(x, y), abs(upper - lower) + .05, upper + lower - 1e-6)
    line = np.degrees(np.arctan2(x, -y))
    a = line + side * np.degrees(np.arccos(np.clip((upper ** 2 + d ** 2 - lower ** 2) / (2 * upper * d), -1, 1)))
    x, y = d * _dir(line) - upper * _dir(a)
    return a, a - side * ((side * (a - np.degrees(np.arctan2(x, -y)))) % 360)


class Joints:
    after = 1  # p.save() moves everything else before: getting on also moves the legs of a mount

    def __init__(self, mob):
        self.mob, self.rides, self.downs, self.o, self.hid, self.poses = mob, [], [], {}, {}, {}  # downs: when somebody gets on (1) or off (-1)
        mob.p.worn.append(self)

    def _make(self, name, long, side):
        """The two pieces of one leg, in the pixels of the mob's own."""
        mob, (_, parts, skin) = self.mob, self.body
        part, front = parts[name], side > 0
        boxes, img, k = skin(part)
        source, mirror, seen = np.array(img), part["shapes"][0].get("texture_mirror"), {}
        (x0, y0, z0), (x1, y1, z1) = boxes[0].low, boxes[0].high
        knee, cut, ankle = -long[0], -long[0] - long[1] / 2, -long[0] - long[1]

        def pixel(side_, at):
            at = np.minimum(at, (np.inf, y1 - .01, np.inf))
            inside = side_ in ("top", "bottom") and y0 < at[1] < y1 - .1  # an end inside the leg: like the skin around it, and darker because the sun shines on it, or it shows as a line of bright dots
            if inside:
                side_ = "front"
            if mirror:
                side_, at = {"left": "right", "right": "left"}.get(side_, side_), at * (-1, 1, 1)
            key = side_, inside, *(math.floor(v * k + 1e-6) for v in at)
            if key not in seen:  # 64 points to work out for each pixel otherwise
                seen[key] = tuple(int(v * (.55 if inside else 1)) for v in colour(boxes, source, k, side_, at))
            return seen[key]

        def even(side_, at):  # a lower end that is hidden in the next piece, but whose edge shows here and there: like the side it belongs to, or it is a dark line
            return pixel(min((at[0] - x0, "right"), (x1 - at[0], "left"), (at[2] - z0, "back"), (z1 - at[2], "front"))[1] if side_ == "bottom" else side_, at)

        def cap(side_, at):  # its upper side is the front of the knee
            return even(side_, np.array((at[0], knee + z1 + at[2] - .01, 0)) if side_ == "top" else at)
        joint = lambda at, **more: {"offset": at, "end_offset": 1, "part": "lower", "axis": "x", **more}
        lies = mob.legs.kind == "camel"  # only this one folds past a right angle. Then the two halves of its upper piece flicker wherever they are seen: its lower piece begins right behind the knee, in one plane with the cap, whose end would show as a dark line if it stood out
        end = knee - z1 - .1 if lies else cut + .3
        t = np.array((THIN, 0, THIN)) * (1 + lies)  # the lower piece reaches a little over the upper one: folded flat, that has fine gaps where it bends and ends. Under the cap its tip needs twice as much
        o = build(mob, f"{name} joints", [{"name": "upper", "position": (0, 0, 0), "bend": joint(knee, **({} if front else {"invert": True})), "boxes": [((x0, cut, z0) + t, (x1, y1 + self._above(name, front), z1) - t, even if lies else pixel)], "parts": [
            *[{"name": "cap", "position": (0, knee, 0), "boxes": [((x0, end - .05, z0), (x1, knee + z1, z1), cap)]}] * lies,
            {"name": "lower", "position": (0, cut, 0), "bend": joint(ankle - cut), "boxes": [((x0, y0, z0), (x1, end, z1), pixel)]}]}], mob[part["owner"]])
        o.d["inherit"] = {**o.d["inherit"], "alpha": True, "color": True}  # it fades and turns red with the mob, as a leg does
        more = {k: v for k, v in mob[name].d.items() if k not in o["upper"].d}  # no shadow, another depth: what set() gave the leg
        for piece in (o, *o.parts.values()):
            piece.set(**more)
        return o.at(*map(float, _place(part)))

    def _above(self, name, front):
        top, deep = self.mob.legs.top[name]
        return ABOVE["front" if front else "back"] if top == 0 == deep else 0

    def swing(self):
        mob, names, lines = self.mob, self.mob.legs.names, self.mob.p.data["timelines"]
        for d, v in self.hid.values():  # saved before: as the scene had it
            d.pop("VISIBLE") if v is None else d.update(VISIBLE=v)
        for o in self.o.values():
            o.d["keyframes"] = {"0": {**o.d["keyframes"]["0"], "VISIBLE": False}}
        self.hid, own = {}, {name: keys(mob[name].d) for name in names}
        if any(t["parent"] in {mob[name].id for name in names} for t in lines) or any(v.get("TEXTURE_OBJ") not in (None, *mob.legs.pictures) for ks in own.values() for _, v in ks) or any(isinstance(w, Stiff) and w.mob is mob and w.name in names for w in mob.p.worn):
            return
        runs = self._runs()
        whens = sorted([(run["frame"], run["frame"] + run["n"], run) for run in runs] + [(begins, begins + takes(mob), way) for begins, way in self.downs], key=lambda when: when[:2])
        if not whens:
            return
        where = places(mob, whens[-1][1] + 1)[0] if self.downs else None
        self.body = body_of(mob)
        for name, _, _, _, side, sole in mob.legs.legs:
            if name not in self.o:
                self.o[name] = self._make(name, LONG[mob.legs.kind]["front" if side > 0 else "back"], side)
            for part in self.o[name].parts.values():
                part.d["keyframes"] = {}
            if "cap" in self.o[name].parts:
                self.o[name]["cap"].key(0, "instant", visible=False)
            self.poses[name] = {}
            for begins, ends, what in whens:
                if isinstance(what, dict):
                    self._key(name, what, self._walk(what, name))
                else:
                    self._down(name, range(begins, ends + 1), what, where)
            self._show(name, own[name], whens)

    def _show(self, name, ks, whens):
        """Which of the two legs is seen, from each key of the mob's own leg to the next: that one only where it goes without knees, or where somebody posed it."""
        o, before = self.o[name], None
        posed = [any(abs(v.get(k, 0)) > (.01 if "POS" in k else .5) for k in (*POSE, "BEND_ANGLE_X", "BEND_ANGLE_Y", "BEND_ANGLE_Z")) or any(abs(v.get(f"SCA_{a}", 1) - 1) > .001 for a in "XYZ") for _, v in ks]
        for i, (f, v) in enumerate(ks):
            if any(begins <= f < ends + (f == ks[-1][0]) for begins, ends, _ in whens):
                old = False
            else:
                old = any("phase" not in r and r["frame"] <= f < r["end"] for r in self.rides) or posed[i] or i + 1 < len(ks) and posed[i + 1]
            self.hid[name, f] = v, v.get("VISIBLE")
            seen = v.get("VISIBLE", True)
            v["VISIBLE"] = seen and old
            if (new := seen and not old) != before:
                o.key(f if i else 0, "instant", visible=new)
                before = new
                if new and i and str(f) not in o["upper"].d["keyframes"]:  # it comes back where the mob stands: straight, not as it was when it was hidden
                    for part in (o["upper"].d, o["lower"].d):
                        part["keyframes"] = dict(sorted({**part["keyframes"], str(f): {"TRANSITION": "instant"}}.items(), key=lambda k: int(k[0])))

    def _key(self, name, run, rows):
        """rows: for every frame how far up the hip goes besides, and the angles of the three segments. The leg goes from the turn of the mob's own to its own in the plane of that: in a bend, or where the body rolls, that one leans already."""
        before = np.zeros(3)
        own, whole, trunk = (t.d["keyframes"] for t in (self.mob[name], self.mob, self.mob[self.mob.legs.trunk]))
        for i, (row, old) in enumerate(zip(rows, run["old"][name])):
            f, tip = run["frame"] + i, run["tip"][i]
            *turn, x, y, z = (own[str(f)].get(k, 0) for k in POSE)
            plane = _turn(*turn) @ _turn(0, 0, 180 * old[3]) @ _turn(old[0] + tip, 0, 0) @ _turn(-tip, 0, 0)  # how a leg in it that points straight down is turned
            body = _turn(0, whole[str(f)].get("ROT_Y", 0), 0) @ _turn(tip, trunk[str(f)].get("ROT_Y", 0), 0)
            roll, most = math.asin((body @ plane)[2, 0]), abs(math.asin(body[2, 0])) + .1
            if abs(roll) > most:  # the mob's own, folded up to the hip, rolls over to one side much further than the body leans; this one does not
                plane = plane @ _turn(0, math.degrees(math.copysign(most, roll) - roll), 0)
            up, a, b, c = self._aslant(name, row, old, (body @ plane)[2])
            x, y, z = (x, y, z) + plane @ (0, 0, up)
            before = self._put(name, f, "linear" if i < run["n"] else "instant", plane, (x, y, z), a, b, c, before)

    def _put(self, name, f, ease, plane, spot, a, b, c, before):
        """The keys for a frame. plane: how a leg that points straight down is turned; before: the angles of the upper piece in the last frame, so that these are the nearest of the same turn."""
        o, side, turn = self.o[name], 1 if "front" in name else -1, np.array(_angles(plane @ _turn(-a, 0, 0)))
        turn = min((t + 360 * np.round((before - t) / 360) for t in (turn, np.array((180 - turn[0], turn[1] + 180, turn[2] + 180)))), key=lambda t: np.linalg.norm(t - before))
        o["upper"].key(f, ease, **dict(zip(map(str.lower, POSE), map(float, (*turn, *spot)))), bend_angle_x=float(side * (a - b)))
        o["lower"].key(f, ease, bend_angle_x=float(b - c))
        self.poses[name][f] = a, b, c
        return turn

    def _down(self, name, frames, way, where):
        """Somebody gets on, or off with way -1: the hooves stay where they stand while the mob gives in its knees. A camel lies down and gets up again: it folds its front legs and kneels on them with upright forearms, then these lie down too, and its hind feet slide forwards while the hocks go down behind them."""
        kind, part, before = self.mob.legs.kind, self.body[1][name], np.zeros(3)
        _, (stood, _), _, _, side, (_, half) = next(leg for leg in self.mob.legs.legs if leg[0] == name)
        long, m, last = LONG[kind]["front" if side > 0 else "back"], math.copysign(1, part["position"][0]), len(frames) - 1
        (face, middle), (body, at) = where[None], where[part["owner"]]
        hang = np.einsum("fij,fi->fj", face, at + body @ _place(part) - middle)  # where its hip is without what the mob's own leg does: aside, forwards, up
        kneels, bends = _way(LIE["kneel"], last)[:, 0], abs(track(keys(self.mob[name].d), "BEND_ANGLE_X", frames[-1] + 1))
        for f in frames:
            i = f - frames[0] if way > 0 else frames[-1] - f
            late = max(0, i - 2 * ("left" in name))  # one after the other
            (aside, along, high), out = hang[f], 0
            if kind != "camel":
                far = math.sqrt(long[0] ** 2 + long[1] ** 2 + 2 * long[0] * long[1] * math.cos(math.radians(bends[f])))
                up, c = long[2] + far - high, 0  # it bends as far as the mob's own; the rest of the way the body comes down over it
                a, b = _two(stood - along, -far, *long[:2], side)
            else:
                if side > 0:
                    more, along, up, out, (a, b, c) = self._kneel(kneels[late], high, along, stood, *long, half)
                else:
                    more, along, up, out, (a, b, c) = self._crouch(high, hang[frames[late if way > 0 else last - late]][2], along, stood, *long, half)
                aside, out = aside + m * more, m * out
                square = min(1, max(0, (side * (a - b) - 75) / 15))  # past a right angle Mine-imator's bend ends in a point; the cap grows over it to a square corner
                self.o[name]["cap"].key(f, "linear" if f < frames[-1] else "instant", visible=bool(square > 0), sca_z=float(max(square, .01)))
            before = self._put(name, f, "linear" if f < frames[-1] else "instant", body[f].T @ face[f] @ _turn(0, 0, out), body[f].T @ (middle[f] + face[f] @ (aside, along, high + up) - at[f]) - _place(part), a, b, c, before)

    @staticmethod
    def _kneel(k, high, along, stood, l1, l2, l3, half):
        """A front leg of a camel that lies down, k: 1 when it kneels: how far out its hip is, how far forwards, how far up in the body, how far it is turned out, and its angles. First the foot still stands and the knee gives way, then the foot folds back and up, and the knee comes down under the shoulder."""
        flat, lift = 1 - _in(high, 1, 10.5), 1.5 * math.sin(math.pi * k)  # flat: 1 when the body lies
        kneels = half + l1 * math.cos(math.radians(LEAN))  # so high the hip is when it kneels
        up = kneels - high if high > 10.5 else kneels - 10.5 + (half - 1 - kneels + 10.5) * flat
        up = max(-.8, min(3, up)) * _soft(k)
        folds, tip, rest = _in(k, .06, .5), _in(k, .02, .6), (high + up - half) / l1  # rest: the cosine of a forearm whose knee is on the ground
        a, _ = _two(stood - along, l3 - high - up, l1, l2, 1)
        a += (LEAN + 10 * math.sin(math.pi * k) - a) * folds
        if rest < math.cos(math.radians(a)):
            a = math.degrees(math.acos(max(-1, min(1, rest))))
        foot = lambda b: min(b, _least(b - 40 * math.sin(math.pi * k), -96)) * tip

        def low(b):
            """How low the lowest point of the leg with that shin is."""
            c, ankle = foot(b), high + up - l1 * math.cos(math.radians(a)) - l2 * math.cos(math.radians(b))
            return min(ankle - half * abs(math.sin(math.radians(b))) * folds, ankle - l3 * math.cos(math.radians(c)) - half * abs(math.sin(math.radians(c))))
        b0, b1 = min(a, 0), -90
        for _ in range(30):
            b = (b0 + b1) / 2
            b0, b1 = (b, b1) if low(b) < lift * folds - 1e-6 else (b0, b)
        knee = stood - 1.75 + l1 * math.sin(math.radians(LEAN))  # it stays where it comes down
        return 1.6 * flat, along + (knee - l1 * math.sin(math.radians(a)) - along) * _in(k, .8, 1), up, 15 * flat, (a, b1, foot(b1))

    @staticmethod
    def _crouch(high, was, along, stood, l1, l2, l3, half):
        """The same for a hind leg, from how high its hip is, and was two frames ago for the second one: the hock goes back and down behind the foot, which slides forwards and tips up on its heel, until shin and foot lie on the ground, toes forwards, with the thigh folded into them."""
        flat, lies = 1 - _in(was, 1, 17), 1 - _in(high, 5, 19)
        c = float(np.interp(was, *np.transpose(FOOT)))
        heel = stood - half + (2.2 + l3 + half) * min(1, max(0, (19 - was) / 18))  # it slides forwards all the while, or it would have to jump at the end
        ankle, up = np.array((heel, 0)) + half * np.array((math.cos(math.radians(c)), math.sin(math.radians(c)))) - l3 * _dir(c), 1.5 * flat
        a, b = _two(*(ankle - (along, high + up)), l1, l2, -1)
        b += (float(np.interp(high, *np.transpose(SHIN))) - b) * lies
        hock = ankle - l2 * _dir(b)
        up = max(up, hock[1] - l1 - high)
        a += (-math.degrees(math.acos(max(-1, min(1, (high + up - hock[1]) / l1)))) - a) * lies
        hip = hock - l1 * _dir(a)
        out = 1 - _in(was, 1, 6)
        return 2.4 * out, hip[0], hip[1] - high, 8 * out, (a, b, c)

    def _aslant(self, name, row, old, level):
        """The same row where that plane also goes up or down along the way, as in a bend. level: how much each of its axes points up. The hoof stands on the ground all the same, on the spot of the mob's own, and the hip goes up or down for it."""
        e, (up, a, b, c), shin = math.atan2(-level[1], level[2]), row, math.radians(old[1])
        if abs(e) < 1e-6:
            return row
        _, _, upper, lower, side, sole = next(leg for leg in self.mob.legs.legs if leg[0] == name)
        l1, l2, _ = LONG[self.mob.legs.kind]["front" if side > 0 else "back"]
        own, line, flat = upper * _dir(old[0]) + lower * _dir(old[1]), l1 * _dir(a) + l2 * _dir(b), np.array((math.cos(shin), math.sin(shin)))
        was, now = (min(sole, key=lambda z: z * math.sin(shin - turn)) for turn in (0, e))  # the edge on which the mob's own stands: on level ground, and here
        x, y = own + now * flat + np.array(((math.cos(e), -math.sin(e)), (math.sin(e), math.cos(e)))) @ (line + (0, up) - own - was * flat + (was - now, 0))  # the fetlock
        down = math.sqrt(max(0, line @ line - x ** 2))  # the knee stays as it is
        more = math.degrees(math.atan2(x, down) - math.atan2(line[0], -line[1]))
        return y + down, a + more, b + more, c + math.degrees(e)

    def _runs(self):
        """The rides with knees; those that go on from one into the next are one. t: the strides since it began, x: how far it has come, w: how much of each gait there is in a frame, whole: 1 for its strides at full speed, 0 where it stands; stands: from t, to t, where along the way, and the pose it has if it is in the air when all begins."""
        runs, last, fast = [], None, np.array([stride / frames for _, stride, frames in (_gait(self.mob, gait) for gait in GAITS)])
        for r in self.rides:
            if "phase" not in r:
                last = None
                continue
            t, n = r["phase"] - r["phase"][0], len(r["phase"]) - 1
            w = np.tile([float(gait == r["gait"]) for gait in GAITS], (n + 1, 1))
            stands = {name: [[a - r["phase"][0], b - r["phase"][0], at, None] for a, b, at in rows] for name, (rows, _) in r["steps"].items()}
            whole = np.minimum(1, r["strong"][:, None] * np.sqrt(fast[list(GAITS).index(r["gait"])] / fast))  # for each gait; what ride() counts is only right for the new one
            step = (r["x"][1] - r["x"][0]) / (t[1] - t[0])
            if r["was"] or r["start"]:
                for rows in stands.values():
                    rows[0][0] = -math.inf
            if r["was"] and last and last["frame"] + last["n"] == r["frame"]:
                mix = _soft(np.minimum(1, np.arange(n + 1) / max(r["soon"], 6)))[:, None]
                at, x = last["t"][-1], last["x"][-1]
                for name, rows in stands.items():
                    for row in rows:
                        row[0], row[1], row[2] = row[0] + at, row[1] + at, row[2] + x
                    before = [row for row in last["stands"][name] if row[0] <= at + 1e-9]
                    if not r["steps"][name][1][1]:  # it stands: until now
                        before[-1][1] = rows[0][1]
                    last["stands"][name] = before + rows[1:]
                    last["old"][name] = last["old"][name][:-1] + r["old"][name]
                w = last["w"][-1] * (1 - mix) + w * mix
                for k, v in dict(t=t + at, x=r["x"] + x, w=w, whole=(w * whole).sum(1), tip=r["tip"], high=r["high"]).items():
                    last[k] = np.concatenate((last[k][:-1], v))
                last["n"] += n
                last["leaps"] += [(at, r["lands"] + at, last["t"][-1])] if "lands" in r else []
            else:
                if r["was"]:
                    for name, rows in stands.items():
                        if r["steps"][name][1][1]:  # it hangs in the air as the ride before, or a jump, left it
                            a, b, *_ = r["old"][name][0]
                            rows[0][1], rows[0][3] = 0, (a, b, b, 0)
                last = dict(frame=r["frame"], n=n, t=t, x=r["x"], w=w, whole=(w * whole).sum(1), stands=stands, before=0 if r["was"] or r["start"] else step, old=dict(r["old"]), leaps=[], **{k: r[k] for k in ("tip", "high")})
                runs.append(last)
            last["after"] = 0 if r["stop"] else (r["x"][-1] - r["x"][-2]) / (t[-1] - t[-2])
        return runs

    def _walk(self, run, name):
        """Every hoof stands where the one of the mob's own leg stands, and for as long. New: it stands flat while the leg goes over it, its heel comes up before it leaves, and in the air it folds back and reaches out again before it lands."""
        legs, (_, joint, upper, lower, side, sole) = self.mob.legs, next(leg for leg in self.mob.legs.legs if leg[0] == name)
        front, half, t = int(side > 0), sole[1], run["t"]
        leaps = np.array(run["leaps"] or [(math.inf,) * 3]).T[..., None]  # from when, down again, to when
        l1, l2, l3 = LONG[legs.kind]["front" if front else "back"]
        top, deep = legs.top[name]
        top = max(top, self._above(name, front))
        old = np.array(run["old"][name])
        through = old[:, 4]
        c, s = np.cos(np.radians(run["tip"])), np.sin(np.radians(run["tip"]))
        table = np.array((run["x"] + legs.at[0] + joint[0] * c + (joint[1] + old[:, 2]) * s, legs.at[1] + run["high"] + (joint[1] + old[:, 2]) * c - joint[0] * s, *old[:, :3].T, run["tip"]))
        blend = lambda at, values: sum(np.interp(at, t, w) * v for w, v in zip(run["w"].T, values))  # over a change of gait
        whole = lambda at: np.interp(at, t, run["whole"])
        clock = lambda at: np.interp(at, t, np.arange(len(t))) + np.minimum(0, at - t[0]) / (t[1] - t[0]) + np.maximum(0, at - t[-1]) / (t[-1] - t[-2])  # in frames: in the last strides before it stands each takes longer than the one before
        hoof = lambda k, at: blend(at, [HOOF[gait][k][front] for gait in GAITS])
        gaits = [_gait(self.mob, gait) for gait in GAITS]

        def seen(at):
            """The mob's own leg at that moment: where its hip is, forwards and up, its two angles, how far the hip is up in the body already and how the body is tipped. Before the start and after the end of a ride that goes on, the same moment of another stride; not after a jump, whose legs did something else then."""
            k = np.maximum(0, np.ceil(t[0] - at)) * (run["before"] > 0) - np.maximum(0, np.ceil(at - t[-1])) * (run["after"] > 0 and t[-1] not in leaps[2])
            now = np.clip(at + k, t[0], t[-1])
            rows = np.array([np.interp(now, t, row) for row in table])
            rows[0] += np.where(at < t[0], run["before"], run["after"]) * (at - now)
            return rows

        def spare(a, v):
            """How far a leg with that angle could come down out of the body before it leaves a gap under the belly."""
            turn = np.radians(a + v[5])
            return top * np.cos(turn) + deep + v[4] - np.maximum(-sole[0] * np.sin(turn), -half * np.sin(turn))
        need = lambda a, v: np.maximum(0, -spare(a, v))  # so far the hip has to go up in the body, more than it is already

        bent = lambda far: np.degrees(np.arccos(np.clip((far ** 2 - l1 ** 2 - l2 ** 2) / (2 * l1 * l2), -1, 1)))  # the bend of a knee or hock when the hip is so far from the fetlock, and the other way round
        apart = lambda bend: np.sqrt(l1 ** 2 + l2 ** 2 + 2 * l1 * l2 * np.cos(np.radians(bend)))
        rows, (begins, ends) = run["stands"][name], (t[0], t[-1])
        if not run["after"]:  # it halts, and its last stride takes longer and longer: a hoof is down when that of the mob's own leg all but is
            a, b = np.radians(table[2:4])
            low = table[1] - upper * np.cos(a) - lower * np.cos(b) + np.minimum(sole[0] * np.sin(b), sole[1] * np.sin(b))
            up = np.nonzero((low > .35) | (abs(table[0] + upper * np.sin(a) + lower * np.sin(b) - rows[-1][2]) > .5))[0]
            rows[-1][0] = min(rows[-1][0], t[min(up[-1] + 1, len(t) - 1)]) if len(up) else rows[-1][0]
        own = [row[:2] for row in rows]  # when the hoof of the mob's own leg comes down and leaves

        def ankle(to, c, v):
            """Where the fetlock is from the hip, forwards and up, when the hoof stands at `to` with that angle: on its heel or on its toe."""
            edge, x, y = np.where(c > 0, -half, half), np.cos(np.radians(c)), np.sin(np.radians(c))
            return np.array((to - v[0] + edge - edge * x - l3 * y, l3 * x - edge * y - v[1]))
        sinks = lambda at: np.minimum(1, 2 - 2 * whole(at))  # when it sets off and halts, the body is a little too high for legs that all but stand: they come down out of it, or they would stand on tiptoe
        for row in rows:  # there it also goes further than a leg reaches, and the hoof of the mob's own hovers; this one leaves sooner or lands later
            at = np.linspace(max(row[0], begins), min(row[1], ends), 60)
            v, c = seen(at), np.linspace(0, HEEL, 9)[:, None]
            x, y = ankle(row[2], c * np.sign(row[2] - v[0]), v)
            fits = at[(-y - np.sqrt(np.maximum(0, (l1 + l2) ** 2 - x ** 2))).min(0) - sinks(at) * np.maximum(0, spare(v[2], v)) < .2]
            if row[0] < ends and row[1] > begins and 1 < len(fits) < 60:
                row[:2] = row[0] if fits[0] == at[0] else fits[0], row[1] if fits[-1] == at[-1] else fits[-1]
        on, off, place = np.array([row[:3] for row in rows], float).T
        down = np.where(np.isfinite(on) & np.isfinite(off), off - on, 0)
        downs = [np.broadcast_to(g["down"], len(legs.names))[legs.names.index(name)] for g, *_ in gaits]
        usual = np.array([blend(np.clip(b if np.isfinite(b) else a, begins, ends), downs) for a, b in zip(on, off)])
        down = np.where(down == 0, usual, down)  # it stood before all began, or goes on standing
        lands = np.where(np.isfinite(on), on, off - down)
        lands = np.where(np.isfinite(lands), lands, begins)
        leaves = np.where(np.isfinite(off), off, lands + down)
        land, push = (hoof(k, at) * whole(at) * np.minimum(1, down / usual) for k, at in (("land", lands), ("off", leaves)))
        land = land * np.isfinite(on)
        flat = np.where(np.isfinite(off), hoof("flat", lands) * down, np.minimum(hoof("flat", lands) * down, ends - lands))
        rolls = np.where(np.isfinite(off), np.where(np.isfinite(on), leaves - (1 - hoof("roll", leaves)) * down, np.maximum(leaves - (1 - hoof("roll", leaves)) * down, begins)), np.inf)

        give = np.where(((leaps[0] < leaves) & (lands < leaps[2])).any(0) & (front > 0), CARRY, BEND)

        def stand(k, at):
            """The angles while hoof number k stands, at t, and how far the hip goes up for it, or down with a minus."""
            v0, v1, v2 = seen(at), seen(np.where(np.isfinite(rolls[k]), rolls[k], at)), seen(leaves[k])
            tips, rises = at > rolls[k], np.where(np.isfinite(rolls[k]), np.clip((at - rolls[k]) / np.maximum(leaves[k] - rolls[k], 1e-9), 0, 1), 0) ** 2  # the heel comes up, ever faster
            to, over, open_ = place[k], push[k], land[k] * (1 - _in(at - lands[k], 0, flat[k]))

            def reaches(up, most_down):
                """The same for a hip that is so much further up, and how far that is out of reach."""
                x, y = ankle(to, open_, v0)
                sunk = np.minimum(most_down, np.maximum(0, up - y - np.sqrt(np.maximum(0, (l1 + l2) ** 2 - x ** 2))))
                hip = np.array((0 * up, up - sunk))
                far = lambda c, v=v0: np.hypot(*ankle(to, c, v) - hip)
                near = lambda c, v=v0: (l1 + l2) * (1 - (.004 if front else .03) * np.minimum(1, abs(ankle(to, c, v)[0]) / 3))  # a leg that is all but straight whips round at the next step, and a hock is never quite straight
                bend = lambda c, v: bent(np.minimum(far(c, v), near(c, v)))
                now, last = bend(0, v0), bend(over, v2)  # the knee or hock goes evenly to the bend with which it leaves: it does not first straighten further and then snap back
                least = last - np.maximum(0, last - bend(0, v1)) * (1 - rises)
                most = lambda c: np.where(tips, np.minimum(near(c), apart(np.maximum(now, least))), near(c))
                c = np.where(tips, over * rises * _in(now, 10, 35), open_)
                short, low, high = far(c) > most(c), c, np.where(to > v0[0], HEEL, -HEEL)
                if short.any():  # out of reach with a flat hoof: it stands on its heel or its toe
                    for _ in range(12):
                        mid = (low + high) / 2
                        more = far(mid) > most(mid)
                        low, high = np.where(more, mid, low), np.where(more, high, mid)
                    c = np.where(short & (far(high) < far(c)), high, c)
                x, y = ankle(to, c, v0) - hip
                lower = np.maximum(0, -y - np.sqrt(np.maximum(0, (l1 + l2 - 1e-6) ** 2 - x ** 2)))
                rest = np.clip(-y - np.sqrt(np.maximum(0, (l1 + l2 - 1e-6) ** 2 - x ** 2)), -.02 * sinks(at), 0)  # when it all but stands and the body is a hair too low, the leg goes up into it: a knee would bend 5 degrees for that
                lower, y = lower + rest, y + lower + rest
                rest = np.maximum(0, y + np.sqrt(np.maximum(0, apart(give[k]) ** 2 - x ** 2)))  # where the body crouches before a jump, it goes up instead of bending further
                lower, y = lower - rest, y - rest
                return *_two(x, y, l1, l2, side), c, lower + sunk
            up, less = np.zeros(len(at)), sinks(at) * spare(0, v0)
            for i in range(8):  # the higher the hip, the less the leg is turned
                a, b, c, lower = reaches(up, less)
                more = need(a, v0) - up, sinks(at) * np.maximum(0, spare(a, v0)) - less
                wrong = np.abs(more) >= .02
                if not wrong.any() or i == 7:
                    break
                up, less = np.where(wrong, (up + more[0] / 2, less + more[1] / 2), (up, less))
            out = np.array((a, b, c, up - lower))
            for i in np.nonzero(k == 0)[0] if rows[0][3] else ():
                out[:, i] = rows[0][3]
            return out.T

        # Frames of the ride, and some more on both sides: a swing is worked out as a whole, and from two frames before it to two after
        extra = [math.ceil(1 / abs(step)) + 3 if goes else 3 for goes, step in ((run["before"], t[1] - t[0]), (run["after"], t[-1] - t[-2]))]
        steps = [(t[1] - t[0]) if run["before"] else 1e-7, (t[-1] - t[-2]) if run["after"] else 1e-7]
        at = np.concatenate((t[0] - steps[0] * np.arange(extra[0], 0, -1), t, t[-1] + steps[1] * np.arange(1, extra[1] + 1)))
        first, eps = extra[0], 1e-4 / len(t) * (t[-1] - t[0])
        which = np.maximum(np.searchsorted(on, at + eps, "right") - 1, 0)
        stood = at <= off[which] + eps
        out = np.zeros((len(at), 4))
        out[stood] = stand(which[stood], at[stood])
        for k in range(len(on) - 1):
            air = np.nonzero(~stood & (which == k))[0]
            if len(air) and air[-1] >= first and air[0] < first + len(t) and air[0] >= 2 and air[-1] + 2 < len(at):
                close = stand(np.array((k, k, k, k + 1, k + 1, k + 1)), np.array((off[k], *at[air[0] - 2:air[0]], on[k + 1], *at[air[-1] + 1:air[-1] + 3])))
                middle = (off[k] + on[k + 1]) / 2
                calm = blend(middle, [CALM[gait] * max(1, (clock(on[k + 1]) - clock(off[k])) / max(1 - d, on[k + 1] - off[k]) / frames) ** 4 for gait, (_, _, frames), d in zip(GAITS, gaits, downs)])  # the same path with more frames in between
                rise = np.array(RISE.get(legs.kind, (0, 0))) * front * blend(middle, (0, 0, 1))
                left, landed = own[k][1], own[k + 1][0]
                flight = ((off[k] < leaps[1]) & (leaps[1] <= on[k + 1] + eps)).any()
                flies = (t > left) & (t < landed)
                over = np.r_[through[0] * (left == t[0]), through[flies], np.r_[through, 0][np.searchsorted(t, landed)] or 1]
                over = (over - over[0]) / (over[-1] - over[0])  # how much of the time in the air is over for the mob's own leg
                u = (clock(at[air]) - clock(off[k])) / (clock(on[k + 1]) - clock(off[k]))
                v = seen(at[air])
                v[2:4] = seen(np.interp(u, over, np.r_[left, t[flies], landed]))[2:4]
                out[air] = self._swing(u, v, seen(np.array((left, landed)))[2:4].T, close, need, side, (l1, l2, l3), half, hoof("hang", middle), .5 if flight else hoof("top", middle), calm, rise, whole(at[air]), LEAPS if flight else LETGO)
        return out[first:first + len(t)][:, [3, 0, 1, 2]]

    @staticmethod
    def _swing(u, v, own, close, need, side, long, half, hang, top, calm, rise, whole, letgo):
        """All frames of a leg in the air at once. It follows the swing of the mob's own leg at first and lets go of it later, and changes its turn as little as it can from one frame to the next, from the last two frames on the ground to the first two after it: so it arrives with the speed it has there."""
        (l1, l2, l3), (knee, elbow) = long, rise
        share = l3 / (l2 + l3)
        before, after, ends, n = close[0], close[3], close[[1, 2, 4, 5]], len(u)
        first, late = 1 - _in(u, 0, .5), _in(u, .5, 1)
        line = lambda s: np.array((s[0], s[1] - share * (s[1] - s[2])))[:, None]  # the forearm, and from the knee to the hoof: what the mob's own leg has
        a, b = v[2:4] + (line(before) - own[0][:, None]) * first + (line(after) - own[1][:, None]) * late  # the swing measured on real horses, out of the new push-off and into the new landing
        fold = hang * whole * np.where(u < top, _in(u, 0, top), 1 - _in(u, top, .85)) + (before[1] - before[2]) * (1 - _in(u, 0, top)) + (after[1] - after[2]) * _in(u, .8, 1)
        high = _in(u, 0, .2) * (1 - _in(u, .35, .7))
        a, up = a + np.minimum(knee, np.maximum(0, 80 - a)) * high, before[3] * first + after[3] * late + elbow * high
        b = a + side * _least(-side * (a - b - share * fold), -BEND)
        raw = np.array((a, b, _least(b - fold, MOST), np.maximum(up, need(a, v))))

        free = 1 - _in(u, *letgo)
        turn = np.diff(np.eye(n + 4), 2, axis=0)
        inner, outer = turn[:, 2:-2], turn[:, [0, 1, -2, -1]] @ ends
        ranges = np.hstack((raw, ends.T))[:3]
        lines = np.array([(-side, side, 0, 0), (side, -side, 0, 0), *np.eye(4)[:3], *-np.eye(4)[:3]])  # a knee or hock bends no further than BEND and never the wrong way, and no segment swings much further than in that swing: a paw stays out of the face
        most = np.array((BEND, 0, *(BEYOND - ranges.min(1)), *(ranges.max(1) + BEYOND)))[:, None]
        slope = np.repeat(np.concatenate((np.zeros((2, 4)), lines))[:, :, None], n, 2)
        slope[1, 3] = 1  # and 0 for the hoof: the ground bends the leg, it does not push the hip up

        def room(way):
            """What must not go below 0, for every frame: how high the hoof is above the ground, how much further up the hip is than it needs, and the lines above. In slope: how much each changes with the angles and the hip."""
            sin, cos = np.sin(np.radians(way[:3])), np.cos(np.radians(way[:3]))
            edge = np.sqrt(sin[2] ** 2 + .01)  # heel or toe, whichever is lower; round where it changes, or the search jumps from one to the other for ever
            slope[0, :3] = np.radians((l1 * sin[0], l2 * sin[1], l3 * sin[2] - half * sin[2] * cos[2] / edge))
            slope[1, 0] = need(way[0] - .5, v) - need(way[0] + .5, v)
            return np.vstack((v[1] + way[3] - l1 * cos[0] - l2 * cos[1] - l3 * cos[2] - half * edge, way[3] - need(way[0], v), lines @ way + most))
        floor, raws = np.zeros((2 + len(lines), n)), room(raw)[0]
        floor[0] = .4 * np.sin(math.pi * u) ** 2
        floor[0, raws.argmax()] = max(floor[0, raws.argmax()], raws.max())  # an even path is a flatter one: once the hoof comes up as far as in that swing
        done, much, push, hard = raw.copy(), np.ones((4, n + 2)), np.zeros(floor.shape), np.array((HARD[0], *[HARD[1]] * (len(floor) - 1)))[:, None]
        diagonal = np.arange(n)
        for i in range(TRIES):
            short = hard * (floor - room(done))
            now, push = np.maximum(0, push + short), np.maximum(0, push + short / 4)  # it grows until there is room; faster, and it swings to and fro without an end
            each, held = np.zeros((4, n, 4, n)), (now > 0) * hard
            for k in range(4):
                each[k, :, k] = calm * inner.T @ (much[k][:, None] * inner)
                each[k, diagonal, k, diagonal] += free
            each[:, diagonal, :, diagonal] += np.einsum("ri,rki,rli->ikl", held, slope, slope)
            wish = free * raw - calm * (much * outer.T) @ inner + np.einsum("ri,rki->ki", now + held * np.einsum("rli,li->ri", slope, done), slope)
            new = done + (np.linalg.solve(each.reshape(4 * n, 4 * n), wish.ravel()).reshape(4, n) - done) * 4 / max(8, 8 + i - EVEN)  # ever smaller steps, or some swings never come to rest
            moved, done = abs(new - done).max(), new
            if moved < .002 and i > EVEN:
                break
            if i < EVEN:  # where the turn changes most it counts for more, until the change is spread evenly
                change = abs(done @ inner.T + outer.T) + .1
                much = np.sqrt(much * change / change.mean(1)[:, None])
        done[3] = np.maximum(done[3], need(done[0], v))
        done[3] += np.maximum(0, -room(done)[0])  # in the crouch before a jump there may be no such path
        return done.T
