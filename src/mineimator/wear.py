"""Hair and clothes that hang on a mob and swing by themselves: nothing to key, p.save() works out how they move from what the mob does.

    Wear(steve, "long hair")
    Wear(steve, "cape", "#B02E26")
    Wear(steve, "scarf", "#3C78D8", wind=(60, 0))      # a wind to the right, in units a second

Hair comes out of the skin's own pixels, and so does a coat without a colour. Each piece is a chain of strips two pixels high that bend, one hanging on the other.
"""
import math
from types import SimpleNamespace

import numpy as np

from .check import _turn, keys
from .faces import _rgb
from .limbs import body_of, build, colour

H = 2  # how high one strip is
STEPS = 3  # of the calculation per frame
CALM = 1.6  # how fast swinging dies away, per second
SETTLE = 48  # frames it hangs before the film begins, and before the first frame after a cut
SKIP = 24  # units in one frame: more is a jump to another place, not a movement

# drag: how much the air holds it, per second; stiff: how much it wants to go on straight, flat: how little it bends sideways, both 0 to 1; not through: these parts of the body
LEGS = "right_leg", "left_leg"
WEAR = {"hair": {}, "long hair": dict(drag=1, stiff=.03, flat=.05, not_through=("head", "body")), "ponytail": dict(drag=.7, stiff=.075, flat=0, not_through=("head", "body")),
        "cape": dict(drag=1.3, stiff=.025, flat=.35, not_through=("body", *LEGS)), "scarf": dict(drag=1.7, stiff=.02, flat=.05, not_through=("body", *LEGS)), "coat": dict(drag=.8, stiff=.28, flat=.9, not_through=LEGS)}
COLOURS = {"cape": "#A32A22", "scarf": "#B8342B"}


def _noise(*at):
    """The same small unevenness every time, as Minecraft's textures have it."""
    return math.sin(sum((i + 1) * 12.9898 * math.floor(v + 1e-6) for i, v in enumerate(at))) * 43758.5453 % 1


def _ease(name, t):
    if name == "instant":
        return t * 0
    kind = next((k for k in ("inout", "in", "out") if name.startswith("ease" + k)), None)
    if not kind:
        return t
    power = {"quad": 2, "cubic": 3, "quart": 4, "quint": 5}.get(name.removeprefix("ease" + kind))
    f = (lambda t: t ** power) if power else (lambda t: 1 - np.cos(t * math.pi / 2))  # shortcut: bounce, back and elastic count as a sine, good enough for what only hangs on it
    return f(t) if kind == "in" else 1 - f(1 - t) if kind == "out" else np.where(t < .5, f(2 * t) / 2, 1 - f(2 - 2 * t) / 2)


def track(ks, name, n, default=0.0):
    """A keyed value in each of the first n frames."""
    out = np.full(n, float(default))
    if ks:
        out[:ks[0][0]] = ks[0][1].get(name, default)
        for (a, u), (b, v) in zip(ks, [*ks[1:], (max(n, ks[-1][0] + 1), ks[-1][1])]):
            from_ = u.get(name, default)
            out[a:b] = (from_ + (v.get(name, default) - from_) * _ease(u["TRANSITION"], (np.arange(a, b) - a) / (b - a)))[:max(0, n - a)]
    return out


def _turns(ks, n, names=("ROT_X", "ROT_Y", "ROT_Z"), plus=(0, 0, 0)):
    """plus: the turn a part has by itself, as the neck of a horse; keys come on top of it."""
    return np.array([_turn(*r) for r in zip(*(track(ks, k, n) + more for k, more in zip(names, plus)))])


def _spots(ks, n):
    return np.stack([track(ks, f"POS_{a}", n) for a in "XYZ"], 1)


def _up(v):
    """From the model's directions (up is y, front is z) to the scene's."""
    return np.array((v[0], v[2], v[1]), float)


def stand(p, d, n):
    """Where a row of the timeline is in the first n frames: turn, place and size, with all that it hangs on."""
    if d is None:
        return np.tile(np.eye(3), (n, 1, 1)), np.zeros((n, 3)), np.ones(n)
    lines = {t["id"]: t for t in p.data["timelines"]}
    if d["type"] == "bodypart":  # what hangs on it goes with the half that bends, and counts from the bend
        mob = SimpleNamespace(p=p, d=lines[d["part_of"]], parts={t["model_part_name"]: SimpleNamespace(d=t) for t in lines.values() if t.get("part_of") == d["part_of"]})
        where, size = places(mob, n)
        turn, at = where[d["model_part_name"] + "'"]
        return turn, at + turn @ (0, 0, body_of(mob)[1][d["model_part_name"]].get("bend", {}).get("offset", 0)) * size[:, None], size
    turn, at, size = stand(p, lines.get(d["parent"]), n)
    ks = keys(d)  # shortcut: what goes along a path (path_obj) does not feel that movement
    return turn @ _turns(ks, n), at + np.einsum("fij,fj->fi", turn, _spots(ks, n)) * size[:, None], size * track(ks, "SCA_Z", n, 1)


def places(mob, n, parts=None):
    """Where every body part is in the first n frames: {name: (turn, place)} for the half at its joint, {name + "'"} for the half that bends; and how big the mob is."""
    turn, at, size = stand(mob.p, mob.d, n)
    out = {None: (turn, at), "None'": (turn, at)}
    for name, part in (parts or body_of(mob)[1]).items():
        turn, at = out[f"{part['owner']}'"]
        ks = keys(mob.parts[name].d) if name in mob.parts else []
        at = at + np.einsum("fij,fj->fi", turn, _spots(ks, n) + _up(part.get("position", (0, 0, 0)))) * size[:, None]
        turn = turn @ _turns(ks, n, plus=_up(part.get("rotation", (0, 0, 0))))
        out[name] = out[name + "'"] = turn, at
        if bend := part.get("bend"):
            joint = bend.get("offset", 0) * np.eye(3)[{"left": 0, "right": 0, "front": 1, "back": 1}.get(bend["part"], 2)]
            half = _turns(ks, n, [f"BEND_ANGLE_{a}" for a in "XYZ"])
            half = half.transpose(0, 2, 1) if bend.get("invert") else half
            out[name + "'"] = turn @ half, at + np.einsum("fij,fj->fi", turn, joint - half @ joint) * size[:, None]
    return out, size


def _few(frames, values, slack=1.2):
    """The frames that are needed so that straight lines between them stay within `slack` degrees."""
    keep, todo = {0, len(frames) - 1}, [(0, len(frames) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a > 1:
            t = (np.arange(a, b + 1) - a)[:, None] / (b - a)
            off = abs(values[a:b + 1] - values[a] - (values[b] - values[a]) * t).max(1)
            if off.max() > slack:
                c = a + int(off.argmax())
                keep.add(c)
                todo += [(a, c), (c, b)]
    return sorted(keep)


class Wear:
    def __init__(self, mob, what, color=None, wind=(0, 0)):
        if what not in WEAR:
            raise ValueError(f"nothing to wear called {what!r}; there are {', '.join(WEAR)}")
        self.mob, self.what, self.wind, self.chains, self.seen = mob, what, wind, [], {}
        name, self.body, self.skin = body_of(mob)
        trunk = next((s for s in self.body.get("body", {}).get("shapes", []) if s["type"] == "block"), None)
        if not trunk or "head" not in self.body or any(trunk.get("rotation", ())) or trunk["to"][1] - trunk["from"][1] <= max(trunk["to"][a] - trunk["from"][a] for a in (0, 2)):
            raise ValueError(f"a {name} has no upright body with a head on it to wear a {what}")
        self.on = "head" if "hair" in what or what == "ponytail" else "body"
        if self.on == "head" and name != "human":
            raise ValueError(f"a {name} has no hair of its own to build with; only players have")
        color = color or COLOURS.get(what)
        self.color = _rgb(color) if color else None
        boxes, img, self.k = self.skin(self.body[self.on], self.body.get("hat", {}).get("shapes", ()) if self.on == "head" else ())
        self.boxes, self.source, self.box = boxes, np.array(img), boxes[0]
        parts = getattr(self, "_" + what.replace(" ", "_"))()
        todo = [*parts]
        while todo:
            q = todo.pop()
            q["boxes"] = [(low, high, self._once(paint)) for low, high, paint in q["boxes"]]
            todo += q.get("parts", ())
        self.o = build(mob, what, parts, mob[self.on])
        bend = self.body[self.on].get("bend")
        if what == "coat":
            self.o.d["lock_bend"] = False  # from the waist down
        elif bend:
            self.o.at(0, 0, -bend.get("offset", 0))  # what hangs on a bent half counts from the bend
        for c in self.chains:
            if c["tilt"]:
                self.o[c["name"] + "1"].key(0, "instant", rot_x=c["tilt"])
        mob.p.worn.append(self)

    def __getitem__(self, part):
        return self.o[part]

    # what it looks like: every function gives the pieces for build(), in the model's directions (x to the mob's left, y up, z to the front)

    def _strip(self, name, at, n, wide, thick, paint, side=-1, tilt=0):
        """A chain of n strips that hangs from `at`, the middle of its upper edge. side: which side of the body it may not go through, 1 the front. wide: a number, or one for every strip."""
        wide = [wide] * n if isinstance(wide, (int, float)) else wide
        self.chains.append(dict(name=name, at=at, n=n, wide=max(wide), thick=thick, side=side, tilt=tilt))
        part = None
        for i in reversed(range(n)):
            (x, y, z), w = at, wide[i] / 2
            part = {"name": f"{name}{i + 1}", "position": (0, -H, 0) if i else at, "boxes": [((x - w, y - H * (i + 1), z - thick / 2), (x + w, y - H * i, z + thick / 2), paint)],
                    "bend": {"offset": -H / 2, "part": "lower", "axis": ["x", "z"], "size": H, "detail": 2}, "parts": [part] if part else []}
        return part

    def _cloth(self, bottom, inside="front", stripes=()):
        """Paint in one colour: folds from top to bottom, a hem, darker where it is turned to the body."""
        def pixel(side, at):
            much = .93 + .1 * _noise(at[0] + 40, at[1] + 40) + (.05 if math.floor(at[0] + 40) % 3 else -.06)
            if at[1] < bottom + 1:
                much -= .2
            if any(a <= at[1] - bottom < a + 1 for a in stripes):
                return tuple(int(min(255, 90 + .75 * c)) for c in self.color)
            return tuple(int(min(255, max(0, c * much * (.72 if side == inside else 1)))) for c in self.color)
        return pixel

    def _own(self, side, at):
        return colour(self.boxes, self.source, self.k, side, at)

    def _once(self, paint):
        """The same paint, but every pixel is worked out only once: there are 64 points in each."""
        seen = self.seen.setdefault(paint, {})

        def pixel(side, at):
            key = side, *(math.floor(v * self.k + 1e-6) for v in at)
            if key not in seen:
                seen[key] = paint(side, at)
            return seen[key]
        return pixel

    def _cape(self):
        (x0, _, z0), (x1, y1, z1) = self.box.low, self.box.high
        paint, wide = self._cloth(y1 - 16), x1 - x0
        collar = {"name": "collar", "position": (0, 0, 0), "boxes": [((x0 - .35, y1 - 1.3, z0 - .95), (x1 + .35, y1 + .05, z1 + .35), self._cloth(-99))]}
        return [collar, self._strip("cape", ((x0 + x1) / 2, y1 - .3, z0 - .55), 8, wide, .7, paint)]

    def _scarf(self):
        (x0, _, z0), (x1, y1, z1) = self.box.low, self.box.high
        ring = {"name": "ring", "position": (0, 0, 0), "boxes": [((x0 - .6, y1 - 1.7, z0 - .9), (x1 + .6, y1 + .3, z1 + .9), self._cloth(-99))]}
        top, m = y1 - .9, (x0 + x1) / 2
        return [ring, self._strip("front", (m + 2.2, top, z1 + 1.3), 4, 2.4, .8, self._cloth(top - 8, "back", (2, 4)), 1), self._strip("back", (m + 1.6, top, z0 - 1.3), 6, 2.4, .8, self._cloth(top - 12, "front", (2, 4)))]

    def _coat(self):
        (x0, y0, z0), (x1, y1, z1) = self.box.low, self.box.high
        m, out = (x0 + x1) / 2, []

        def pixel(side, at):
            if self.color:
                return self._cloth(y0 - 7)(side, at)
            down = (y0 - at[1]) % 6
            seen = "back" if at[2] < 0 else "front"
            c = self._own(side if side in ("left", "right") and not x0 < at[0] < x1 else seen, (at[0], y0 + 3.5 + min(down, 5.99 - down), at[2]))  # the shirt goes on below its lower edge; three rows of it, no emblems
            return tuple(int(v * (.8 if at[1] < y0 - 7 else 1)) for v in c)
        waist = {"name": "waist", "position": (0, 0, 0), "boxes": [((x0 - .36, y0 - .1, z0 - .36), (x1 + .36, y0 + 2.6, z1 + .36), pixel),
                 ((x0 - .5, y0 + 2.5, z0 - .5), (x1 + .5, y0 + 3.7, z1 + .5), lambda s, at: tuple(int(c * (.85 + .3 * _noise(at[0] + 40, at[2] + 40))) for c in (84, 56, 34)))]}  # a belt
        for side, z in ((1, z1 + .03), (-1, z0 - .03)):
            for name, x, hip in (("right", (x0 + m) / 2, x0), ("left", (m + x1) / 2, x1)):
                out.append(q := self._strip(f"{name}_{'front' if side > 0 else 'back'}", (x, y0 + .4, z), 4, (x1 - x0) / 2, .6, pixel, side))
                while q:  # and round the hip, up to the middle of the side
                    (_, low, _), (_, high, _) = q["boxes"][0][:2]
                    q["boxes"].append(((hip - .29, low, min(z, 0)), (hip + .33, high, max(z, 0)), pixel))
                    q = q["parts"][0] if q["parts"] else None
        return [waist, *out]

    def _hair(self):
        return self._cut()[0]

    def _cut(self):
        """The hair of the skin as locks, each as long as its pixels go down from the top of the head, and what paints more of it."""
        (x0, y0, z0), (x1, y1, z1) = low, high = self.box.low, self.box.high
        w, h, d = (round(v) for v in self.box.size)
        top = np.array([self._own("top", (x0 + i + .5, y1, z0 + j + .5)) for i in range(w) for j in range(d)])
        hair, face = np.median(top, 0), np.median([self._own("front", (x0 + i + .5, y0 + j + .5, z1)) for i in range(2, w - 2) for j in range(1, h // 2)], 0)
        if abs(hair - face).max() < 25:
            raise ValueError("this skin has no hair to build with: the top of its head has the colour of its face")
        is_hair = lambda c: np.linalg.norm(c - hair) < np.linalg.norm(c - face)
        true = lambda c: c if np.linalg.norm(c - hair) < 90 else hair  # no ties and glasses in it
        look = lambda c: tuple(int(min(255, v)) for v in (np.array(self.color) * c.mean() / max(hair.mean(), 1) if self.color else c))
        sides = {"front": (w, lambda i: (x0 + i, z1)), "back": (w, lambda i: (x0 + i, z0)), "right": (d, lambda i: (x0, z0 + i)), "left": (d, lambda i: (x1, z0 + i))}
        boxes, longest = [], {}
        for side, (n, where) in sides.items():
            across = side in ("front", "back")

            def paint(s, at, side=side):
                at = [min(max(v, a + .01), b - .01) for v, a, b in zip(at, low, high)]
                while at[1] < y1 - 1 and not is_hair(self._own(side, at)):
                    at[1] += 1  # below the last hair: the pixel above
                c = self._own(side, at)
                return look(true(c))
            rows = []
            for i in range(n):
                x, z = where(i + .5)
                hairy = [is_hair(self._own(side, (x, y1 - j - .5, z))) for j in range(h)] + [False]
                rows.append(next((j for j in range(h) if not hairy[j] and (side == "front" or not hairy[j + 1])), h))  # a tie of one pixel does not end it
            if side == "front":
                rows = [min(r, h * 3 // 8) if 0 < i < n - 1 else r for i, r in enumerate(rows)]  # the eyes stay free
            longest[side], i = rows, 0
            while i < n:
                wide = 2 if i + 1 < n and abs(rows[i] - rows[i + 1]) < 2 else 1
                long, odd = max(rows[i:i + wide]), (i // 2 + (side == "back")) % 2
                a, b = i, i + wide
                if long:
                    out, down = .62 + .33 * odd, y1 - long - (.45 * odd if long < h and side != "front" else 0)  # the brows are right under the fringe
                    if across:
                        z = where(0)[1]
                        boxes.append(((x0 + a, down, min(z, z + math.copysign(out, z))), (x0 + b, y1, max(z, z + math.copysign(out, z))), paint))
                    else:
                        x = where(0)[0]
                        a, b = z0 + a - .6 * (a == 0), z0 + b + .6 * (b == n)  # around the corners
                        boxes.append(((min(x, x + math.copysign(out, x)), down, a), (max(x, x + math.copysign(out, x)), y1, b), paint))
                i += wide

        def crown(s, at):
            c = self._own("top", (min(max(at[0], x0 + .01), x1 - .01), y1, min(max(at[2], z0 + .01), z1 - .01)))
            return look(true(c))
        edges = np.linspace(x0 - .9, x1 + .9, 6)
        boxes += [((a, y1 - .02, z0 - .9 + .3 * (i % 2)), (b, y1 + .65 + .35 * (i % 2), z1 + .55 + .35 * (i % 2)), crown) for i, (a, b) in enumerate(zip(edges, edges[1:]))]

        def more(s, at):
            """Hair that goes on below the head, or away from it: the back of the head up and down again."""
            tall = max(2, min(h, max(longest["back"])))
            down = (y1 - at[1]) % (2 * tall)
            q = (min(max(at[0], x0 + .5), x1 - .5), y1 - min(down, 2 * tall - .01 - down), z0)
            c = self._own("back", q)
            return look(true(c) * (.94 + .1 * _noise(at[0] + 40, at[1] + 40)))
        return [{"name": "cut", "position": (0, 0, 0), "boxes": boxes}], more

    def _ponytail(self):
        parts, more = self._cut()
        (x0, _, z0), (x1, y1, _) = self.box.low, self.box.high
        m, y = (x0 + x1) / 2, y1 - 2.2
        band = {"name": "band", "position": (0, 0, 0), "boxes": [((m - 1.4, y - 1.3, z0 - 1.7), (m + 1.4, y + 1.3, z0 - .8), lambda s, at: tuple(int(c * (.9 + .2 * _noise(at[0] + 40, at[1] + 40))) for c in (150, 40, 44)))]}
        return [*parts, band, self._strip("tail", (m, y, z0 - 1.6), 6, (2.2, 2.6, 2.6, 2.3, 1.9, 1.3), 1.9, more, tilt=62)]

    def _long_hair(self):
        parts, more = self._cut()
        (x0, y0, z0), (x1, _, _) = self.box.low, self.box.high
        wide = (x1 - x0) / 4
        return [*parts, *(self._strip(f"lock{i + 1}_", (x0 + wide * (i + .5), y0 + 1, z0 - (.31, .47)[(i + 1) % 2]), n, wide, (.62, .95)[(i + 1) % 2], more) for i, n in enumerate((5, 6, 5, 4)))]

    # how it moves

    def swing(self):
        """Key every strip from the mob's own movement; p.save() does this, when all acting is there."""
        if not self.chains:
            return self
        lines = self.mob.p.data["timelines"]
        n = 1 + max((int(f) for t in lines for f in t["keyframes"] if t["type"] != "audio"), default=0)
        dt, air, chains = 1 / self.mob.p.data["project"]["tempo"], WEAR[self.what], self.chains
        where, size = places(self.mob, n)
        turn, at = where[self.on + ("" if self.what == "coat" else "'")]
        long, count = max(c["n"] for c in chains), len(chains)
        tilt = np.array([_turn(c["tilt"], 0, 0) for c in chains])
        hang = np.array([_up(c["at"]) for c in chains]) + tilt @ (0, 0, -H / 2)  # the first bend
        root = np.einsum("fij,cj->fci", turn, hang) * size[:, None, None] + at[:, None]
        first = np.einsum("fij,cjk->fcik", turn, tilt)  # how the upper half of the first strip is turned
        half = np.array([[c["wide"] / 2, c["thick"] / 2] for c in chains])
        side = np.array([c["side"] for c in chains])

        solid = []  # what it may not go through: (part, low, high) as boxes in the scene's directions
        for name in air["not_through"]:
            if name in self.body and (shapes := self.skin(self.body[name])[0]):
                low, high, bend = _up(shapes[0].low), _up(shapes[0].high), self.body[name].get("bend")
                cut = bend["offset"] if bend else None
                if cut is None:
                    solid.append((name, low, high))
                else:
                    upper = bend["part"] == "upper"
                    solid += [(name + "'" * upper, np.array((*low[:2], cut)), high), (name + "'" * (not upper), low, np.array((*high[:2], cut)))]

        gravity, sway = np.array((0, 0, -157.)), np.array((*self.wind, 0.))
        ks = np.arange(count) * 1.7
        points = np.stack([root[0] + first[0] @ (0, 0, -H * i * size[0]) for i in range(long + 1)], 1)
        before, angles = points.copy(), np.zeros((n, count, long, 2))
        self.path, shift = np.zeros((n, *points.shape)), np.zeros((n, count, 3))  # where every joint is, and how far a coat was pushed out
        sub, drag, stiff, flat = dt / STEPS, air["drag"], air["stiff"], air["flat"]
        moved = [f == 0 or np.linalg.norm(at[f] - at[f - 1]) > SKIP * size[f] for f in range(n)]
        for f, late in ((f, late) for f in range(n) for late in (range(SETTLE, -1, -1) if moved[f] else (0,))):
            g, last = f, max(f - 1, 0)
            back = turn[g] @ turn[last].T
            if late == SETTLE or not moved[f] and np.trace(back) < 1.6:  # put somewhere else, or turned more than 72 degrees in one frame: it comes along as it hangs
                points, before = ((q - at[last]) @ back.T + at[g] for q in (points, before))
                last = g
            elif moved[f]:
                last = g
            ahead = (at[f + 1] - at[f]) / dt if late and f + 1 < n and not moved[f + 1] else 0  # it already streams behind somebody who comes running into the shot
            step = H * size[g]
            t = (f - late) * dt
            blow = sway * (1 + .35 * math.sin(2.1 * t) + .2 * math.sin(5.3 * t)) + np.stack([5 * np.sin(1.3 * t + ks) + 3 * np.sin(2.9 * t + 2 * ks), 6 * np.sin(1.7 * t + ks), 0 * ks], 1)[:, None] - ahead
            along = ((root[g] - root[last]) / dt)[:, None]
            for s in range(1, STEPS + 1):
                speed = (points - before) / sub
                speed = speed + (along - speed) * CALM * sub  # swinging dies away, also without wind
                before, points = points, points + (speed + ((blow - speed) * drag + gravity * size[g]) * sub) * sub
                points[:, 0] = root[last] + (root[g] - root[last]) * s / STEPS
                pull = np.zeros_like(points)
                for _ in range(3 if self.what == "coat" else 1):  # legs hit it hard
                    for part, low, high in solid:
                        r, o = where[part][0][g], where[part][1][g]
                        q = (points - o) @ r / size[g]
                        fat = half[:, 1:] + (.3 if self.what == "coat" else .15)
                        inside = (q[..., 0] > low[0] - half[:, :1] + .3) & (q[..., 0] < high[0] + half[:, :1] - .3) & (q[..., 2] > low[2] - .3) & (q[..., 2] < high[2] + .3) & (q[..., 1] > low[1] - fat) & (q[..., 1] < high[1] + fat)
                        inside[:, 0] &= self.what == "coat"  # only a coat gives way where it is sewn on, or the legs come through at the hip
                        q[..., 1] = np.where(inside, np.where(side[:, None] > 0, high[1] + fat, low[1] - fat), q[..., 1])
                        points = np.where(inside[..., None], q @ r.T * size[g] + o, points)
                    points[..., 2] = np.maximum(points[..., 2], .4)  # the ground
                    way, across = first[g] @ (0, 0, -1), first[g] @ (1, 0, 0)
                    for i in range(1, long + 1):
                        d = points[:, i] - points[:, i - 1]
                        d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6) + stiff * way
                        d -= flat * (d * across).sum(1, keepdims=True) * across
                        way = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
                        to = points[:, i - 1] + way * step
                        pull[:, i] += to - points[:, i]
                        points[:, i] = to
                before = before.copy()
                before[:, 1:-1] += .9 * pull[:, 2:]  # what hangs below pulls back; without this the free end whips itself up
            if not late:
                self.path[f] = points
                shift[f] = np.einsum("cij,ci->cj", first[g], points[:, 0] - root[g]) / size[g]
                for c in range(count):
                    r = first[g, c]
                    for i in range(chains[c]["n"]):
                        x, y, z = (points[c, i + 1] - points[c, i]) @ r / step
                        a = math.degrees(math.atan2(-y, -z)), math.degrees(math.asin(min(1, max(-1, x))))
                        a = [min(75, max(-75, v)) for v in a]
                        angles[g, c, i] = a
                        r = r @ _turn(*a, 0)
        for c, chain in enumerate(chains):
            for i in range(chain["n"]):
                o = self.o[f"{chain['name']}{i + 1}"]
                o.d["keyframes"].clear()
                out = shift[:, c, 1:] * (i == 0 and self.what == "coat")
                for f in _few(range(n), np.hstack((angles[:, c, i], out * 8))):  # an eighth of a unit counts like a degree
                    o.key(f, "linear", bend_angle_x=float(angles[f, c, i, 0]), bend_angle_y=float(angles[f, c, i, 1]), pos_y=float(out[f, 0]), pos_z=float(out[f, 1]))
        return self
