"""Riding: a mount that walks, trots or gallops, and somebody on its back.

    horse = p.char("horse", saddle="true").at(0, 0, 0, rot_z=90)
    steve = p.char("human")
    Rider(steve, horse)                                  # his seat, feet, hands and the reins follow the horse; nothing to key
    end = ride(horse, 12, (300, 0), "trot", stop=False)  # sets off by itself
    end = jump(horse, end, (420, 0))                     # over the fence there, and goes on: out of a trot or a gallop
    end = ride(horse, end, [(500, 0), (620, 160), (500, 320)], "gallop")  # goes over into a gallop, in a bend through these points, and comes to a halt there
    Rider(steve, horse, on=60, off=300)                  # or he walks up to it, gets on, and off again; a camel, pig, strider or wolf too

Every hoof stays where it lands until it is lifted. The time of the gaits is measured on Mine-imator's own cycles and on AnxiousCynic's gallop (youtube.com/watch?v=QOg4BtLUQoU), the way the legs swing on real horses and camels; pig and chicken have quick little steps of their own. stiff=True: Minecraft's own straight legs.
"""
import functools
import json
import math

import numpy as np

from .check import _turn, keys, value
from .config import assets_dir
from .limbs import Turned, _aim, _angles, _rest, bend_to, body_of, last_frame
from .moves import place

# For a horse, whose legs are 11 long; other mobs take longer or shorter steps, in their own time.
# stride: units and frames; down: the part of a stride that a hoof stands; hind: how high the hips of the hind legs are, as a part of the leg, how much that goes up and down, how often a stride, when it is highest; hop: the same for the front, over what the front legs carry; neck: how far forward, nod, when; tail
# feet: when each lands, as a part of the stride: right hind, left hind, right front, left front; ahead: how much of its stand a hind hoof is before the hip
GAITS = {
    "walk": dict(stride=13, frames=22, down=.56, ahead=.25, lift=.05, hind=(.955, 0, 2, 0), hop=(0, 2, 0), neck=(2, 3, 2, .1), tail=(0, 5), feet=(0, .5, .25, .75)),
    "trot": dict(stride=26, frames=15, down=.38, ahead=.32, lift=.06, hind=(.945, .025, 2, .04), hop=(0, 2, 0), neck=(4, 2, 2, .3), tail=(10, 6), feet=(0, .5, .5, 0)),
    "gallop": dict(stride=56, frames=14, down=.205, ahead=.33, lift=.14, hind=(.94, .06, 1, .76), hop=(.06, 1, .08), neck=(20, 7, 1, .62), tail=(24, 13), feet=(0, .13, .4, .56)),
}
CAMEL = {  # as in the game, both legs of one side go together, the hind one a little ahead: they never meet under the belly. A real one paces also when it runs
    "walk": dict(stride=16, frames=26, down=.58, ahead=.38, hind=(.93, 0, 2, 0)),
    "trot": dict(stride=22, frames=12, down=.43, ahead=.33, hind=(.925, .015, 2, .04)),
    "gallop": dict(stride=30, frames=9, down=.35, ahead=.35, lift=.08, hind=(.925, .015, 2, .04), hop=(.01, 2, .47)),
}
# A bear gallops low, long on the ground, and its rump and its shoulders seesaw: hops has when each of them goes up, how long it is up and how many units; down: for each foot; low: how many units it goes lower than it stands. In the walk it waddles: roll, how far to each side, when to the right one. Stride in units and frames of its own
BEAR = {
    "walk": dict(stride=14, frames=30, down=.7, feet=(0, .5, .23, .73), lift=.05, neck=(20, 6, 2, .1), low=.6, roll=(5, .28)),
    "gallop": dict(stride=36, frames=13, down=(.42, .34, .28, .28), feet=(0, .27, .37, .58), reach=.46, lift=.1, swing="bear", neck=(20, 28, 1, .6), low=1.6, hops=((.61, .39, 3.3), (.86, .51, 3.1))),
}
# these don't go like real animals but with quick little steps: the feet take a path, and the knees bend as they have to, often far, and jump. Another mob goes like that as soon as its name is here
QUICK = {"pig", "chicken"}
PATH = {  # lift: front and hind feet; hop: how high the body goes, how often a stride, when; tip: nose down, when
    "walk": dict(stride=14, frames=24, down=.62, lift=(1.8, 1.2), hop=(.25, 2, .1), tip=(.6, .3)),
    "trot": dict(stride=30, frames=16, down=.42, lift=(4, 2.6), hop=(.8, 2, .46), tip=(.8, .2)),
    "gallop": dict(stride=58, frames=14, down=.22, lift=(5, 3.6), hop=(1.3, 1, .9), tip=(5, .56)),
}
# how a leg goes through the air, from lifting off to landing at even moments: the angles of its upper and its lower half from the vertical, + towards the head. Measured on real horses and camels (Muybridge's plates, and a camel's pace)
# hind: the upper half goes back first and the lower one hangs, then both swing forwards. front: the knee goes forwards while the lower half folds back
SWING = {
    "walk": (((-47, -14), (-47, -8), (-50, 3), (-49, 12), (-43, 22), (-35, 30), (-20, 36), (-14, 37), (-20, 37)), ((-25, -29), (-18, -40), (-4, -50), (9, -56), (20, -53), (32, -42), (43, -25), (45, -3), (38, 18))),
    "trot": (((-47, -22), (-50, -26), (-54, -12), (-54, 5), (-49, 20), (-37, 33), (-23, 40), (-10, 43), (-10, 41)), ((-28, -35), (-11, -57), (10, -66), (31, -58), (47, -41), (52, -15), (47, 7), (41, 22), (31, 31))),
    "gallop": (((-58, -30), (-61, -66), (-71, -67), (-81, -35), (-81, 6), (-59, 33), (-24, 50), (-10, 50), (-12, 46)), ((-40, -45), (-34, -97), (-10, -110), (14, -100), (55, -51), (71, -8), (70, 33), (54, 50), (25, 35))),
    "bear": (((-45, -49), (-43, -57), (-33, -60), (-18, -55), (-3, -43), (12, -25), (26, -7), (38, 7), (42, 14)), ((-34, -42), (-34, -56), (-24, -59), (-8, -51), (9, -33), (25, -16), (39, 1), (47, 14), (42, 18))),
}
# its head hangs low before its chest: a dog reaches out low and straight, and folds its forearm back level under the chest (Muybridge's plate of a galloping dog)
SWING["wolf"] = SWING["gallop"][0], ((-40, -50), (-36, -82), (-15, -94), (10, -86), (30, -55), (44, -10), (47, 30), (42, 42), (36, 38))
SWING["wolf trot"] = SWING["trot"][0], ((-28, -35), (-14, -62), (4, -80), (20, -82), (32, -66), (38, -32), (38, 2), (34, 22), (31, 31))
SWING["cow"] = ((-56, -30), (-58, -62), (-60, -63), (-54, -35), (-42, 4), (-28, 32), (-16, 48), (-10, 50), (-12, 46)), SWING["gallop"][1]  # its legs are at the very edge of its body: the hind one comes forwards with its upper half first, or that sticks out under the tail like a stub
# a straight leg only swings a little further than from where it lifts off to where it lands, the front one less far back, or it meets the hind one
SWING["rock"] = ((0, 0), (-8, -8), (-10, -10), (-6, -6), (0, 0), (4, 4), (5, 5), (4, 4), (0, 0)), ((0, 0), (-4, -4), (-5, -5), (-3, -3), (0, 0), (4, 4), (6, 6), (5, 5), (0, 0))
# how much of the QUICK ones' hop and tip these have when they trot or gallop, and how much lower they go than their legs need: the body goes up and down and dives with its nose, and the front legs give way. A horse and a camel carry it steadily
ACTION = {"llama": (1.2, 1.5, .9), "cow": (1.2, 1.5, .2), "goat": (1.4, 1.5, 0), "wolf": (1.5, 1.7, .4), "polar_bear": (1.2, 1.4, 0)}
BENDS = {"polar_bear": (22, 45)}  # how far a leg bends at most where it stands and in the air: a square one gets no shorter by it, it stands on its corner. It slides up into the body instead
# of these. ahead: as in GAITS, reach: the same for the front hooves; slide: how much of a hind and of a front leg can go up into the body, like a shoulder blade, before its joint has to bend far
GIVES = {"walk": dict(ahead=.5, reach=.5, slide=(.3, .3), hop=(0, 1, 0), tip=(0, 0)), "trot": dict(ahead=.36, reach=.6, slide=(.3, .3)), "gallop": dict(ahead=.36, reach=.7, slide=(0, .3))}
# what one of these does in its own way. held: how much higher it carries its head, or the front legs would be in front of its face, and how far that turns against the dive; with slide 1 a front leg stands nearly straight, like a strut. The wolf's bounce and dive come later in the stride: so they add up at its rump and not at its neck, and the head stays calm
OWN = {
    ("cow", "gallop"): dict(swing="cow"),
    ("camel", "walk", "rock"): dict(hop=(.4, 2, .3)),
    ("camel", "trot", "rock"): dict(down=.4, ahead=.35, reach=.55, hop=(.7, 2, .22), roll=(5, .24)),
    ("camel", "gallop", "rock"): dict(down=.35, ahead=.35, reach=.55, lift=.08, hop=(.75, 2, .2), tip=(7.5, .5), roll=(6, .2)),
    ("chicken", "walk", "rock"): dict(hop=(1, 2, .2), roll=(9, .28)),
    ("chicken", "trot", "rock"): dict(hop=(1.2, 2, .2), roll=(9, .17)),
    ("chicken", "gallop", "rock"): dict(down=.26, reach=.5, hop=(2, 2, .2), roll=(9, .13)),
    ("wolf", "trot"): dict(swing="wolf trot", slide=(.3, 1), low=-.2, held=(.5, .65)),
    ("wolf", "gallop"): dict(swing="wolf", slide=(.15, 1), reach=.6, hop=(1.8, 1, .72), tip=(8.5, .66), low=-.5, held=(.5, .65)),
}
# stiff="rock": straight legs under a body that rocks, for all but the bear, which rocks by itself. A leg that has to get shorter slides up into the body, but as little as can be: in a walk and a trot the body is highest while the hooves are below it, as on stilts, and it leans from side to side; in a gallop the rump goes up while the hind legs swing under it, and then the shoulders. A lively body also in the walk, or it hovers
ROCK = {
    "walk": dict(lift=.05, roll=(5, .28), ahead=.42, reach=.57, hop=(.45, 2, .28), tip=(2.5, .53)),
    "trot": dict(lift=.06, down=.34, ahead=.31, reach=.67, roll=(3, .19), hop=(1, 2, .17), tip=(5, .17)),
    "gallop": dict(lift=.14, ahead=.32, hop=(1.8, 1, .9), tip=(11, .56)),
}
STEP = {"polar_bear": .65, "camel": .85, "pig": .75, "chicken": .7}  # shorter steps than a horse of that size: the heavy ones, and stubby or very long legs
STIFF = {  # no knees, as in the game: the legs only swing from the hip. Units and frames of a stride; with longer ones the ravager's legs of one side run into each other, the strider's swing further than in the game, and the hoglin steps into its own face
    "ravager": {"walk": (22, 30), "trot": (28, 16), "gallop": (28, 11)}, "strider": {"walk": (18, 24), "trot": (26, 15), "gallop": (28, 11)},
    "hoglin": {"walk": (16, 22), "trot": (20, 14), "gallop": (22, 10)}}
# stiff=True, as Minecraft 26.3 itself moves them: straight legs that swing from the hip, as far and as quickly as the speed says. Units a frame when it walks by itself, in between, and when it runs away (the horse: with a rider)
GAME = {
    "horse": (.73, 2.1, 6.5), "camel": (.95, 2.4, 3.8), "llama": (.44, 2.2, 4), "cow": (1.2, 3, 4.7), "goat": (1.2, 3, 4.7), "wolf": (2.6, 4.2, 5.9), "polar_bear": (1.8, 4.5, 7.3), "pig": (1.8, 2.3, 2.9), "chicken": (1.8, 2.7, 3.6),
}
PACING = {  # the camel's own keys, of its right legs; the left ones do the same half a stride later. At which part of a stride, how many degrees back, and how far lifted; the body: how far it rolls to its left
    "back": (((0, 22.5), (.417, -22.5), (1, 22.5)), ((0, 0), (.25, 4), (.417, 0))), "front": (((0, 22.5), (.5, -22.5), (1, 22.5)), ((0, 0), (.305, 4), (.5, 0))),
    "body": ((0, 2.5), (.667, -2.5), (1, 2.5)), "tail": ((0, 1), (.5, -1), (1, 1)),
}
# a spider's feet from front to back: how far before the hip, how far beside it, when they land. A stride is 20 units; the foot stands for .4 of it, 8 units, and rises 4
FEET = ((8.2, 6, 0), (3.7, 11.3, .5), (-3.7, 11.3, .25), (-8.2, 6, .75))
# how many units a frame it falls faster in every frame. GRAVITY: the real one, 16 units are 1 m and 24 frames 1 s. FALLS: in the game, where a jump is 1.25 blocks high and takes 12 ticks
GRAVITY, FALLS = .27, .77
# as SWING, over a fence: from pushing off to landing. hind: its hock goes back, short: a hind leg with a knee, stiff: a straight one
LEAP = {
    "hind": ((-45, -42), (-62, -55), (-78, -62), (-86, -55), (-86, -40), (-72, 0), (-45, 30), (-22, 36), (-5, 20)),
    "short": ((-45, -45), (-62, -70), (-65, -88), (-50, -95), (-15, -95), (20, -80), (38, -35), (30, 0), (10, 10)),
    "front": ((-25, -30), (10, -60), (50, -78), (74, -82), (78, -80), (72, -62), (56, -20), (38, 18), (22, 22)),
    "stiff hind": ((-35, -35), (-48, -48), (-52, -52), (-48, -48), (-38, -38), (-20, -20), (2, 2), (12, 12), (8, 8)),
    "stiff front": ((-20, -20), (5, 5), (28, 28), (38, 38), (38, 38), (34, 34), (28, 28), (22, 22), (15, 15)),
    "lump hind": ((-15, -15), (-22, -22), (-20, -20), (-10, -10), (0, 0), (6, 6), (9, 9), (10, 10), (8, 8)),
    "lump front": ((-12, -12), (-18, -18), (-14, -14), (-6, -6), (0, 0), (6, 6), (12, 12), (14, 14), (10, 10)),
}
# what goes with it, in degrees and units: 0 is where the jump begins, 1 where the last hoof leaves the ground, 2 where the first one is down again, 3 the end. neck: + is forwards and down; chin: how much of the way up a head goes that would hit the fence; lean and rise: as in Rider.sway()
FOLLOW = {
    "neck": ((0, 10), (.6, -14), (1, -4), (1.5, 32), (1.85, 24), (2.3, -10), (3, 14)), "tail": ((0, 18), (1, 32), (1.4, 26), (2, 60), (2.3, 46), (3, 22)),
    "chin": ((0, 0), (.6, .8), (.9, 1), (1.2, 1), (1.6, 0), (3, 0)),
    "lean": ((0, 18), (.65, 4), (1, 26), (1.5, 44), (1.88, 24), (2.25, -4), (3, 18)), "rise": ((0, 1), (.6, 0), (1, 2.2), (1.5, 2.7), (2, 2.2), (2.4, 0), (3, 1)),
}
HAIR = .05  # so far inside stands a leg whose side is in one plane with that of the body, or both flicker where it goes up in there; a hind leg twice as far, or it flickers with the front one where they cross
BODY = ("body", "head", "right_arm", "left_arm", "right_leg", "left_leg")
ANGLES = ("ROT_X", "ROT_Y", "ROT_Z", "BEND_ANGLE_X")
# where one sits, read from Minecraft 26.3 and brought to the size of Mine-imator's models: the part he goes with, how far forward, how high over the ground
# only on the strider he sits higher than in the game (27.2) and with flat legs: there they sink into its head and come out of its forehead. Here it is how high its head is, for his legs lie on it
SEATS = {
    "horse": ("body", -.5, 21), "camel": ("body", 8, 32), "llama": ("body", -4.8, 21.9), "pig": ("body", 0, 13.9), "strider": ("head", 0, 28), "ravager": ("body", -1, 36.2), "polar_bear": ("body", 0, 18.7), "wolf": ("body", -1, 13.1),
    "goat": ("body", 0, 17.8), "cow": ("body", 0, 21.9), "hoglin": ("body", 0, 23.9), "chicken": ("body", -1.6, 11.2), "spider": ("body", 0, 12.2), "zombie": ("head", 0, 32.2),
}
BACK = {"camel": -11.2}  # where a second one sits: how far forward; as high as the first
HIPS = {"human": 1.65, "illager": 1.65}  # how high his hips are over that; .8 for the others
STIRRUP, REIN = (7.4, 1.8, -9), (3.4, 5.5, 4)  # of a saddled horse: where the feet and the hands are, seen from the hips of the rider

MOUNT = 28  # frames that getting on a horse takes, and getting off; takes() says it for any mount
SIDE = {"horse": (16, -.7), "camel": (18.5, 3), "pig": (12.5, -1.5), "strider": (18, 0)}  # where he stands for that: how far to the left of the mount's middle, how far before it
# getting on, backwards for getting off: at which frame what is where; None is how he stands at the start and how he sits at the end. Places as in SIDE and over the ground, `root` is where his soles would be if he stood upright
# turn: -90 looks at the mount; look: his head down, to his left; knee: which way it goes, out, forwards, up; reins: 1 in his hands
CLIMB = {
    "horse": {
        "root": ((3, None), (9, (16, -.7, -.1)), (12, (15.8, -.7, -1.1)), (15, (14, -.7, 5)), (18, (8.6, -.7, 12)), (22, (3.4, -.6, 11.9)), (26, None)),
        "turn": ((2, None), (4, -90), (17, -90), (23, 0), (26, None)),
        "lean": ((2, None), (8, 6), (12, 11), (17, 30), (22, 20), (26, None)),
        "look": ((2, None), (5, (16, 0)), (11, (4, 0)), (17, (-20, 10)), (21, (-14, 24)), (26, None)),
        "left_foot": ((2, None), (5, (12.5, 1.3, 9)), (8, (7.4, 1.3, 12.4)), (26, None)),
        "right_foot": ((2, None), (13, None), (15, (15.4, -4, 5.1)), (17, (14, -12, 13)), (18.5, (11.5, -17, 24)), (20, (1, -16, 28.5)), (21.5, (-9, -11, 26)), (23, (-12, -2, 21)), (24.5, (-9, 1.3, 13.6)), (26, None)),
        "left_hand": ((2, None), (7, (4.6, 5.6, 23.8)), (13, (4.6, 5.6, 23.8)), (17, (4.6, 5.6, 21.8)), (22, (4.6, 5.6, 21.8)), (26, None)),
        "right_hand": ((2, None), (7, (4.6, -6, 23.6)), (13, (4.6, -6, 23.6)), (16, (4.6, -6, 21.8)), (18, (0, -1, 25)), (20, (-4, 5.6, 21.8)), (22, (-4, 5.6, 21.8)), (26, None)),
        "left_knee": ((0, (.1, 1, 1)), (11, (.1, 1, 1)), (15, (1, .1, .2)), (20, (1, .2, .2)), (26, (1.4, 1, .5))),
        "right_knee": ((0, (.1, 1, .5)), (22, (.1, 1, .5)), (26, (1.4, 1, .5))),
        "reins": ((0, 0), (22, 0), (26, 1)),
    },
    "pig": {
        "root": ((3, None), (7, (12.3, -1.5, -.3)), (11, (12, -1.5, -1.6)), (13, (11.5, -1.5, 0)), (16, (8, -1, 5)), (19, (2.5, 0, 6.8)), (21, (.3, 0, 6)), (23, (0, 0, 3.4)), (25, (0, 0, 5.4)), (27, (0, 0, 3.55)), (28, None)),
        "turn": ((2, None), (4, -90), (14, -90), (20, 0), (27, None)),
        "lean": ((2, None), (7, 30), (11, 40), (15, 36), (18, 42), (21, 38), (23, 28), (25.5, -8), (27, None)),
        "look": ((2, None), (6, (10, 0)), (12, (0, 0)), (17, (-28, 10)), (22, (-24, 0)), (24, (20, 0)), (28, None)),
        "left_foot": ((2, None), (6, (12.5, .5, .3)), (12, (12.5, .5, .8)), (14, (12, 1, 1)), (17, (12, 3, 6)), (20, (11.5, 4.5, 6)), (23, (11.5, 5, 6)), (25, (9, 10, 11)), (27, None)),
        "right_foot": ((2, None), (6, (12.5, -3.5, .3)), (11, (12.5, -3.5, .8)), (13, (13, -6, 4)), (15, (11, -12, 13)), (17, (4, -14, 19.5)), (19, (-6, -10, 19)), (21, (-11.5, -1, 12)), (23, (-11.5, 5, 6)), (25, (-9, 10, 11)), (27, None)),
        "left_hand": ((2, None), (6, (3, 3, 16)), (21, (3, 3, 16)), (23.5, (6, 8, 18)), (25, None)),
        "right_hand": ((2, None), (6, (3, -6.5, 16)), (13, (3, -6.5, 16)), (16, (0, -1, 20)), (18, (-3, 4, 16)), (21, (-3, 4, 16)), (23.5, (-6, 8, 18)), (25, None)),
        "left_knee": ((0, (.1, 1, .5)), (14, (.1, 1, .5)), (19, (1, .6, .3)), (26, (0, .15, 1))),
        "right_knee": ((0, (.1, 1, .5)), (20, (.1, 1, .5)), (23, (1, .6, .3)), (26, (0, .15, 1))),
        "elbows": ((22, .6), (26, 0)),
    },
    "strider": {
        "root": ((2, None), (6, (18, 0, -2.4)), (8, (17.8, 0, -2.3)), (10, (16, 0, 3.5)), (12.5, (12.8, 0, 9.8)), (14, (11.8, 0, 9.8)), (16, (11.6, 0, 9)), (20, (11.2, 0, 16.5)), (23, (8, 0, 19.2)), (26.5, (2, 0, 20)), (29.5, (0, 0, 17.7)), (31, (0, 0, 19.8)), (33, (0, 0, 18)), (34, None)),
        "turn": ((2, None), (4, -90), (21, -90), (27, 0), (33, None)),
        "lean": ((2, None), (6, 22), (8, 22), (10, 4), (13, 8), (16, 4), (20, 30), (23, 46), (27, 42), (30, 26), (31.5, -8), (33, None)),
        "look": ((2, None), (6, (-34, 0)), (10, (-20, 0)), (14, (-6, 0)), (19, (0, 0)), (24, (-28, 12)), (28, (-20, 0)), (30, (10, 0)), (34, None)),
        "left_foot": ((2, None), (3.5, (18, 2, 1)), (8, (18, 2, 1)), (10, (16.4, 2.2, 3.4)), (12.5, (13.4, 2.6, 10)), (16, (12, 2.8, 9.2)), (20, (11.8, 2.8, 17.8)), (23, (12.4, 5, 23.5)), (26, (12.5, 8.5, 30)), (29, (9, 11, 32.5)), (32, None)),
        "right_foot": ((2, None), (3.5, (18, -2, 1)), (8, (18, -2, 1)), (10, (16.4, -2.2, 3.4)), (12.5, (13.4, -2.6, 10)), (16, (12, -2.8, 9.4)), (18, (12.6, -3.4, 15)), (20.5, (13.5, -5.5, 27)), (22.5, (10.5, -9, 33.5)), (24.5, (3, -14, 35)), (26.5, (-7, -11.5, 34.5)), (28.5, (-12.5, -1, 33)), (30.5, (-9.5, 8, 31.5)), (32, None)),
        "left_hand": ((2, None), (6, (23, 7, 10.5)), (8, (22.5, 7.5, 11)), (10, (13, 6.5, 24)), (13, (5.8, 5.5, 30.6)), (17, (5.8, 5.5, 30.6)), (20, (5.8, 5.5, 29)), (27, (5.8, 5.5, 29)), (29.5, (8, 7, 34)), (31, None)),
        "right_hand": ((2, None), (6, (23, -7, 10.5)), (8, (22.5, -7.5, 11)), (10, (13, -6.5, 24)), (13, (5.8, -5.5, 30.6)), (17, (5.8, -5.5, 30.6)), (20, (5.8, -5.5, 29)), (22, (5.8, -5.5, 29)), (24, (0, 0, 32)), (26, (-5.8, 5.5, 29)), (28, (-5.8, 5.5, 29)), (29.5, (-8, 7, 34)), (31, None)),
        "left_knee": ((0, (.1, 1, .5)), (8, (.1, 1, .5)), (11, (1, .1, .1)), (21, (1, .1, .1)), (25, (.6, .4, 1)), (32, (0, 0, 1))),
        "right_knee": ((0, (.1, 1, .5)), (8, (.1, 1, .5)), (11, (1, .1, .1)), (19, (1, .1, .1)), (21.5, (.3, 1, .4)), (24, (.1, 1, .5)), (28, (.6, .4, 1)), (32, (0, 0, 1))),
        "elbows": ((28, .6), (32, 0)),
    },
    "camel": {
        "root": ((28, None), (32, (18, 3, -.1)), (36, (17, 3, -.9)), (38, (14.5, 3, 1)), (41, (9, 3, 5)), (43.5, (3, 3, 6)), (46, (0, 3, 3.2)), (48, None)),
        "turn": ((2, None), (4, -90), (38, -90), (44, 0), (48, None)),
        "lean": ((2, None), (5, -8), (8, 6), (13, 20), (18, 20), (28, 24), (33, 32), (37, 42), (41, 38), (44, 24), (46, 20), (47, None)),
        "look": ((2, None), (6, (-20, 0)), (12, (0, 0)), (26, (20, 0)), (33, (0, 0)), (38, (-26, 0)), (43, (-24, 0)), (48, None)),
        "left_foot": ((29, None), (31, (16, 5, 1.5)), (33, (14.5, 5.5, 0)), (34, (14.5, 5.5, 0)), (36, (14.5, 5.5, .5)), (38, (14.5, 5.5, .5)), (41, (14, 6, 6)), (44, (12, 8, 9)), (48, None)),
        "right_foot": ((28, None), (31, (18.5, 1, .5)), (36, (18.5, 1, .5)), (38, (17, .8, 7)), (40, (10.5, 6, 16)), (42, (1, 10, 20)), (44, (-7, 10, 16)), (48, None)),
        "left_hand": ((2, None), (6.5, (12, 6, 28)), (9.5, (9.3, 5.5, 25)), (13.5, (9.3, 5.5, 15)), (22, (9.3, 5.5, 15)), (27, (9, 5.5, 14)), (32, (4, 6.5, 13.4)), (42, (4, 6.5, 13.4)), (48, None)),
        "right_hand": ((28, None), (32, (3, -1.5, 19)), (39, (3, -1.5, 19)), (42, (-1, 2, 21)), (48, None)),
        "left_knee": ((0, (.1, 1, .5)), (40, (.1, 1, .5)), (46, (0, .15, 1))),
        "right_knee": ((0, (.1, 1, .5)), (42, (.1, 1, .5)), (46, (0, .15, 1))),
        "elbows": ((42, .6), (46, 0)),
    },
}
# what the mount does meanwhile: a part, frame, how far it turns; + is its nose to the left, its tail to the right
NUDGE = {
    "horse": {"neck": ((2, 0), (8, 14), (15, 14), (24, 0)), "tail": ((9, 0), (13, -16), (18, 14), (24, 0))},
    "pig": {"head": ((2, 0), (6, 26), (14, 26), (19, -14), (24, 0))},
}
GIVE = {  # how far its knees bend when he sits down, how far the body sinks into its legs besides, and when; a strider staggers: how far it leans to its left
    "horse": (12, 0, ((21, 0), (24, 1), (27, 0))),
    "pig": (30, 1.6, ((21, 0), (23, 1), (25, .1), (27, .5), (29, 0))),
    "strider": (40, 2, ((11, 0, 0), (14, .6, 7), (18, .2, 4), (24, .2, 5), (27, .1, -2), (30, 1, -7), (33, .4, 3), (36, 0, 0))),
}
FLAP = {"left": ((9, 0), (12, -30), (22, -30), (25, 10), (28, -8), (30, 18), (32, -10), (34, 5), (36, 0)), "right": ((27, 0), (30, 18), (32, -10), (34, 5), (36, 0))}  # a strider's hair: he presses it down on his side, and it flies up when he sits down
for table in (SIDE, CLIMB, NUDGE, GIVE):
    table["wolf"] = table["pig"]  # its back is as high
# a camel lies down for it, and gets up again with him on its back. hips: how high those of its front and its hind legs are; back: how far the body goes back; kneel: 1 the front knees are on the ground and the shins flat; hind: how far its feet go forwards, out and up; flat: how far the legs are up in the body, to lie as in the game
LIE = {
    "hips": ((3, (21, 21)), (6, (20.6, 19.6)), (13, (11, 20.4)), (15, (12.4, 20.4)), (17, (11, 20)), (22, (10, 14)), (28, (1, 1)), (30, (1.8, 2.2)), (32, (1, 1)), (52, (1, 1)), (56, (1, 1.6)), (64, (10.5, 20)), (70, (11, 20.8)), (73, (10.6, 20.6)), (80, (20.8, 17.5)), (85, (20.6, 19.8)), (89, (21, 21))),
    "back": ((4, 0), (28, 5), (52, 5), (64, 1), (80, 0)),
    "kneel": ((4, 0), (12, 1), (70, 1), (79, 0)),
    "hind": ((15, (0, 0, 0)), (22, (3, 1, 0)), (28, (10.2, 6.4, 0)), (54, (10.2, 6.4, 0)), (62, (3, 1, 0)), (68, (0, 0, 0))),
    "flat": ((17, 0), (28, 1), (54, 1), (62, 0)),
    "neck": ((3, (0, 0)), (8, (-8, 12)), (13, (-24, 6)), (17, (-14, 6)), (24, (-16, 10)), (29, (6, 14)), (33, (0, 18)), (46, (0, 10)), (54, (-14, 0)), (62, (0, 0)), (70, (4, 0)), (79, (-26, 0)), (84, (10, 0)), (90, (0, 0))),
    "tail": ((16, 0), (26, 70), (30, 50), (54, 50), (62, 20), (72, 30), (80, 0)),
    "lean": ((50, 2), (58, 20), (63, 80), (69, 20), (73, 30), (80, -65), (86, 20), (90, 2)),
}


def _wave(phase, top):
    """1 at `top` of every turn, -1 half a turn later."""
    return np.cos(2 * np.pi * (phase - top))


def _soft(t):
    return t * t * (3 - 2 * t)


class Course:
    """A smooth way through points: where one is after so many units (at), which way one looks there, and how sharp the bend is, 1 / its radius. It begins and ends straight, so that whatever follows fits on.

    face: which way it begins, in radians. before: the Course that led here; hooves may still stand on it."""

    def __init__(self, here, face, points, before=None):
        spots = np.array([here, *points], float)[:, :2]
        knots = np.r_[0, np.cumsum(np.linalg.norm(np.diff(spots, axis=0), axis=1))]
        if np.diff(knots).min() < 1:
            raise ValueError("two points of the way are in the same place")
        ahead = lambda a: np.array((math.sin(a), math.cos(a)))
        free = np.r_[0, knots[1] / 2, knots[1:-1]]  # a cubic spline with one more knot than points, or it could not begin without a bend
        part = lambda t, power: np.maximum(0, np.subtract.outer(t, free)) ** power
        much = np.linalg.solve(np.vstack((part(knots[1:], 3), part(knots[-1:], 1))), np.vstack((spots[1:] - here - np.outer(knots[1:], ahead(face)), (0, 0))))
        t = np.linspace(0, knots[-1], round(knots[-1] * 4))
        spots, way, more = here + np.outer(t, ahead(face)) + part(t, 3) @ much, ahead(face) + 3 * part(t, 2) @ much, 6 * part(t, 1) @ much
        at, turns = np.r_[0, np.cumsum(np.linalg.norm(np.diff(spots, axis=0), axis=1))], np.unwrap(np.arctan2(*way.T))
        bends = (more[:, 0] * way[:, 1] - way[:, 0] * more[:, 1]) / np.linalg.norm(way, axis=1) ** 3
        self.long, self.sharp, turns = at[-1], abs(bends).max(), turns + face - turns[0]
        fits = before and math.dist(before(before.long)[:2], here) < .01  # not after a cut to another place
        old = (before.rows[before.rows[:, 0] < before.long] - (before.long, 0, 0, 0, 0))[-800:] if fits else [(-999, *(here - 999 * ahead(face)), face, 0)]
        self.rows = np.vstack((old, np.column_stack((at, spots, turns, bends)), (at[-1] + 999, *(spots[-1] + 999 * ahead(turns[-1])), turns[-1], 0)))

    def __call__(self, at):
        """x, y, which way it goes and how sharp the bend is."""
        return [np.interp(at, self.rows[:, 0], v) for v in self.rows[:, 1:].T]


class Legs:
    """How a mob stands: its legs with their joints, and the part they carry."""

    def __init__(self, mob):
        self.kind, self.parts, skin = body_of(mob)
        names = ("right_back_leg", "left_back_leg", "right_front_leg", "left_front_leg")
        names = names if names[0] in self.parts else ("right_leg", "left_leg")
        self.names = names = [n for n in names if (self.parts.get(n, {}).get("bend") or {}).get("axis") == "x"]
        if not names or "right_arm" in self.parts:
            raise ValueError(f"a {self.kind} can't carry anybody: it takes legs that bend forwards and back, and no arms" + (". Use cycle() for a spider" if self.kind == "spider" else ""))
        self.trunk = self.parts[names[0]]["owner"] or next(n for n in ("body", "head") if n in self.parts)
        self.lead = next((n for n in ("neck", "head") if n in self.parts), self.trunk)  # what it nods with; a young chicken has its head in one piece with its body
        self.at = _place(self.parts[self.trunk])[1:]  # forwards, up
        self.legs, self.other, self.turned, self.top = [], set(), set(), {}  # other: whose bend has to be keyed with a minus for that side; turned: whose bend can't go below 0, so the whole leg is turned back to front; top: how far the leg goes up over its joint, how deep the joint is in the body
        block = self.parts[self.trunk]["shapes"][0]
        under = -block["to"][2] if any(block.get("rotation") or ()) else block["from"][1]
        for n in names:
            q = self.parts[n]
            box, bend = q["shapes"][0], q["bend"]
            joint = _place(q)[1:] - (0 if q["owner"] else self.at)
            back = bend.get("invert") or "back" in n and ("direction_min" not in bend or self.kind in ACTION and self.kind != "polar_bear") and self.kind not in QUICK  # a hock; a bear's heel is on the ground, and what bends is its knee
            self.legs.append((n, tuple(joint), *_halves(q), -1 if back else 1, (box["from"][2], box["to"][2])))
            self.top[n] = box["to"][1], joint[1] - under
            if q["owner"] and self.kind != "goat" and abs(abs(aside := q["position"][0]) + box["to"][0] - block["to"][0] - block.get("inflate", 0)) < .001:  # a goat's coat hangs over it, and the side of a chicken's leg is blank
                mob.p.inwards[mob[n].id] = -math.copysign(HAIR * (1 + ("back" in n)), aside)
            if back and not bend.get("invert"):
                (self.turned if "direction_min" in bend else self.other).add(n)
        self.pictures = set()  # what Turned gave the turned ones to wear
        self.apart = False  # whether ride() moves the hind legs away from the front ones
        self.hang = self.parts[names[0]]["owner"] is not None
        self.long = min(u + l for _, _, u, l, _, _ in self.legs)


def _leg(far, high, upper, lower, side, sole):
    """How high the hip is, swing (forwards) and bend of a leg whose hip should be `high` over the ground and whose hoof stands `far` before it. It stands on its lowest edge, and that edge stays where it is while the leg goes over it. sole: from its back edge to its front edge.

    A hoof tips over, so more than one bend fits. Found by the angle of the lower half: it only goes back while the body goes on, and the joint stays out to its own side, so the leg doesn't jump from one answer to another."""
    low, top = -1.5, 1.5
    for _ in range(24):
        a = (low + top) / 2
        edge = min(sole, key=lambda z: z * math.sin(a))
        turn = side * math.acos(max(-1, min(1, (high - lower * math.cos(a) + edge * math.sin(a)) / upper)))
        low, top = (a, top) if upper * math.sin(turn) + lower * math.sin(a) + edge * math.cos(a) - edge < far else (low, a)
    bend = max(0, side * math.degrees(turn - a))
    return (high, math.degrees(turn), bend) if bend else (*_stand(far, 0, upper, lower, side, sole), 0)  # too far for a bent leg


def _reach(far, high, upper, lower, side, sole):
    """The same for the ones with ACTION, whose legs reach further: the upper half also swings over to the other side, so a front leg can push off nearly straight and a hind leg land like that."""
    edge = sole[0] if far > side * math.sqrt(max(0, upper ** 2 - (high - lower) ** 2)) else sole[1]  # flat on the ground it goes over from one edge to the other
    way, shin = math.hypot(far + edge, high), math.hypot(lower, edge)
    if abs(upper - shin) < way < upper + shin:
        turn = math.atan2(far + edge, high) + side * math.acos((upper ** 2 + way ** 2 - shin ** 2) / (2 * upper * way))
        bend = math.pi - math.acos((upper ** 2 + shin ** 2 - way ** 2) / (2 * upper * shin)) + side * math.atan2(edge, lower)
        if bend > 0:
            return high, math.degrees(turn), math.degrees(bend)
    return *_stand(far, 0, upper, lower, side, sole), 0


def _fold(far, high, upper, lower, side, sole):
    """Swing and bend for the same place, as the QUICK ones go: found from the distance between hip and hoof, so the knee folds further than in _leg() and may jump from one answer to another."""
    def reach(lift, on):
        way, down = far + on, high - lift
        d = min(max(math.hypot(way, down), abs(upper - lower) + .3), upper + lower - .01)
        a = math.acos(max(-1, min(1, (upper ** 2 + d ** 2 - lower ** 2) / (2 * upper * d))))
        bend = math.pi - math.acos(max(-1, min(1, (upper ** 2 + lower ** 2 - d ** 2) / (2 * upper * lower))))
        swing = math.atan2(way, down) + side * a
        edge = min(sole, key=lambda z: z * math.sin(swing - side * bend))
        return swing, bend, -edge * math.sin(swing - side * bend), edge * (1 - math.cos(swing - side * bend))
    on = 0
    for _ in range(3):
        low, top = min(0, *sole), max(abs(z) for z in sole)
        for _ in range(12):  # the more a leg bends, the more its hoof tips over: halve the range until both fit
            lift = (low + top) / 2
            low, top = (lift, top) if reach(lift, on)[2] > lift else (low, lift)
        swing, bend, _, on = reach(lift, on)
    return math.degrees(swing), math.degrees(bend)


def _stand(far, bend, upper, lower, side, sole):
    """How high the hip is over the ground, and the swing, when a leg with this bend stands with its hoof `far` before the hip, on its lowest edge as in _leg()."""
    b, rows = side * math.radians(bend), []
    for z in sole:
        on, down = z * math.cos(b) - lower * math.sin(b), upper + lower * math.cos(b) + z * math.sin(b)  # this edge, seen from the hip, if the upper half hangs straight down
        long = math.hypot(on, down)
        turn = math.asin(max(-1, min(1, (far + z) / long)))
        rows.append((long * math.cos(turn), math.degrees(turn - math.atan2(on, down))))
    return max(rows)


def _tall(angles, upper, lower, sole):
    """How high the hip is over the lowest edge of the hoof."""
    a, b = np.radians(angles)
    return upper * math.cos(a) + lower * math.cos(b) - min(z * math.sin(b) for z in sole)


def _tuck(turn, sole, top, deep):
    """How far a leg that is turned this much against the body has to go up into it, or the edge of its upper end comes out below and leaves a gap."""
    return max(0, max(-z * math.sin(turn) for z in sole) - top * math.cos(turn) - deep)


def _upright(aside, below, up, inwards, roll):
    """The keys of a leg that stays upright and where it is while the body rolls."""
    r = math.radians(roll)
    return dict(pos_x=aside * (math.cos(r) - 1) + (below + up) * math.sin(r) + inwards * math.cos(r), pos_z=(below + up) * math.cos(r) - aside * math.sin(r) - below - inwards * math.sin(r), rot_y=-roll)


def _gait(mob, gait, rock=False):
    """How this mob goes in this gait: the row of GAITS, and the units and frames of a stride."""
    mob.legs, g = getattr(mob, "legs", None) or Legs(mob), GAITS[gait]
    g = {**g, "swing": gait, "tip": (0, 0), "reach": .5, "slide": (0, 0), "roll": (0, 0), **({**PATH[gait], "ahead": .5} if mob.legs.kind in QUICK else {})}
    if stiff := STIFF.get(mob.legs.kind):
        return {**g, "down": .5, "ahead": .5, "feet": GAITS["trot"]["feet"]}, *stiff[gait]
    if mob.legs.kind == "camel":
        g = {**g, **CAMEL[gait], "feet": (0, .5, .08, .58), "swing": "walk" if gait == "walk" else "trot"}
    if mob.legs.kind in ACTION:
        (hop, *when), (tip, at), much = PATH[gait]["hop"], PATH[gait]["tip"], ACTION[mob.legs.kind]
        g = {**g, "hop": (hop * much[0], *when), "tip": (tip * much[1], at), "low": much[2] * (gait == "gallop"), **GIVES[gait], **OWN.get((mob.legs.kind, gait), {})}
    if mob.legs.kind == "polar_bear" and gait in BEAR:
        return {**g, **BEAR[gait]}, BEAR[gait]["stride"], BEAR[gait]["frames"]
    if rock and mob.legs.kind not in BENDS:
        g = {**g, **GIVES[gait], "swing": "rock", "slide": (3, 3), "low": 0, **ROCK[gait], **OWN.get((mob.legs.kind, gait, "rock"), {})}
    k = mob.legs.long / 11 * STEP.get(mob.legs.kind, 1)
    return g, g["stride"] * k, g["frames"] * math.sqrt(k)


def pace(mob, gait="gallop", stiff=False):
    """How many units a frame the mob goes in this gait. stiff: as in ride()."""
    _, stride, frames = _gait(mob, gait, stiff == "rock")
    kind = mob.legs.kind
    if stiff not in (False, True, "rock") or stiff == "rock" and kind not in GAME or stiff is True and kind not in (*GAME, *STIFF):
        raise ValueError(f"no stiff={stiff!r} for a {kind}: True is for {', '.join((*GAME, *STIFF))}, 'rock' for {', '.join(GAME)}")
    if stiff is True and kind in GAME:
        return GAME[kind][list(GAITS).index(gait)]
    return stride / frames * mob.last.get("SCA_Z", 1)


def ride(mob, frame, to, gait="gallop", start=True, stop=True, on=None, volume=.3, stiff=False, _ends=None):
    """The mob goes in a straight line from where it is to the point `to`. Returns the frame when it is there.

    to=[(300, 0), (420, 160), (300, 320)]: on one smooth way through these points. It begins the way the mob looks, and it begins and ends without a bend, so that any other ride fits on. The mob leans into the bend, and its hooves still stand where they land; with stiff=True it only turns, as in the game. Too sharp a bend for the gait is an error that says what it needs.
    start=False: it is on the move already, for a shot that begins in the middle of a ride. stop=False: it doesn't slow down at the end, for a cut or for the next ride(), which then goes on from there in any gait.
    on="grass": the sound of its steps, Minecraft's own ("stone", "wood", "gravel", "sand", "snow"), or of the mob itself, as "mob/horse/soft" or "mob/camel/step". Turn it (rot_z) before it sets off.
    stiff=True: straight legs as in Minecraft itself, at the game's own speed: pace(mob, gait, True). They swing out after it has stopped, and the frame it returns is after that. stiff="rock": straight legs under a body that rocks, at the usual speed. Ravager, strider and hoglin are always stiff.
    """
    if gait not in GAITS:
        raise ValueError(f"no gait {gait!r}; there are {', '.join(GAITS)}")
    g, stride, frames = _gait(mob, gait, stiff == "rock")
    legs, big, rest = mob.legs, mob.last.get("SCA_Z", 1), 0
    units, bends = pace(mob, gait, stiff), (0, 0) if stiff == "rock" else BENDS.get(legs.kind)
    game = stiff is True and legs.kind in GAME
    if game:  # it gets going and stops at once, and its legs swing out after that
        stride, frames, rest = units / big * 5, 5, (24 if legs.kind == "camel" else 12) * stop
    mob.comes = gait, stiff
    if legs.kind == "ravager" or stiff and (legs.kind in ("camel", "llama", "cow", "goat", "wolf") or legs.kind == "horse" and legs.long < 10):  # a foal. Straight legs of one side swing through each other, and in one plane both would flicker there: the hind ones a hair further in, in the whole film, so that nothing jumps
        legs.apart = True
        for n in legs.names[:2]:
            mob.p.inwards.setdefault(mob[n].id, -math.copysign(HAIR, legs.parts[n]["position"][0]))
    rock, level = stiff == "rock" and legs.kind not in BENDS, stiff is True
    stiff, quick = legs.kind in STIFF, legs.kind in QUICK and not rock
    real, acts = not (stiff or quick), legs.kind in ACTION or rock
    if len(legs.names) == 2:  # a hop with each step
        g = {**g, "feet": (0, .5), "hop": (g["hop"][0], 2, g["down"] / 2 + .25 * (not rock)), "tip": (1.5, .3) if not rock else (4, .3)}
    downs = np.broadcast_to(g["down"], len(legs.legs)).tolist()

    def tops(name, at=None):
        """As in legs.top, at a phase or anywhere in a steady ride: a body that rolls goes up on one side."""
        (top, deep), part = legs.top[name], legs.parts[name]
        aside = abs(part["position"][0]) + part["shapes"][0]["to"][0] * rock
        return top, deep - aside * abs(math.sin(math.radians(g["roll"][0] if at is None or not rock else float(np.interp(at, phase, roll)))))
    here, was, course = np.array((mob.last.get("POS_X", 0), mob.last.get("POS_Y", 0)), float), getattr(mob, "going", None), None
    was = was if was and was["frame"] == frame and was["speed"] else None
    if np.ndim(to) == 2:
        course = Course(here, math.radians(mob.last.get("ROT_Z", 0)), to, was and was.get("course"))
        to = here + (0, course.long)  # as far on a straight line
    way = np.array(to, float)[:2] - here
    far = np.linalg.norm(way) / big
    if far < 1:
        raise ValueError(f"{mob.d['name']} is there already")
    top = stride / frames  # units a frame
    if course:  # it can't whirl round, and a hoof far before or behind its middle may not stand so aslant to it that the legs spread or cross
        reach = 0 if game else max(abs(legs.at[0] + q[1][0]) + stride * down * max(on, 1 - on) for q, down in zip(legs.legs, downs) for on in (g["ahead" if q[4] < 0 else "reach"],))
        least = max(10 * top, 2.5 * reach) * big
        if course.sharp * least > 1:
            raise ValueError(f"{mob.d['name']} needs a radius of at least {least:.0f} units for this {gait}; the sharpest bend here has {1 / course.sharp:.0f}")
    came = was and was.get("rock") and not rock  # out of a rocking ride: its legs come down out of the body, and only then bend
    if was and legs.kind in QUICK and not game and rock != was.get("rock", False):  # their usual steps are counted in another way: from how high it stands, and how high a foot is instead of how far through the air
        t = math.radians(was["sway"]) * legs.hang
        hip = {name: legs.at[1] + was["high"] + joint[1] * math.cos(t) - joint[0] * math.sin(t) for name, joint, *_ in legs.legs}
        ups = was.get("lifted") or {name: up for name, (*_, up) in was["hooves"].items()}
        airs = {name: hip[name] + ups[name] * math.cos(t) - _tall(was["hooves"][name][2], *leg[:2], leg[3]) for name, _, *leg in legs.legs}
        was = {**was, "hips": np.array([[hip[name]] for name in legs.names[::2]] if rock else [[was["high"]]]), "lifted": ups,
               "hooves": {name: (place, airs[name] * (airs[name] >= .05) if not rock else .5 * (through > 0), a, ups[name]) for name, (place, through, a, _) in was["hooves"].items()}}
    v0 = was["speed"] if was else 0 if start else top
    n_in, n_out = round(frames * 1.3) if abs(v0 - top) > .1 * top else 0, round(frames * 1.6) if stop else 0
    ways = n_in * (v0 + top) / 2 + n_out * top / 2
    if far < ways:
        raise ValueError(f"{mob.d['name']} needs at least {ways * big:.0f} units for this {gait}; it has {far * big:.0f}")
    n = n_in + n_out + max(1, round((far - ways) / top))
    t = np.arange(n) + .5
    speed = np.where(t < n_in, v0 + (top - v0) * _soft(np.clip(t / max(n_in, 1), 0, 1)), top) * (1 - _soft(np.clip((t - n + n_out) / max(n_out, 1), 0, 1)))
    speed = np.r_[speed * (far / speed.sum()), np.zeros(rest)]
    n += rest
    x = np.r_[0, np.cumsum(speed)]  # where it is at each frame
    strong = np.sqrt(np.clip(np.r_[speed[0] if v0 else 0, (speed[1:] + speed[:-1]) / 2, 0 if stop else speed[-1]] / top, 0, 1.4))  # small steps when it is slow
    phase = np.r_[0, np.cumsum((strong[1:] + strong[:-1]) / 2)] / frames

    if was and (real or "leap" in was):  # it goes on at the moment of the stride that fits its legs best
        def off(start):
            left = 0
            for (name, joint, _, _, side, _), first, down in zip(legs.legs, g["feet"], downs):
                place, through, *_ = was["hooves"][name]
                through = through if real or not through else .3  # a QUICK one gives how high it is
                a = first - (1 - through) * (1 - down) if through else first + down * (g["ahead" if side < 0 else "reach"]) - (place - legs.at[0] - joint[0]) / stride
                left += (1 - math.cos(2 * math.pi * (start - a)))
            return left
        phase += min(np.arange(0, 1, .05), key=off)
    if _ends is not None:  # jump() begins at this moment of a stride: they all get a little longer or shorter
        phase = phase[0] + (phase - phase[0]) * (_ends + round(phase[-1] - _ends) - phase[0]) / (phase[-1] - phase[0])

    def spot(at):
        """Where it is at a phase; before the start and after the end it went on like that, or stood."""
        before, after = (at - phase[0]) * (0 if v0 == 0 else stride), max(0, at - phase[-1]) * (0 if stop else stride)
        return before if at < phase[0] else x[-1] + after if at > phase[-1] else float(np.interp(at, phase, x))

    ground = was["ground"] if was else mob.last.get("POS_Z", 0)
    face = math.degrees(math.atan2(way[0], way[1]))
    last = mob.last.get("ROT_Z", face)
    face = last + (face - last + 180) % 360 - 180
    if abs(face - last) > 100 and not course:
        raise ValueError(f"{mob.d['name']} looks the other way: turn it first, rot_z={face % 360:.0f}")
    spots, faces = here + np.outer(x, way / np.linalg.norm(way)) * big, np.full(n + 1, face)
    if course:
        spots, faces = np.stack(course(x * big)[:2], 1), np.degrees(course(x * big)[2])
    elif old := getattr(mob, "going", {}).get("course"):  # straight on, but some hooves may still stand beside the bend
        course = Course(here, math.radians(face), [to], was and old)
    if game:
        end = _as_in_game(mob, frame, spots, speed * big, v0 * big, was, stop, faces, ground, on, volume, course)
        _tell(mob, frame=frame, end=end)
        return end
    # Where it stands still, all legs are straight. A hoof tips over, so between a straight leg and one with a bent hock the body has to be a little higher than on either: there the bend itself goes to 0, and the body as high as the legs then need it
    slow, loose, rise, steps, hooves, keyed = np.minimum(strong, 1), np.ones(n + 1), np.zeros(n + 1), {}, {}, []
    if v0 == 0:
        loose = np.minimum(loose, np.arange(n + 1) / n_in / .45)
    if stop:
        loose = np.minimum(loose, np.arange(n + 1)[::-1] / n_out / .45)
    loose = _soft(loose)
    for (name, joint, _, _, side, _), first, down in zip(legs.legs, g["feet"], downs):
        rest = legs.at[0] + joint[0]
        stands = []  # from phase, to phase, where
        for c in range(-2, math.ceil(phase[-1]) + 3):
            a, b = c + first, c + first + down
            stands.append([a, b, spot(a + (b - a) * (g["ahead" if side < 0 else "reach"])) + rest])
        now = was["hooves"][name] if was else (rest, 0)  # where the hoof is, how far through the air, and the angles of its leg
        if v0 == 0 or was:
            stands = [s for s in stands if s[0] > phase[0] + (.6 * (1 - now[1]) * (1 - down) if now[1] and real else .12)]
            stands.insert(0, [-1, phase[0] if now[1] else max(phase[0], stands[0][0] - 1 + down), now[0]])
        if was and real:  # it is still faster than this gait: no leg is left far behind, and no hock reaches far ahead
            for s in stands:
                come, gone = np.interp((s[2] - rest - (.35 if side < 0 else .6) * legs.long, s[2] - rest + .6 * legs.long), x, phase)
                s[:2] = max(s[0], come) if s[0] > phase[0] else s[0], min(s[1], gone)
        if stop:
            stands = [s for s in stands if s[0] < phase[-1] - .1]
            stands[-1][1] = math.inf
            if stands[-1][2] < x[-1] + rest - (.02 if stiff else .25) * legs.long:  # one more step, or it halts with a leg far behind
                stands[-1][1] = min(phase[-1] - .2, stands[-1][0] + down)
                stands.append([phase[-1], math.inf, 0])
            stands[-1][2] = x[-1] + rest  # straight below the hip
        steps[name] = stands, now

    def step(name, f):
        """Where a leg is in its steps at a phase: the number of the stand, and how much of the time in the air after it is over; None while it stands."""
        stands, now = steps[name]
        j = max(j for j, s in enumerate(stands) if s[0] <= f)
        return j, (f - stands[j][1]) / (stands[j + 1][0] - stands[j][1]) if f > stands[j][1] or j == 0 and now[1] else None

    sway, roll = (strong * g[k][0] * _wave(phase, g[k][1]) for k in ("tip", "roll"))
    if was:  # goes over from the gait before
        mix = _soft(np.clip(np.arange(n + 1) / max(n_in, 6), 0, 1))
        sway, roll = was["sway"] + (sway - was["sway"]) * mix, was["roll"] + (roll - was["roll"]) * mix
    ready = mix if was and "lifted" in was else np.ones(n + 1)  # out of a stiff ride the knees only begin to bend
    if stiff:
        high, tip = np.full(n + 1, -legs.long, float), sway  # the lowest hoof carries it
    elif quick:
        k, out = legs.long / 11, math.asin(min(.62, g["down"] * stride / 2 / legs.long))  # out: how far a leg swings while it stands; the body comes down so much that it still reaches the ground
        drop = max(0, legs.long * (1 - math.cos(out)) - min(max(map(abs, q[-1])) for q in legs.legs) * math.sin(out)) + g["hop"][0] * k * .5 + .1 * k
        high, tip = strong * g["hop"][0] * k * _wave(phase * g["hop"][1], g["hop"][2] * g["hop"][1]) - slow * drop, sway
        if was:
            high = was["hips"][0] + (high - was["hips"][0]) * mix
        hips = high[None]
    else:
        # how high the hips are over the ground, of the hind legs and of the front legs; the body tips with them. Where the knee points forwards a leg stands straight and carries the body over its hoof; a hock gives way, and with ACTION every leg
        ends = [[q for q in legs.legs if (q[1][0] > 0) == front] for front in (False, True)] if legs.hang else [legs.legs]
        base, slide = [], np.outer(g["slide"], np.ones(n + 1))
        if was:
            slide = was["slide"] + (slide - was["slide"]) * mix
        if acts and "hops" not in g:
            def path(joint, phase, much=1):
                """Where a hip is when the body goes up and down and tips: forwards, up, and how far it tips."""
                t, often = np.radians(much * g["tip"][0] * _wave(phase, g["tip"][1])) * legs.hang, g["hop"][1]
                return joint[0] * np.cos(t) + joint[1] * np.sin(t), legs.at[1] + joint[1] * np.cos(t) - joint[0] * np.sin(t) + much * g["hop"][0] * legs.long / 11 * _wave(phase * often, g["hop"][2] * often), t
            low = []  # how far that is higher than a straight leg reaches, for as long as its hoof stands: so much lower the whole body goes
            for (name, joint, *leg), first in zip(legs.legs, g["feet"]):
                for u in np.linspace(0, 1, 9):
                    fore, up, t = path(joint, first + g["down"] * u)
                    high, swing = _stand(stride * g["down"] * (g["ahead" if leg[2] < 0 else "reach"] - u) + joint[0] - fore, 0, *leg)
                    low.append(up - high + _tuck(math.radians(swing) + t, leg[3], *tops(name)))
        for e, ((name, joint, upper, lower, side, sole), *_) in enumerate(ends):
            if "hops" in g:
                begins, lasts, up = g["hops"][e]
                base.append(legs.long - slow * g["low"] + strong * up * np.sin(np.pi * np.minimum(1, (phase - begins) % 1 / lasts)))
                continue
            if acts:
                base.append(path(joint, phase, strong)[1] - slow * (max(low) + g["low"]))
                continue
            (part, *hop), long = g["hind"], upper + lower
            if side > 0:
                part, hop = _stand(stride * g["down"] / 2, 0, upper, lower, side, sole)[0] / long, g["hop"] if e else hop
                part = min(part, (1 + part) / 2)  # broad feet
            base.append(long * (1 - slow * (1 - part) + strong * hop[0] * _wave(phase * hop[1], hop[2] * hop[1])))
        hips = base = was["hips"] + (base - was["hips"]) * mix if was else np.array(base)

        def tipped():
            if not legs.hang:
                return 0 * sway
            (_, a, *_), (_, b, *_) = ends[0][0], ends[1][0]
            across, down = b[0] - a[0], a[1] - b[1]
            return np.degrees(np.arcsin((hips[0] - hips[1]) / math.hypot(across, down)) - math.atan2(down, across))

        def away(joint, place, at, t):
            """How far a hoof is before the hip at a phase, with the body tipped by t."""
            return place - spot(at) - legs.at[0] - (joint[0] * math.cos(t) + joint[1] * math.sin(t) if legs.hang else joint[0])

        if acts:  # in a halt, or from one gait to the next, a hoof may stand further away than in a steady ride: then the body goes down a little more, but not where it comes to rest, or it jumps up in the last frame
            tip, over = tipped(), np.zeros(n + 1)
            for name, joint, *leg in legs.legs:
                for i, f in enumerate(phase):
                    j, u = step(name, f)
                    if u is None:
                        t = math.radians(tip[i])
                        high, swing = _stand(away(joint, steps[name][0][j][2], f, t), 0, *leg)
                        over[i] = max(over[i], base[int(joint[0] > 0), i] - high * (1 - .04 * (1 - slow[i]) * loose[i] ** 2) + _tuck(math.radians(swing) + t, leg[3], *tops(name, f)))
            for much in (np.max, np.mean):
                over = much(np.lib.stride_tricks.sliding_window_view(np.pad(over, 3, "edge"), 7), 1)
            if rock or was and "leap" in was:  # and not at once
                over = over * np.minimum(1, np.arange(n + 1) / 4 + (not (was or start))) * np.minimum(1, np.arange(n + 1)[::-1] / 4 + (not stop))
            hips = base = base - over

        def left(name, side, at):
            """How far a leg is still bent that comes out of a ride with knees."""
            (upper, lower) = was["hooves"][name][2] if was else (0, 0)
            return max(0, side * (upper - lower)) * (1 - float(np.interp(at, phase, mix))) if was else 0

        @functools.cache  # the same for every frame of a step, until the body changes
        def stand(leg, e, place, at):
            """How high the hip is, and the angles of both halves of a leg that stands there at that phase."""
            name, joint, *more = leg
            t, hip, free = (float(np.interp(at, phase, v)) for v in (np.radians(tip), base[e] + (hips[e] - base[e]) * loose, loose))
            if more[2] > 0 and not acts:
                free = 0
            far = away(joint, place, at, t)
            if bends:
                def bent(bend):
                    """How far up its hip is in the body and how it swings when it stands there with that bend, and whether that leaves a gap."""
                    up = 0
                    for _ in range(4):
                        high, swing = _stand(far - up * math.sin(t), bend, *more)
                        up = (high - hip) / math.cos(t)
                    return up, swing, _tuck(math.radians(swing) + t, more[3], *tops(name, at)) > up
                low, bend = 0, left(name, more[2], at) if rock else free * bends[0] * min(1, max(0, far / legs.long / .45))  # only where it reaches forwards
                while bent(bend)[2] and bend - low > .1:
                    half = (low + bend) / 2
                    low, bend = (low, half) if bent(half)[2] else (half, bend)
                up, swing, _ = bent(bend)
                return hip, np.array((swing, swing - more[2] * bend)), up
            def put(up):
                """The leg when its hip is that much further up in the body."""
                there = far - up * math.sin(t)
                high, swing, bend = (_reach if acts else _leg)(there, hip + up * math.cos(t), *more) if free else (0, 0, 0)
                if free < 1:
                    bend *= free
                    high, swing = _stand(there, bend, *more)
                return high - up * math.cos(t), swing, bend
            up, top = 0 if acts or not came else was["hooves"][name][3] * (1 - float(np.interp(at, phase, mix))), tops(name, at)
            if deep := free * float(np.interp(at, phase, slide[e])) * (more[0] + more[1]):
                up = deep * (1 - math.exp(-max(0, _stand(far, 0, *more)[0] - hip) / deep))
            if acts and _tuck(math.radians(put(up)[1]) + t, more[3], *top) > up:
                low, up = up, _tuck(math.pi / 2, more[3], *top)
                for _ in range(12):  # the higher the hip, the less the leg is turned: halve the range until both fit
                    half = (low + up) / 2
                    low, up = (half, up) if _tuck(math.radians(put(half)[1]) + t, more[3], *top) > half else (low, half)
            high, swing, bend = put(up)
            return high, np.array((swing, swing - more[2] * bend)), up

        def tuck(leg, angles, i, up=0):
            return max(up, _tuck(math.radians(angles[0] + tip[i]), leg[-1], *tops(leg[0], phase[i])) * (ready[i] if rock else 1)) if acts else up

        def pose(leg, e, i):
            """The same for any leg in a frame, and how far through the air it is."""
            name, joint, upper, lower, side, sole = leg
            (stands, now), (j, u) = steps[name], step(name, phase[i])
            if u is None:
                need, angles, up = stand(leg, e, stands[j][2], phase[i])
                return need, angles, 0, up
            begins, broad = now[1] if j == 0 else 0, sole[1] - sole[0] >= lower  # begins: it was in the air already
            through, path = begins + (1 - begins) * u, np.array(SWING[g["swing"]][side > 0]).T
            much = min(1, max(.6, strong[i])) * (.6 if side > 0 and joint[0] < 0 or broad else 1)
            even = np.linspace(0, 1, path.shape[1])
            at = lambda u: much * np.array([np.interp(u, even, half) for half in path])
            lifts, high = now[2:] if begins else stand(leg, e, stands[j][2], stands[j][1])[1:]
            lands, deep = stand(leg, e, stands[j + 1][2], stands[j + 1][0])[1:]
            off, on, flat = _soft(max(0, 1 - 1.5 * u)), _soft(max(0, 1.5 * u - .5)), math.cos(math.radians(tip[i]))
            angles, high = at(through) + (lifts - at(begins)) * off + (lands - at(1)) * on, high * (1 - u) + deep * u if came and begins else high * off + deep * on
            if acts:
                angles[1] = max(angles) if side < 0 else min(angles)  # no knee bends the other way
            # it may not drag its hoof over the ground: then the hock goes further back, or a front leg folds further and later lifts its knee, or, with the broad foot of a pig, the knee comes up while the foot hangs down
            up, down, less = (-60, 0, 0) if side < 0 else (60, 0, 1) if broad else (60 * _soft(through), 60 * _soft(through) - 60, 0)
            if acts and side < 0 and angles[0] > 0:  # with its upper half forwards already that would make it longer first
                part = min(1, angles[0] / 20)
                up, down = -60 * (1 - part), 40 * part
            lift = ready[i] * g["lift"] * legs.long * (math.sin(math.pi * through) if side < 0 else .4 * math.sin(math.pi * through) ** .5)
            for d in () if bends else np.linspace(0, 1, 31):
                clear = angles + d * np.array((up, down - less * angles[1]))
                if _tall(clear, upper, lower, sole) + lift < hips[e, i] + tuck(leg, clear, i, high) * flat + .01 + .03 * legs.long * (1 - slow[i] * ready[i]):  # at a slow step the body may rise a little instead, or the hoof snaps
                    break
            if bends:  # neither: it only slides up as far as it has to
                half = min(max(0, side * (angles[0] - angles[1])), left(name, side, phase[i]) if rock else bends[1]) / 2 * side
                clear = np.array((angles.mean() + half, angles.mean() - half))
                high = max(high, (_tall(clear, upper, lower, sole) + lift - hips[e, i]) / flat)
            straight = (1 - loose[i]) * (1 - math.sin(math.pi * through ** .8)) * (clear[0] - clear[1]) / 2
            clear = clear + (-straight, straight)
            high = tuck(leg, clear, i, high)
            return _tall(clear, upper, lower, sole) - high * flat + lift * min(1, 2 * loose[i]) - .01, clear, through, high

        for _ in range(3):  # how far the body tips depends on how high the legs carry it, and the other way round
            tip, need = tipped(), base.copy()
            stand.cache_clear()
            for e, those in enumerate(ends):
                for leg in those:
                    need[e] = np.maximum(need[e], [pose(leg, e, i)[0] for i in range(n + 1)])
            hips = need.copy()
            hips[:, 1:-1] = np.maximum(need[:, 1:-1], (need[:, 2:] + 6 * need[:, 1:-1] + need[:, :-2]) / 8)
            if not stop and not acts:
                hips[:, -1] = np.maximum(need[:, -1], need[:, -3:].mean(1))
        tip = tipped() if legs.hang else sway
        stand.cache_clear()
        c, s = np.cos(np.radians(tip)), np.sin(np.radians(tip))
        high = hips[0] - legs.at[1] - (ends[0][0][1][1] * c - ends[0][0][1][0] * s if legs.hang else ends[0][0][1][1])
    for leg in legs.legs:
        name, joint, upper, lower, side, sole = leg
        stands, now = steps[name]
        e = 0 if stiff or not legs.hang else int(joint[0] > 0)
        for i, f in enumerate(phase):
            j, u = step(name, f)
            place = stands[j][2]
            if u is not None and not real:
                place += (stands[j + 1][2] - place) * (u - math.sin(2 * math.pi * u) / (2 * math.pi))
            if stiff:
                turn = math.asin(max(-1, min(1, (place - x[i] - legs.at[0] - joint[0]) / (upper + lower))))
                high[i] = max(high[i], (upper + lower) * (math.cos(turn) - 1) + max(sole) * abs(math.sin(turn)))
                angles, through = np.degrees((turn, turn)), float(u is not None)
            elif quick:
                arc = math.sin(math.pi * u ** .8) if u is not None else 0
                up = g["lift"]["back" in name] * stride / PATH[gait]["stride"] * min(1, max(.35, strong[i])) * arc + (now[1] * (1 - u) ** 2 if j == 0 and now[1] else 0)
                t = math.radians(tip[i]) * legs.hang
                far = place - x[i] - legs.at[0] - joint[0] * math.cos(t) - joint[1] * math.sin(t)
                hip = legs.at[1] + high[i] + joint[1] * math.cos(t) - joint[0] * math.sin(t)
                swing, bend = _fold(far, hip - up, upper, lower, side, sole)
                if loose[i] < 1:
                    bend *= loose[i] + (1 - loose[i]) * arc  # one that is on its way has to come off the ground
                    need, swing = _stand(far, bend, upper, lower, side, sole)
                    rise[i] = max(rise[i], need + up * loose[i] - hip)
                angles, through = np.array((swing, swing - side * bend)), up * (up >= .05)  # through: here how high
                if ready[i] < 1:
                    angles = np.array(now[2]) * (1 - ready[i]) + angles * ready[i]
                    rise[i] = max(rise[i], _tall(angles, upper, lower, sole) - hip - was["lifted"][name] * (1 - ready[i]))
            else:
                need, angles, through, up = pose(leg, e, i)
                rise[i] = max(rise[i], need - hips[e, i])
            bend, swing = max(0, side * (angles[0] - angles[1])), angles[0] + (tip[i] if legs.hang else 0)
            ease = "linear" if i < n else "instant"
            inwards = (-.3 if rock else -.1) * float(loose[i] if acts else 1 - mix[i]) * math.copysign(1, legs.parts[name]["position"][0]) if legs.hang and (acts or came) else 0  # a cow's leg is flush with its body, and both faces would flicker; further if the body leans against it
            more = {"pos_x": inwards, "pos_z": float(up)} if real and (acts or came) else {}
            if was and "lifted" in was and not (real and acts):  # its legs were lifted
                up = was["lifted"][name] * (1 - float(mix[i])) if came else up
                more = {**({"pos_x": inwards} if came else {}), "pos_z": was["lifted"][name] * (1 - float(mix[i]))}
            if legs.hang and roll.any():  # the body rolls, but its legs stay upright and where they are
                more = _upright(legs.parts[name]["position"][0], joint[1], up, inwards * bool(rock or came), roll[i])
            if name in legs.turned:  # but not where it stands still and straight, or rocks: from there on its keys are as usual
                still = i == 0 and v0 == 0 or i == n and stop
                more["rot_z"], swing = (0, swing) if still or rock and not bend else (180, -swing)
                ease = "instant" if still or i == n - 1 and (stop or rock) or rock and bend else ease  # turned at once
            turn = float(-swing)
            if "rot_y" in more and (rock or came):  # upright also while it swings
                turn, more["rot_y"], more["rot_z"] = _angles(_turn(0, more["rot_y"], 0) @ _turn(turn, 0, more.get("rot_z", 0)))
            keyed.append((leg, i, ease, angles, (1 - _soft(u or 0)) * (j == 0), dict(rot_x=turn, bend_angle_x=float(-bend if name in legs.other else bend), **more)))
        hooves[name] = place - x[-1], through, angles, up if real else 0
        if on:
            for a, _, _ in stands:
                if 0 < a < phase[-1] - .02:  # not the last little step, all four at once
                    beat = frame + float(np.interp(a, phase, np.arange(n + 1)))
                    mob.p.sound(f"minecraft:{on if '/' in on else 'step/' + on}{round(a * 8) % 4 + 1}", round(beat), volume)
    high = high + rise
    if rock:
        _tell(mob, frame=frame, end=frame + n)
    elif real:
        def through(name, f):
            """How much of its time in the air is over, with what the ride before had of it."""
            j, u = step(name, f)
            begins = steps[name][1][1] * (j == 0)
            return 0 if u is None else begins + (1 - begins) * u
        old = {name: [(angles[0], angles[0] - side * abs(row["bend_angle_x"]), row.get("pos_z", 0), row.get("rot_z") == 180, through(name, phase[i])) for (of, *_, side, _), i, _, angles, _, row in keyed if of == name] for name in legs.names}
        _tell(mob, frame=frame, phase=phase, strong=strong, x=x, tip=tip, high=high, old=old, steps=steps, gait=gait, soon=n_in, was=bool(was), start=v0 == 0, stop=stop)
    body, look, lean = high, None, None
    if course:
        fast = top * big * strong ** 2 * (not level)
        lean = _lean(fast, course(x * big)[3], 12 if legs.kind == "goat" else 20)  # as real horses; a goat's long coat would hang into the ground
        look = 25 * np.tanh(np.degrees(course(x * big + 12 * big + 8 * fast)[2] - course(x * big)[2]) / 25) * np.minimum(1, strong) * (not level)  # to where it is a third of a second later
        body = _beside(mob, course, keyed, x, spots, faces, lean, tip, roll, high, start and not was, stop)
        mob.looks = getattr(mob, "looks", {}) | {frame + i: float(v) for i, v in enumerate(look)}
    for (name, *_), i, ease, *_, row in keyed:
        mob[name].key(frame + i, ease, **row)
    for i in range(n + 1):
        ease = "linear" if i < n else "instant"
        hop = {"pos_z": float(body[i])}  # legs that don't hang on the body only go up and down with the whole mob
        mob.key(frame + i, ease, pos_x=float(spots[i, 0]), pos_y=float(spots[i, 1]), rot_z=float(faces[i]), **({} if legs.hang else {"pos_z": ground + hop["pos_z"] * big}), **({"rot_y": -float(lean[i])} if course else {}))
        mob[legs.trunk].key(frame + i, ease, rot_x=float(tip[i]), **(hop if legs.hang else {}), **({"rot_y": float(roll[i])} if roll.any() else {}))
    _follow(mob, legs, frame, g, phase, strong, tip, was, look, lean)
    mob.going = dict(frame=frame + n, speed=0 if stop else float(speed[-1]), ground=ground, sway=float(sway[-1]), roll=float(roll[-1]), hips=None if stiff else hips[:, -1:], slide=slide[:, -1:] if real and (legs.kind in ACTION or not rock) else np.zeros((2, 1)), hooves=hooves, high=float(high[-1]), rock=rock, course=course)
    mob.strides = getattr(mob, "strides", {}) | {frame + i: (gait, float(phase[i]), float(min(1, strong[i]))) for i in range(n + 1)}
    return frame + n


def _joints(mob):
    """Its legs with one more joint, or None for one that has none, or was made with joints=2."""
    from .joints import LONG, Joints  # here, because joints needs this file
    mob.legs = getattr(mob, "legs", None) or Legs(mob)
    if mob.leg_joints != 2 and mob.legs.kind in LONG and mob.legs.long == sum(LONG[mob.legs.kind]["front"]):
        mob.joints = getattr(mob, "joints", None) or Joints(mob)
        return mob.joints


def _tell(mob, **how):
    """Legs with one more joint need to know every ride; without a phase it is one on the mob's own legs. And legs that are turned need another picture."""
    if joints := _joints(mob):
        joints.rides.append(how)
    if mob.legs.turned and not any(isinstance(w, Turned) and w.mob is mob for w in mob.p.worn):
        Turned(mob)


def _spline(marks, t):
    """A smooth line through marks: when, what, how much it changes a frame there."""
    at, v, d = np.array(marks, float).T
    i = np.clip(np.searchsorted(at, t, "right") - 1, 0, len(at) - 2)
    long = at[i + 1] - at[i]
    u = np.clip((t - at[i]) / long, 0, 1)
    return float(v[i] * (1 + 2 * u) * (1 - u) ** 2 + v[i + 1] * u ** 2 * (3 - 2 * u) + long * u * (1 - u) * (d[i] * (1 - u) - d[i + 1] * u))


def _front(mob, frame):
    """Spots all over the head and neck of a mob, forwards and up from the joint they turn on, and spots all over its body, from its middle: as they are in that frame."""
    from .wear import _up, places
    legs, lead = mob.legs, mob.legs.lead
    (where, size), head, body = places(mob, frame + 1), [], []
    face = where[None][0][frame]
    for name, part in legs.parts.items():
        owner = name
        while owner not in (None, lead, legs.trunk):
            owner = legs.parts[owner]["owner"]
        if owner == name or owner == lead:
            (turn, at), middle = (v[frame] for v in where[name]), where[owner][1][frame]
            for s in part.get("shapes", ()):
                spots = np.array([_rest(s) @ (0, z, y) + _up(s.get("position") or (0, 0, 0)) for y in np.linspace(s["from"][1], s["to"][1], 5) for z in np.linspace(s["from"][2], s["to"][2], 5)])
                (head if owner == lead != legs.trunk else body).extend(((at - middle) / size[frame] + spots @ turn.T) @ face[:, 1:])
    return np.array(head), np.array(body)


def _leap(mob, flies, chin=0):
    """A jump out of the ride that the mob comes from, in units of its own size: `flies` frames from t0, when the last hoof leaves the ground, to t1, when the first one is down again. chin: how many degrees it lifts its head more than usual.

    Gives t0, t1 and n, the frames of it all; and for each of these frames body: how far it tips, how high it is; turns: of its head or neck, and its tail; legs: the angles of both halves, how far up in the body; spots: knees and hooves, forwards and up. steps: when hooves come down; hooves: as ride() leaves them; stands: from when to when each stands, and where; through: how much of its time in the air is over, for every frame."""
    legs, was, (gait, stiff) = mob.legs, mob.going, mob.comes
    rock, lump, v, long = stiff == "rock" and legs.kind not in BENDS, legs.kind in STIFF, was["speed"], legs.long
    g, _, frames = _gait(mob, gait, rock)
    quick, straight, acts = legs.kind in QUICK and not rock, rock or lump or legs.kind in BENDS, legs.kind in ACTION or rock
    four, now = len(legs.legs) == 4, g["feet"][-2] + .02
    downs = np.broadcast_to(g["down"], len(legs.legs)).tolist()
    push, give = (float(np.clip(much * long / v, least, 6)) for much, least in ((1.1, 2.6), (1, 2.4)))  # how long a hind leg pushes, and how long a front leg carries it when it comes down

    # When each hoof is on the ground, in frames: the front legs take one more step, both hind legs land under the body just when these leave, and push off together. My own choice, not measured
    second = min(.6 * push, (g["feet"][-1] - now) % 1 * frames)
    leaves = second + .9 * push  # the last front hoof
    t0 = leaves + 1 + push if four else .6 * push + .35 * frames + push
    t1, aside = t0 + flies, float(np.clip(.5 * give, 1, 2.5))
    under, ahead = .36 * push, .6 * give
    if lump:  # it lands on two legs, across, as it goes on
        n, ahead = math.ceil(t1 + frames / 2), frames / 4
        down = {"right_front_leg": [n, 999], "left_front_leg": [t1, n], "right_back_leg": [t1 + 1, n], "left_back_leg": [n, 999], "right_leg": [t1, n], "left_leg": [n, 999]}
    else:
        n = math.ceil(t1 + (aside + 1.5 * give + .5 if four else 1 + .6 * give))
        down = {"right_front_leg": [t1, t1 + give], "left_front_leg": [t1 + aside, t1 + aside + give], "right_back_leg": [t1 + aside + .75 * give, 999], "left_back_leg": [t1 + aside + give + .5, 999], "right_leg": [t1, 999], "left_leg": [t1 + 1, 999]}
    off = {"right_front_leg": [0, .9 * push], "left_front_leg": [second, leaves], "right_back_leg": [leaves + .4, t0 - .4], "left_back_leg": [leaves + 1, t0], "right_leg": [t0 - push, t0], "left_leg": [t0 - push - .5, t0 - .4]}

    def turned(joint, tip):
        """Where a joint is, seen from the middle of the body, when that is tipped: forwards, up."""
        c, s = math.cos(math.radians(tip)), math.sin(math.radians(tip))
        return joint[0] * c + joint[1] * s, joint[1] * c - joint[0] * s

    def tuck(leg, swing, tip):
        return _tuck(math.radians(swing + tip), leg[5], *legs.top[leg[0]]) if acts or straight and not lump else 0

    def carried(leg, far, tip):
        """How high the body is when that leg stands straight."""
        high, swing = _stand(far, 0, *leg[2:])
        return high - tuck(leg, swing, tip) - legs.at[1] - turned(leg[1], tip)[1]
    # the middle of the body: down to push off, up while the front leaves the ground, on a parabola, and down again into the legs
    big = mob.last.get("SCA_Z", 1)
    falls = GRAVITY / big  # a small mob falls as fast as a big one
    rise = falls * flies / 2
    dive = min(14 if lump else 26, .8 * math.degrees(math.atan2(rise, v)))  # it looks where it flies
    pushes, lands = (legs.legs[1], legs.legs[3 if lump else 2]) if four else (legs.legs[0], legs.legs[0])
    low, high0, high1 = 2 if lump else .24 * long, carried(pushes, (under - push) * v, -dive * legs.hang), carried(lands, ahead * v, dive * legs.hang)
    rise += (high1 - high0) / flies
    ks = [(o.last.get(k, 0), o.d["keyframes"].get(str(was["frame"] - 1), o.last).get(k, 0)) for o, k in ((mob[legs.trunk], "ROT_X"), (mob[legs.trunk], "POS_Z") if legs.hang else (mob, "POS_Z"))]
    slope = [ks[0][0] - ks[0][1], (ks[1][0] - ks[1][1]) / (1 if legs.hang else big)]
    tips = [(0, ks[0][0], slope[0]), (t0 - push, -.25 * dive, 0), (t0, -dive, 2 * dive / flies), (t1, dive, 2 * dive / flies), (t1 + aside + .8 * give, -.2 * dive, 0), (n, 0, 0)]
    end = 0 if lump else .6 * was["high"]
    highs = [(0, was["high"], slope[1]), (t0 - push, -low, 0), (t0, high0, rise), (t1, high1, rise - falls * flies), ((t1 + n) / 2 if lump else t1 + aside + .9 * give, min(-low / 4, end), 0), (n, end, 0)]
    if lump:
        highs[-1] = n, max(carried(leg, (ahead - (n - t1)) * v if n - down[leg[0]][0] else ahead * v, 0) for leg in legs.legs), 0

    def body(t):
        return _spline(tips, t), high0 + rise * (t - t0) - falls / 2 * (t - t0) ** 2 if t0 < t < t1 else _spline(highs, t)

    def hip(leg, t):
        """Where the hip of a leg is, forwards and up, and how far the body is tipped there."""
        tip, high = body(t)
        fore, up = turned(leg[1], tip * legs.hang)
        return v * t + legs.at[0] + fore, legs.at[1] + high + up, tip * legs.hang

    def stand(leg, t, place, lift=0):
        """The angles of a leg whose hoof is at that place, and how far it is up in the body."""
        (_, _, *leg_), (x, z, tip), up = leg, hip(leg, t), 0
        c, s = math.cos(math.radians(tip)), math.sin(math.radians(tip))
        for _ in range(6):
            high, swing, bend = (*_stand(place - x - up * s, 0, *leg_), 0) if straight else _reach(place - x - up * s, z - lift + up * c, *leg_)
            if not straight and not bend and high > z - lift + up * c:  # nearly straight, on another edge of its hoof
                high, swing, bend = _leg(place - x - up * s, z - lift + up * c, *leg_)
            up = max((high - z + lift) / c if not bend else 0, 0 if straight else (.7 * legs.long - z) / c if quick else tuck(leg, swing, tip))
        return np.array((swing, swing - leg_[2] * bend)), up
    out = dict(t0=t0, t1=t1, n=n, body=np.array([body(t) for t in range(n + 1)]), legs={}, spots=[], steps=[], hooves={}, turns={}, stands={}, through={})
    tip, when, fades = out["body"][:, 0], np.interp(range(n + 1), (0, t0, t1, n), range(4)), 1 - _soft(np.minimum(1, np.arange(n + 1) / 5))
    out["when"], lead = when, legs.lead
    for part, marks, much, against in ((lead, "neck", 1 if legs.kind == "horse" else .5, g["held"][1] if "held" in g else .3 if lead == "neck" else .8), ("tail", "tail", 1, 0)):
        if part in mob.parts and part != legs.trunk:
            turn = much * _curve(FOLLOW[marks], when) - against * tip - chin * _curve(FOLLOW["chin"], when) * (part == lead)
            out["turns"][part] = turn + (mob[part].last.get("ROT_X", 0) - turn[0]) * fades
    for leg, first, long_ in zip(legs.legs, g["feet"], downs):
        name, joint, upper, lower, side, sole = leg
        (place, through, angles, slid), front = was["hooves"][name], "front" in name
        x, z, tip = hip(leg, 0)
        c, s = np.cos(np.radians(angles)), np.sin(np.radians(angles))
        lifted = max(0, z + slid * math.cos(math.radians(tip)) - _tall(angles, upper, lower, sole)) if through else 0
        stands = [[-1, 0, x - slid * math.sin(math.radians(tip)) + upper * s[0] + lower * s[1]]] if through else [[-1, off[name][1] if front else max(.5, min((first + long_ - now) % 1 * frames, off[name][0] - max(3, .3 * frames))), place]]
        for (on, until), before in ((off[name], .4 * push if front else under), (down[name], ahead if front or lump or not four else .45 * give)):
            if through or not front or on > t0:
                stands.append([on, until, hip(leg, on)[0] + before * v])
                out["steps"].append(on)
        if stands[-1][1] < 999:
            stands.append([stands[-1][1] + (1 - long_) * frames, 999, 0])
            stands[-1][2] = v * stands[-1][0] + legs.at[0] + joint[0] + ahead * v
        over = LEAP[("lump " if lump else "stiff " if straight else "") + ("front" if front else "hind" if side < 0 or straight else "short")]
        rows, airs = out["legs"].setdefault(name, []), out["through"].setdefault(name, [])
        until = max(n, stands[-1][0] + long_ * frames)  # the next ride says when it leaves; without one it goes on like this
        out["stands"][name] = [*stands[:-1], [stands[-1][0], until, stands[-1][2]], [until + (1 - long_) * frames, 999, v * (until + (1 - long_) * frames) + legs.at[0] + joint[0] + ahead * v]]
        for t in range(n + 1):
            x, z, tip = hip(leg, t)
            c, s = math.cos(math.radians(tip)), math.sin(math.radians(tip))
            j = max(j for j, (on, *_) in enumerate(stands) if on <= t)
            _, left, place = stands[j]
            u = max(0, t - left) / (stands[j + 1][0] - left) if t > left else 0
            if not u:
                a, up = stand(leg, t, place)
            else:
                flight, begins = stands[j + 1][0] > t1 - .01 and left < t1, through if j == 0 else 0
                if (quick or lump) and not flight:
                    a, up = stand(leg, t, place + (stands[j + 1][2] - place) * (u - math.sin(2 * math.pi * u) / (2 * math.pi)), lifted * (j == 0) * (1 - u) ** 2 + (.3 * long * math.sin(math.pi * u ** .8) if quick else 0))
                else:  # as in ride()
                    path, (b, most) = np.array(over if flight else SWING[g["swing"]][side > 0]).T, stand(leg, *stands[j + 1][::2])
                    (a, up), air = (np.array(angles), slid) if begins else stand(leg, left, place), lambda u: np.array([np.interp(u, np.linspace(0, 1, 9), half) for half in path])
                    much = 3 if flight else 1.5  # how soon it is out of the pose before and how late in the next one
                    off_, on_ = _soft(max(0, 1 - much * u)), _soft(max(0, 1 - much * (1 - u)))
                    a = air(begins + (1 - begins) * u) + (a - air(begins)) * off_ + (b - air(1)) * on_
                    up = up * off_ + most * on_ + (.5 if rock else .35 if legs.kind in BENDS else 0) * long * _soft(min(1, 3 * u, 3 - 3 * u)) * flight
                    if legs.kind in BENDS:
                        a = a.mean() + min(max(0, side * (a[0] - a[1])), BENDS[legs.kind][1]) / 2 * side * np.array((1, -1))
                    for _ in range(40):  # it doesn't drag over the ground
                        up = max(up, tuck(leg, a[0], tip))
                        if _tall(a, upper, lower, sole) - up * c + (.05 if quick else g["lift"]) * long * math.sin(math.pi * u) < z:
                            break
                        a, up = (a, up + .2) if straight or quick else (a + side * np.array((2, -2)), up)
            if t == 0:
                start = (0, 0) if through else (angles - a, slid - up)
                a, up = (np.array(angles), slid) if through else (a, up)
            a, up = a + start[0] * (1 - _soft(min(1, t / 4))), up + start[1] * (1 - _soft(min(1, t / 4)))  # out of what it did before
            up = max(up, (_tall(a, upper, lower, sole) - z) / c)
            rows.append((a, up))
            airs.append(through * (j == 0) + (1 - through * (j == 0)) * u if t > left else 0)
            (ca, cb), (sa, sb) = np.cos(np.radians(a)), np.sin(np.radians(a))
            knee = np.array((x + up * s + upper * sa, z + up * c - upper * ca))
            hoof = knee + (lower * sb, -lower * cb)
            out["spots"].extend((knee, *(hoof + (edge * cb, edge * sb) for edge in sole)))
        height = max(0, hoof[1] + min(edge * sb for edge in sole))
        out["hooves"][name] = float((hoof[0] if u else place) - v * n), 0 if not u else height * (height >= .05) if quick else float(u), tuple(a.tolist()), float(up)
    return out


def jump(mob, frame, over, high=16, deep=4, on=None, volume=.3):
    """The mob goes on from where it is and jumps over what stands at the point `over`, in the middle of its jump. Returns the frame when it has landed and goes on; where that is, the next ride() finds out by itself.

    end = ride(horse, 12, (100, 0), "gallop", stop=False)
    end = jump(horse, end, (300, 0))            # over the fence there
    end = ride(horse, end, (500, 0), "gallop")

    high, deep: what it gets over, in units. As it is, a fence; a whole block has deep=16. It jumps as high as it needs to for that, at the speed it has. It goes straight on, in the gait and the way (stiff) of the ride before, and that has to be a trot or a gallop with stop=False. on, volume: as in ride(); it lands louder, and a horse has the game's own sounds for it.
    """
    name, was, big = mob.d["name"], getattr(mob, "going", None), mob.last.get("SCA_Z", 1)
    if not was or was["frame"] != frame or not was["speed"] or mob.comes[0] == "walk":
        raise ValueError(f"{name} jumps out of a trot or a gallop: first ride(..., stop=False), then jump() at the frame which that gives")
    legs, (gait, stiff), face = mob.legs, mob.comes, math.radians(mob.last.get("ROT_Z", 0))
    here, way = np.array((mob.last["POS_X"], mob.last["POS_Y"])), np.array((math.sin(face), math.cos(face)))
    ahead, aside = way @ (np.array(over, float)[:2] - here), abs(way[::-1] * (1, -1) @ (np.array(over, float)[:2] - here))
    if ahead <= 0 or aside > 8:
        raise ValueError(f"{name} jumps straight on, and ({over[0]:g}, {over[1]:g}) is {f'{aside:.0f} units beside its way' if ahead > 0 else 'behind it'}: turn it to there with the ride before")
    g, stride, _ = _gait(mob, gait, stiff == "rock")
    game, v = stiff is True and legs.kind in GAME, was["speed"]

    lead, joints, (head, body) = legs.lead, [q[1] for q in legs.legs], _front(mob, frame)
    held, tipped = (math.radians(mob[part].last.get("ROT_X", 0)) for part in (lead, legs.trunk))

    def highest(flies, chin=0):
        """How high something may be so that the legs get over it in so many frames, and head and body too, and how far before it the jump begins."""
        if game:
            t = np.linspace(0, flies, 4 * flies + 1)
            tip, turn, up, middle = 0 * t, 0 * t + held, FALLS / big / 2 * t * (flies - t), v * flies / 2
            reach = math.radians({"horse": 45.8, "camel": 22.5}.get(legs.kind, 80.2) * min(1, .3 * v))  # a leg may be anywhere in its swing
            spots = [(legs.at[0] + fore + legs.long * math.sin(a), up + legs.long * (1 - math.cos(a))) for fore, _ in joints for a in np.linspace(-reach, reach, 21)]
        else:
            leap = _leap(mob, flies, chin)
            t = np.linspace(0, leap["n"], 4 * leap["n"] + 1)
            fine = lambda row: np.interp(t, range(leap["n"] + 1), row)
            tip, up, middle = np.radians(fine(leap["body"][:, 0])), fine(leap["body"][:, 1]), v * (leap["t0"] + leap["t1"]) / 2
            turn = np.radians(fine(leap["turns"][lead])) if lead in leap["turns"] else 0 * t
            rows = np.reshape(leap["spots"], (len(legs.legs), leap["n"] + 1, 3, 2)).transpose(0, 2, 3, 1).reshape(-1, 2, leap["n"] + 1)
            spots = [(fine(x) - v * t, fine(z)) for x, z in rows]

        def least(spots):
            return big * min((z[abs(x + v * t - middle) < deep / big / 2 + 1].min(initial=999) for x, z in spots), default=999) - .5

        def spun(spots, a):
            return [(y * np.cos(a) + z * np.sin(a), z * np.cos(a) - y * np.sin(a)) for y, z in spots]
        trunk, ((fore, above),) = [(legs.at[0] + y, legs.at[1] + up + z) for y, z in spun(body, tip - tipped)], spun([_place(legs.parts[lead])[1:]], tip * legs.hang)
        return least(spots), least(trunk + [(legs.at[0] + fore + y, legs.at[1] + up + above + z) for y, z in spun(head, tip + turn - tipped - held)]), middle
    longest, chins = 23 if game else 30, (0,) if game else range(0, 61, 10)
    if (most := min(highest(longest, chins[-1])[:2])) < high:
        raise ValueError(f"{name} gets over {max(0, int(most))} units at the most in this {gait}, if that is {deep} deep; this is {high}")
    flies, chin = next((n, up) for n in range(12, longest + 1) if highest(n)[0] >= high for up in chins if min(highest(n, up)[:2]) >= high)
    middle = highest(flies, chin)[2]
    before = middle + (v if game else stride)
    if ahead < before * big:
        raise ValueError(f"{name} needs at least {before * big:.0f} units to what it jumps over in this {gait}; it has {ahead:.0f}")
    steps = [f"minecraft:{on if '/' in on else 'step/' + on}{k + 1}" for k in range(2)] if on else ()
    begins = ride(mob, frame, here + way * (ahead - middle * big), gait, stop=False, on=on, volume=volume, stiff=stiff, _ends=None if game else g["feet"][-2] + .02)
    if game:  # as in the game: the legs go on, and the whole mob goes up and down
        end = ride(mob, begins, here + way * (ahead + middle * big), gait, stop=False, stiff=True)
        for f in range(begins, end + 1):
            mob.d["keyframes"][str(f)]["POS_Z"] = was["ground"] + FALLS / 2 * (f - begins) * (end - f)
        leap = dict(t0=0, t1=end - begins, steps=[end - begins])
    else:
        mob.going["speed"] = v = way @ (np.array(over, float)[:2] - (mob.last["POS_X"], mob.last["POS_Y"])) / big / middle * v
        leap = _leap(mob, flies, chin)
        end = begins + leap["n"]
        _key_leap(mob, begins, leap, way)
    for k, t in enumerate(sorted(leap["steps"]) if on else ()):
        mob.p.sound(steps[k % 2], round(begins + t), min(1, volume * (2.5 if t == leap["t1"] and legs.kind != "horse" else 1)))
    if on and legs.kind == "horse":
        for what, t in (("jump", leap["t0"]), ("land", leap["t1"])):
            mob.p.sound(f"minecraft:mob/horse/{what}", round(begins + t), min(1, volume * 2))
    return end


def _key_leap(mob, frame, leap, way):
    """Key what _leap() worked out, from where the mob is, with neck, tail and wings, and leave what the next ride() and Rider want to know."""
    legs, was, big, n, rock = mob.legs, mob.going, mob.last.get("SCA_Z", 1), leap["n"], mob.comes[1] == "rock" and mob.legs.kind not in BENDS
    here, (tip, high), when = np.array((mob.last["POS_X"], mob.last["POS_Y"])), np.transpose(leap["body"]), leap["when"]
    roll, tracks = was["roll"] * (1 - _soft(np.minimum(1, np.arange(n + 1) / 5))), {part: dict(rot_x=turn) for part, turn in leap["turns"].items()}
    for side, m in (("right", -1), ("left", 1)):
        if f"{side}_wing" in mob.parts:  # beats as in the game, a little more than twice a tenth of a second
            tracks[f"{side}_wing"] = dict(rot_y=m * 57 * (1 + np.sin(1.5 * np.arange(n + 1))) * np.interp(when, (.9, 1.1, 2, 2.5), (0, 1, 1, 0)))
    for i in range(n + 1):
        ease, (x, y) = "linear" if i < n else "instant", here + way * was["speed"] * i * big
        mob.key(frame + i, ease, pos_x=x, pos_y=y, **({} if legs.hang else {"pos_z": was["ground"] + high[i] * big}))
        mob[legs.trunk].key(frame + i, ease, rot_x=tip[i], **({"pos_z": high[i]} if legs.hang else {}), **({"rot_y": roll[i]} if was["roll"] else {}))
        for name, joint, _, _, side, _ in legs.legs:
            angles, up = leap["legs"][name][i]
            bend, swing, turned, aside = max(0, side * (angles[0] - angles[1])), angles[0] + tip[i] * legs.hang, name in legs.turned and not rock, legs.parts[name]["position"][0]
            turn = (swing if turned else -swing, 0, 180 * turned)
            more = {"pos_z": up}
            if legs.hang:
                more = _upright(aside, joint[1], up, (-.3 if rock else -.1 if legs.kind in ACTION else 0) * math.copysign(1, aside), roll[i])
                turn = _angles(_turn(0, more["rot_y"], 0) @ _turn(-swing, 0, 0)) if roll[i] else turn
            mob[name].key(frame + i, ease, **{**more, **dict(zip(("rot_x", "rot_y", "rot_z"), turn)), "bend_angle_x": -bend if name in legs.other else bend})
        for part, track in tracks.items():
            mob[part].key(frame + i, ease, **{k: v[i] for k, v in track.items()})
    hips = [[0.]] if legs.kind in QUICK and not rock else [[legs.at[1] + next(q[1][1] for q in legs.legs if (q[1][0] > 0) == front)] for front in ((False, True) if legs.hang else (False,))]
    if rock:
        _tell(mob, frame=frame, end=frame + n)
    else:
        gait, frames = mob.comes[0], _gait(mob, mob.comes[0])[2]
        phase, turned = np.arange(n + 1) / frames, legs.turned
        old = {name: [(*angles, up, name in turned, through) for (angles, up), through in zip(rows, leap["through"][name])] for name, rows in leap["legs"].items()}
        steps = {name: ([(a / frames, b / frames, at) for a, b, at in rows], was["hooves"][name]) for name, rows in leap["stands"].items()}
        _tell(mob, frame=frame, phase=phase, strong=np.ones(n + 1), x=was["speed"] * np.arange(n + 1), tip=tip * legs.hang, high=high, old=old, steps=steps, gait=gait, soon=0, was=True, start=False, stop=False, lands=leap["t1"] / frames)
    mob.going = {**was, "frame": frame + n, "sway": 0., "roll": 0., "hips": np.array(hips) + high[-1], "slide": np.zeros((2, 1)), "hooves": leap["hooves"], "high": high[-1], "course": None, "leap": True}
    mob.strides |= {frame + i: ("jump", when[i], 1.) for i in range(n + 1)}


def _lean(speed, bend, most):
    """How far a mob leans into a bend, in degrees: so far that it doesn't fall over, 16 units are 1 m and 24 frames 1 s, but eased into the most it can."""
    lean = np.degrees(np.arctan((1.5 * speed) ** 2 * 16 * bend / 9.81))
    lean, n = lean / (1 + (lean / most) ** 4) ** .25, len(lean)
    return np.array([lean[i - k:i + k + 1].mean() for i in range(n) for k in (min(9, i, n - 1 - i),)])


def _beside(mob, course, rows, x, spots, faces, lean, tip, roll, high, start, stop):
    """The last step of a ride in a bend, whose legs were worked out for a straight line: each hoof goes to the place beside the way that is as far along it. The knee stays as it is; the whole leg turns, and goes up into the body on the inside. Where a leg on the outside would come out of the body, that goes down. Changes the keys in rows, and returns how high the body is."""
    legs, big, low = mob.legs, mob.last.get("SCA_Z", 1), np.zeros(len(x))
    for done in (False, True):
        for (name, _, upper, lower, _, sole), i, _, angles, old, row in rows:
            part, (a, b), (top, deep) = legs.parts[name], np.radians(angles), legs.top[name]
            wide, own = part["shapes"][0]["to"][0], [row.get(k, 0) for k in ("rot_x", "rot_y", "rot_z")]
            body, hangs = (_turn(tip[i], roll[i], 0), (0, *legs.at)) if legs.hang else (np.eye(3), (0, 0, 0))
            hip = hangs + body @ (_place(part) + (row.get("pos_x", 0), 0, row.get("pos_z", 0))) + (0, 0, high[i])
            foot = hip[1:] + upper * np.array((math.sin(a), -math.cos(a))) + lower * np.array((math.sin(b), -math.cos(b)))  # the middle of the hoof on a straight line
            edge = min(sole, key=lambda z: z * math.sin(b))
            foot += edge * np.array((math.cos(b) - 1, math.sin(b)))
            along = (x[i] + foot[0]) * big
            *spot, face, _ = course(along)
            if along > 0 and old:  # it came down there before the mob knew of this bend
                spot, face = spot + old * (spots[0] + along * _turn(0, 0, faces[0])[:2, 1] - spot), face + old * (math.radians(faces[0]) - face)
            out, ahead = _turn(0, -lean[i], faces[i]), _turn(0, 0, math.degrees(face))
            raised = (0, 0, 0 if legs.hang else high[i] - low[i])  # there the whole mob goes up and down, not its body
            lifted = np.clip(foot[1] / (upper + lower), 0, 1)  # the higher a hoof is in the air, the more it leans with the body
            there = (1 - lifted) * (np.array((*(spot - spots[i]) / big, foot[1])) + ahead[:, 0] * hip[0]) + lifted * out @ (hip[0], *foot) - raised
            hip = hip - (0, 0, low[i]) - raised
            across, above, up, rise, inwards = out.T @ ahead[:, 0], out[2], body[:, 2], 0, 0
            outer, given = math.copysign(1, part["position"][0]), row.get("pos_x", 0)
            room = min((s["to"][0] for s in legs.parts[legs.trunk]["shapes"] if s["to"][0] > outer * part["position"][0] + wide - .01), default=-9) - outer * part["position"][0] - wide  # between the side of the leg and that of the body
            knee = a - b
            for _ in range(3):  # a leg that leans stands on the side of its hoof, so its middle is higher
                fits = []
                for z in sole:  # on which edge it stands, as in _stand()
                    on, down = z * math.cos(knee) - lower * math.sin(knee), upper + lower * math.cos(knee) + z * math.sin(knee)
                    long, line = math.hypot(on, down), out.T @ (there + (0, 0, rise) + ahead[:, 1] * z) - hip + body[:, 0] * outer * inwards
                    more = line @ up + math.sqrt(max(0, long ** 2 - line @ line + (line @ up) ** 2))
                    line = (line - more * up) / long
                    side = across - (across @ line) / min(-.2, above @ line) * above  # over the ground it goes straight across, so the hoof doesn't turn while it stands
                    side = side - side @ line * line  # nothing is left of that but for a leg folded up to the hip
                    side = side / np.linalg.norm(side)
                    front = np.cross(side, line)
                    turn = np.column_stack((side, on * line + down * front, on * front - down * line)) @ np.diag((1, 1 / long, 1 / long))
                    toes = above @ turn @ (0, math.cos(knee), -math.sin(knee))
                    fits.append((z * toes <= min(v * toes for v in sole) + 1e-6, z == edge, more, turn))  # if it can, on the same as on a straight line
                *_, more, turn = max(fits, key=lambda v: v[:3])
                rise, over, aslant = wide * abs(turn[:, 0] @ above), row.get("pos_z", 0) + more, turn[:, 0] @ up * outer
                if room > -.01:  # what is in the body may not come out at its side
                    inwards = max(0, max((over + deep) * aslant, -top * aslant) + .1 * min(1, max(0, over)) - room + given * outer)
            if not done:
                rel = body.T @ turn
                gap = wide * abs(rel[2, 0]) + max(-z * rel[2, 1] for z in sole) - top * rel[2, 2] - deep  # how far up it has to be, or its upper end comes out of the body
                low[i] = max(low[i], min(row.get("pos_z", 0), gap) - over)
                continue
            turns = _angles(body.T @ turn @ _turn(math.degrees(a), 0, 0) @ body @ _turn(*own))
            row |= dict(zip(("rot_x", "rot_y", "rot_z"), min((v + 360 * np.round((own - v) / 360) for v in (np.array(turns), np.array((180 - turns[0], turns[1] + 180, turns[2] + 180)))), key=lambda v: np.linalg.norm(v - own)).tolist()), pos_x=float(given - outer * inwards), pos_z=float(over))
        if not done:
            for much in (np.max, np.mean):
                low = much(np.lib.stride_tricks.sliding_window_view(np.pad(low, 3, "edge"), 7), 1)
            i = np.arange(len(x))
            low = low * np.minimum(1, i / 4 + (not start)) * np.minimum(1, i[::-1] / 4 + (not stop))
    return high - low


def _follow(mob, legs, frame, g, phase, strong, tip, was, look=None, lean=None):
    """Neck, head and tail swing along."""
    out, nod, often, when = g["neck"]
    lead = legs.lead
    values = {}
    if lead != legs.trunk:
        much = 1 if legs.kind == "horse" else .35
        values[lead] = dict(rot_x=strong * (out + nod * _wave(phase * often, when * often)) * much - tip * (.3 if lead == "neck" else .8))
        if "held" in g:
            values[lead] = dict(rot_x=-g["held"][1] * tip, pos_z=np.minimum(strong, 1) * g["held"][0])
    if look is not None and lead == "neck" and "head" in mob.parts:  # a ravager's neck would push its broad head into a leg
        values["head"] = dict(rot_x=0 * phase)
    if "tail" in mob.parts:
        up, wag = g["tail"]
        values["tail"] = dict(rot_x=strong * (up + wag * _wave(phase, .6)), bend_angle_x=strong * (wag * 1.6 * _wave(phase, .85)), **({"rot_z": 0 * phase} if was and "game" in was else {}), **({"rot_y": 0 * phase} if was and mob["tail"].last.get("ROT_Y") else {}))
    for part, turns in () if look is None else (("head" if "head" in values else lead, [_turn(0, 0, v) for v in look]), ("tail", [_turn(0, -v, 0) for v in lean])):  # into the bend, before the body gets there, and out of it
        if part in values:
            rest = _rest(legs.parts[part])
            values[part] |= dict(zip(("rot_x", "rot_y", "rot_z"), np.transpose([_aim(legs.parts[part], turn @ rest @ _turn(v, 0, 0)) for turn, v in zip(turns, values[part]["rot_x"])])))
    for part, tracks in values.items():
        before = dict(mob[part].last) if was else {}
        for i in range(len(phase)):
            mix = min(1, i / 8) if was else 1
            mob[part].key(frame + i, "linear" if i < len(phase) - 1 else "instant", **{k: float(before.get(k.upper(), 0) * (1 - mix) + v[i] * mix) for k, v in tracks.items()})


def _curve(marks, t):
    """The game's curve through its keys (Catmull-Rom). Before the first and after the last one nothing moves."""
    at, v = np.array(marks, float).T
    i = np.clip(np.searchsorted(at, t, "right") - 1, 0, len(at) - 2)
    u = np.clip((t - at[i]) / (at[i + 1] - at[i]), 0, 1)
    a, b, c, d = (v[np.clip(i + k, 0, len(v) - 1)] for k in (-1, 0, 1, 2))
    return b + u / 2 * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * b - a - 3 * c + d)))


def _as_in_game(mob, frame, spots, speed, v0, was, stop, faces, ground, on, volume, course):
    """Key a ride as Minecraft does it, from where the mob is in every frame and how fast it goes: the legs swing as sticks, right hind with left front, and slide over the ground; the body stays level."""
    legs, n, big, camel = mob.legs, len(speed), mob.last.get("SCA_Z", 1), mob.legs.kind == "camel"
    full, soon, beat = (.45, .17, 1 / 18) if camel else (.3, .347, .5552 / (2 * math.pi))  # how the swing goes with the speed, how soon it follows, strides a frame
    hind, front = (-28.6, -45.8) if legs.kind == "horse" else (80.2, 80.2)

    def leg(name, at, much):
        """How far back a leg swings, and how far it is lifted."""
        if camel:
            side, end, _ = name.split("_")
            return [_curve(marks, (at + (side == "left") / 2) % 1) * np.minimum(1, 2.5 * much) for marks in PACING[end]]
        return (front if "front" in name else hind) * (1 if name in ("right_back_leg", "left_front_leg", "right_leg") else -1) * much * _wave(at, 0), 0 * at

    if was and "game" in was:
        much, at = was["game"]
    else:
        much, at = min(1, full * v0), 0
        if was:  # at the moment of a stride that fits its legs best
            at = min(np.arange(0, 1, .05), key=lambda at: sum((leg(name, at, much)[0] + a[0]) ** 2 for name, (_, _, a, _) in was["hooves"].items()))
    much, at = [much], [at]
    for v in speed:
        much.append(much[-1] + soon * (min(1, full * v) - much[-1]))
        at.append(at[-1] + beat * much[-1])
    much, at = np.array(much), np.array(at, float)
    if stop:
        much[-1] = 0
    mix = _soft(np.minimum(1, np.arange(n + 1) / 8)) if was and "game" not in was else np.ones(n + 1)  # out of a ride with knees
    before = lambda part, k: float(mob[part].last.get(k, 0)) * (1 - mix)
    tip, roll = before(legs.trunk, "ROT_X"), before(legs.trunk, "ROT_Y")
    high = before(legs.trunk, "POS_Z") if legs.hang else (mob.last.get("POS_Z", 0) - ground) / big * (1 - mix)
    strong = np.minimum(1, 2.5 * much)
    if camel:
        roll = roll + mix * strong * _curve(PACING["body"], at % 1)
    hooves, lifted, top = {}, {}, max(min(1, full * GAME[legs.kind][-1]), much.max())
    for name, joint, upper, lower, side, sole in legs.legs:
        back, lift = leg(name, at, much)
        angles = -np.outer(mix * back, (1, 1)) + (np.outer(1 - mix, was["hooves"][name][2]) if was else 0)
        if was:  # its knees straighten, but no leg turns faster than it swings in the game at a gallop
            angles[0], most = was["hooves"][name][2], abs(np.diff(leg(name, np.arange(60) * beat * top, top)[0])).max()
            for i in range(n):
                angles[i + 1] = angles[i] + np.clip(angles[i + 1] - angles[i], -most, most)
        bent = np.nonzero(abs(angles[:, 0] - angles[:, 1]) > 1e-6)[0].max(initial=-1)  # the last frame with a bent knee
        aside, up, turn = (before(name, k) for k in ("POS_X", "POS_Z", "ROT_Y"))
        for i in range(n + 1):
            t = math.radians(tip[i]) * legs.hang
            hip = legs.at[1] + high[i] + joint[1] * math.cos(t) - joint[0] * math.sin(t)
            up[i] = max(up[i] + mix[i] * lift[i], (_tall(angles[i], upper, lower, sole) - hip) / math.cos(t))  # up into the body, or the edge of its hoof goes into the ground
            bend, swing, turned = max(0, side * (angles[i, 0] - angles[i, 1])), angles[i, 0] + (tip[i] if legs.hang else 0), name in legs.turned and i <= bent
            mob[name].key(frame + i, "linear" if i < n and not (turned and i == bent) else "instant", rot_x=float(swing if turned else -swing), rot_y=float(turn[i]), rot_z=180 if turned else 0, bend_angle_x=float(-bend if name in legs.other else bend), pos_x=float(aside[i]), pos_z=float(up[i]))
        (a, b), most = angles[-1], 22.5 if camel else abs(front if "front" in name else hind)
        place = legs.at[0] + joint[0] + upper * math.sin(math.radians(a)) + lower * math.sin(math.radians(b))
        air = legs.long * (1 - math.cos(math.radians(a))) if legs.kind in QUICK else .33 + .27 * a / most  # the next ride takes it for a leg in the air, with time enough to come down
        hooves[name], lifted[name] = (place, air * (air >= .05), (float(a), float(b)), float(up[-1]) if legs.kind in ACTION else 0), float(up[-1])
    wave, lead = _wave(at, 0), legs.lead
    wag = strong * _curve(PACING["tail"], at % 1) * camel
    tracks = {"tail": dict(rot_x=43 * much if legs.kind == "horse" else 15.94 * strong * camel, rot_z=-80.2 * much * wave if legs.kind == "wolf" else 8.42 * wag, bend_angle_x=0 * at)}
    if lead != legs.trunk:
        tracks[lead] = dict(rot_x=8.6 * much * _wave(1.2008 * at, 0) * (much > .2) if legs.kind == "horse" else 2.5 * strong * _wave(2 * at, 0) * camel, pos_z=0 * at)
    for part, track in tracks.items():
        if part in mob.parts:
            now = {k: before(part, k.upper()) + mix * v for k, v in track.items()}
            if legs.kind in ("wolf", "camel") and part == "tail":  # lifted, then to the sides, as the game turns a part: a wolf's around the vertical, to its left while its right hind leg is back; a camel's hangs and swings
                tail, swing = legs.parts[part], before(part, "ROT_Y") - 20.94 * mix * wag
                now |= dict(zip(("rot_x", "rot_y", "rot_z"), np.transpose([_aim(tail, _turn(0, y, 0) @ _turn(0, 0, z) @ _rest(tail) @ _turn(x, 0, 0)) for x, y, z in zip(now["rot_x"], swing, now["rot_z"])])))
            for i in range(n + 1):
                mob[part].key(frame + i, "linear" if i < n else "instant", **{k: float(v[i]) for k, v in now.items()})
    for i in range(n + 1):
        ease = "linear" if i < n else "instant"
        mob.key(frame + i, ease, pos_x=float(spots[i, 0]), pos_y=float(spots[i, 1]), rot_z=float(faces[i]), **({} if legs.hang else {"pos_z": ground + float(high[i]) * big}), **({"rot_y": 0} if course else {}))
        mob[legs.trunk].key(frame + i, ease, rot_x=float(tip[i]), rot_y=float(roll[i]), **({"pos_z": float(high[i])} if legs.hang else {}))
    if on:
        first = 0 if camel else .25  # whenever a pair of legs comes down
        for k in range(math.ceil((at[0] - first) * 2), math.floor((at[-1] - first) * 2) + 1):
            f = float(np.interp(first + k / 2, at, np.arange(n + 1)))
            if f < n and speed[int(f)]:
                mob.p.sound(f"minecraft:{on if '/' in on else 'step/' + on}{k % 4 + 1}", round(frame + f), volume)
    hips = [[0.]] if legs.kind in QUICK else [[legs.at[1] + next(q[1][1] for q in legs.legs if (q[1][0] > 0) == front)] for front in ((False, True) if legs.hang else (False,))]
    mob.going = dict(frame=frame + n, speed=0 if stop else float(speed[-1] / big), ground=ground, sway=float(tip[-1]), roll=float(roll[-1]), hips=np.array(hips) + high[-1], slide=np.zeros((2, 1)), hooves=hooves, high=float(high[-1]), lifted=lifted, game=(float(much[-1]), float(at[-1])), course=course)
    mob.strides = getattr(mob, "strides", {}) | {frame + i: ("walk", float(at[i]), 0.) for i in range(n + 1)}  # who sits on it sits still
    return frame + n


def _row(mob, parts, frame, n, speed):
    """A spider's legs as in the game: straight, left and right the same at the same time, like oars. The two pairs before go by the sine, the two behind by the cosine."""
    much = min(1, .3 * speed)
    for m, names in ((1, (1, 2, 3, 4)), (-1, (8, 7, 6, 5))):
        for number, way, first in zip(names, (1, -1, -1, 1), (.25, .25, 0, 0)):
            part = parts[f"leg_{number}"]
            _, fan, down = part["rotation"]
            for i in range(n + 1):
                at = .5552 * much * i / (2 * math.pi)
                turn = _turn(0, down + m * 22.9 * much * abs(_wave(at, .25 - first)), fan - m * way * 22.9 * much * _wave(2 * at, first))
                mob[f"leg_{number}"].key(frame + i, "linear" if i < n else "instant", **dict(zip(("rot_x", "rot_y", "rot_z"), map(float, _aim(part, turn)))), bend_angle_y=0)
    for part in ("body", "head"):
        mob[part].key(frame, "instant", rot_z=0)


def _scuttle(mob, parts, frame, n, speed, course):
    """A spider's eight legs: every foot stays where it lands until it is lifted, and no leg crosses the next one. (In Mine-imator's own cycle the feet go back only .4 units a frame, so they slide.)"""
    much, big = min(1, math.sqrt(speed / 2.6)), mob.last.get("SCA_Z", 1)  # smaller steps when it is slow
    for m, names in ((1, (1, 2, 3, 4)), (-1, (8, 7, 6, 5))):
        for number, (front, aside, when) in zip(names, FEET):
            part = parts[f"leg_{number}"]
            half, hip = abs(part["bend"]["offset"]), part["position"][1]
            for i in range(n + 1):
                u = (i * speed / (20 * much) + when + (m < 0) / 2) % 1
                w = max(0, u - .4) / .6
                way, up, out = front + 8 * much * (_soft(w) - .5 if w else .5 - u / .4), 4 * much * math.sin(math.pi * w), aside
                if course:  # where that is beside the bent way, seen from the spider
                    side, ahead, _ = _place(part)
                    (*spot, there, _), (*at, face, _) = course((i * speed + ahead + way) * big), course(i * speed * big)
                    out, way = (_turn(0, 0, math.degrees(face)).T @ ((*(np.array(spot) - at) / big, 0) + _turn(0, 0, math.degrees(there))[:, 0] * (side + m * aside)))[:2] - (side, ahead)
                    out *= m
                far, sole = math.hypot(out, way), 1
                for _ in range(8):  # it stands on the lower edge of its end
                    low = hip - up - sole
                    bend = 2 * math.acos(min(1, math.hypot(far, low) / 2 / half))
                    tilt = math.atan2(low, far) - bend / 2
                    sole = abs(math.cos(tilt + bend))
                turn = _turn(0, -m * math.degrees(tilt), -m * math.degrees(math.atan2(way, out)))
                mob[f"leg_{number}"].key(frame + i, "linear" if i < n else "instant", **dict(zip(("rot_x", "rot_y", "rot_z"), map(float, _aim(part, turn)))), bend_angle_y=math.degrees(bend))
    for i in range(n + 1):
        sway = 4 * math.sin(2 * math.pi * i * speed / (20 * much))
        mob["body"].key(frame + i, "linear", rot_z=sway)
        mob["head"].key(frame + i, "linear", rot_z=-sway)


def cycle(mob, frame, to, speed=None, gait="walk", stiff=False):
    """For mobs without such legs: a spider, or Mine-imator's own cycle for a ghast and others, from where the mob is to the point `to` (x, y or x, y, z), or through a list of points (x, y) as in ride(). speed: units a frame; 2.6 is a spider that runs. stiff=True: a spider's straight legs as in the game, where they slide. Returns the frame when it is there."""
    kind, parts, _ = body_of(mob)
    f = assets_dir() / f"models/character/loops/{kind}_{gait}.miframes"
    if not f.is_file():
        raise ValueError(f"Mine-imator has no {gait} for a {kind}")
    if stiff and kind != "spider":
        raise ValueError(f"no stiff legs for a {kind} here: ride() has them, and Mine-imator's own cycle is stiff already")
    d = json.loads(f.read_text(encoding="utf-8-sig"))
    here = np.array([mob.last.get(f"POS_{a}", 0) for a in "XYZ"], float)
    course = Course(here[:2], math.radians(mob.last.get("ROT_Z", 0)), to) if np.ndim(to) == 2 else None
    goal = here + (0, course.long, 0) if course else np.array((*to, here[2])[:3], float)
    n = max(1, round(np.linalg.norm(goal - here) / (speed or 2 * mob.last.get("SCA_Z", 1))))
    far = float(np.linalg.norm(goal - here)) / n
    if course and course.sharp * 10 * far > 1:
        raise ValueError(f"{mob.d['name']} needs a radius of at least {10 * far:.0f} units at this speed; the sharpest bend here has {1 / course.sharp:.0f}")
    for i in range(n + 1) if course else (0, n):
        *at, face, _ = course(i * far) if course else (*(goal if i else here)[:2], math.atan2(*(goal - here)[:2]), 0)
        mob.key(frame + i, "linear" if i < n else "instant", pos_x=float(at[0]), pos_y=float(at[1]), pos_z=float((goal if i else here)[2]), rot_z=math.degrees(face))
    if kind == "spider":
        _row(mob, parts, frame, n, far) if stiff else _scuttle(mob, parts, frame, n, far / mob.last.get("SCA_Z", 1), course)
        return frame + n
    steps = {}
    for q in d["keyframes"]:
        if q.get("part_name") in mob.parts:  # the mob's own row is ours
            axis = str((parts[q["part_name"]].get("bend") or {}).get("axis"))
            steps.setdefault(q["part_name"], {})[q["position"] % d["length"]] = {(k if k != "BEND_ANGLE" else {"y": "BEND_ANGLE_Z", "z": "BEND_ANGLE_Y"}.get(axis, "BEND_ANGLE_X")).lower(): v for k, v in q["values"].items() if k.startswith(("ROT_", "POS_", "BEND_"))}
    for part, keys in steps.items():
        for i in range(math.ceil(n / d["length"]) + 1):
            for at, values in sorted(keys.items()):
                if (f := frame + i * d["length"] + at) <= frame + n:
                    mob[part].key(f, "linear", **values)
    return frame + n


class Rider:
    """Somebody on a mount's back. Nothing to key: p.save() works out the seat, legs, arms, reins and how the body goes with the gait, in every frame.

    He sits as in Minecraft: legs straight forwards and a little apart, arms before him. On a saddled horse he has his feet in the stirrups and the reins in his hands.
    A camel carries two: the first Rider sits before the hump, the second one behind it.

    free=("right_arm",): parts you key yourself, for a sword, a bow or a wave. lean: more or less than usual, in degrees. After save(), `miss` says how far a hand is from the reins at most.

    on=60: until then he goes his own way, and stands where beside(mount) says; then he gets on, and sits takes(mount) frames later, for a horse that is MOUNT. off=300: he gets off, and as many frames later he stands beside it and is free again. It has to stand still meanwhile; a camel lies down for it and gets up again. First ride() it, then make the Rider, then key what he does afterwards.
    A saddled horse, a camel, pig, strider or wolf. Two on a camel: the second one stands where beside(camel, behind=True) says, and gets on in the same frame as the first, or after the camel is up again.
    """
    def __init__(self, who, mount, free=(), lean=0, on=None, off=None):
        self.who, self.mount, self.free, self.more, self.miss, self.on, self.off = who, mount, free, lean, 0, on, off
        self.begin = [(begins, way) for begins, way in ((on, 1), (off, -1)) if begins is not None]
        self.kind, self.parts, _ = body_of(mount)
        self.takes = takes(mount) if self.kind in CLIMB else 0
        if self.kind not in SEATS:
            raise ValueError(f"nobody has tried to sit on a {self.kind} yet; there are {', '.join(SEATS)}")
        missing = set(BODY) - who.parts.keys()
        if missing:
            raise ValueError(f"{who.d['name']} can't ride: it has no {', '.join(sorted(missing))}")
        seats = [SEATS[self.kind][1], *([BACK[self.kind]] if self.kind in BACK else [])]
        gone = lambda a, b: a.off is not None and b.on is not None and b.on >= a.off + self.takes  # a is off again before b gets on
        taken = sum(isinstance(w, Rider) and w.mount is mount and not gone(w, self) and not gone(self, w) for w in who.p.worn)
        if taken == len(seats):
            raise ValueError(f"no room for {who.d['name']}: a {self.kind} carries {('one', 'two')[taken - 1]}")
        self.forward = seats[taken]
        who.p.worn.append(self)
        if on is None and off is None:
            who.d["parent"] = mount[SEATS[self.kind][0]].id
            return
        if self.kind not in CLIMB or self.kind == "horse" and not self.saddled() or self.kind == "strider" and "left_top_hair" not in mount.parts or mount.last.get("SCA_Z", 1) != 1 or abs(sum(_halves(body_of(who)[1]["left_leg"])) * who.last.get("SCA_Z", 1) - 12) > 1:
            raise ValueError(f"getting on and off is made for {', '.join(CLIMB)} (a horse only with a saddle), all grown and in their own size, and for somebody with legs as long as a player's")
        if None not in (on, off) and off < on + self.takes:
            raise ValueError(f"at {off} {who.d['name']} is still getting on: that takes {self.takes} frames")
        for other in who.p.worn[:-1]:
            if isinstance(other, Rider) and other.mount is mount and any(a != b and abs(a[0] - b[0]) < self.takes for a in self.begin for b in other.begin):
                raise ValueError(f"the {self.kind} lies down for {other.who.d['name']} just then: {who.d['name']} gets on or off in the same frame as he, or {self.takes} frames before or after")
        _joints(mount)  # it gives in its knees, or lies down
        if off is not None:
            spot, turn = beside(mount, off, taken > 0)
            place(who, off + self.takes, spot, turn + 360 * round((who.last.get("ROT_Z", turn) - turn) / 360))

    def sway(self, n):
        """How far he leans forwards, how high he rises from the saddle, and how his head goes with it, in the first n frames."""
        s, rows = getattr(self.mount, "strides", {}), []
        for f in range(n):
            near = f if f in s else max((k for k in s if k < f), default=None)
            gait, phase, strong = s[near] if near is not None else ("walk", 0, 0)
            strong = strong if near == f else 0
            w = lambda often, when: float(_wave(phase * often, when * often)) * strong
            rows.append({"walk": (2 + 2 * w(2, .3), 0, w(2, .4)), "trot": (3 + 8 * strong + 4 * w(1, .75), .9 * strong + .9 * w(1, .75), w(2, .5)),
                         "gallop": (3 + 21 * strong + 6 * w(1, .6), 1.8 * strong - .9 * w(1, .9), 2 * w(1, .7)),
                         "jump": (*(np.interp(phase, *np.transpose(FOLLOW[k])) for k in ("lean", "rise")), 0), "lies": (np.interp(phase, *np.transpose(LIE["lean"])), 0, 0)}[gait])
        rows = np.pad(np.array(rows, float), ((2, 2), (0, 0)), "edge")
        return np.stack([np.convolve(c, np.ones(5) / 5, "valid") for c in rows.T])  # from one gait to the next without a jerk

    def swing(self):
        """Without on and off he sits there all the time. Else he stays free, so that he can go on his own feet before and after, and his place in the scene is worked out for every frame in between."""
        self.miss = 0
        if self is (riders := [w for w in self.who.p.worn if isinstance(w, Rider) and w.mount is self.mount])[0]:  # what the mount does under one of them, all of them feel
            self.nudge(dict.fromkeys(begins for rider in riders for begins in rider.begin))  # a camel lies down only once for two
        if self.on is None and self.off is None:
            return self.sit()
        from .wear import places, stand, track
        who, n = self.who, max(last_frame(self.who.p), (self.on or 0) + self.takes) + 1
        frames = range(self.on or 0, n if self.off is None else self.off + self.takes)
        own = {None: who, **{name: who[name] for name in BODY if name not in self.free}}
        mine, parent = {name: keys(o.d) for name, o in own.items()}, who.d["parent"]
        for name in own:
            if name and any(frames[0] + 2 < f < frames[-1] + (self.off is None) for f, _ in mine[name]):
                raise ValueError(f"{who.d['name']}: you keyed the {name} of somebody who rides; give Rider free=({name!r},)")
        pose = lambda: (places(who, n)[0], {name: np.stack([track(keys(who[name].d if name else who.d), k, n) for k in ANGLES], 1) for name in (None, *BODY)})
        stood = pose()
        reins = [self.mount[f"{side}_rein"] for side in ("right", "left") if self.kind == "horse"]
        before = [keys(rein.d) for rein in reins]
        for o in (*own.values(), *reins):
            o.d["keyframes"] = {}
        for o in own.values():  # his last pose, after getting off, doesn't show in the seat
            o.last = {k: v for k, v in o.last.items() if not k.startswith(("ROT_", "BEND_"))}
        who.d["parent"] = self.mount[SEATS[self.kind][0]].id
        self.sit()
        seated = pose()
        who.d["parent"] = parent
        (turns, spots), angles = seated[0][None], seated[1]
        held = np.isin(np.arange(n), frames) * 1.0  # how much he has the reins
        for stands, way in ((self.on, 1), (None if self.off is None else self.off + self.takes, -1)):
            if stands is not None:
                self.climb([stands + way * i for i in range(CLIMB[self.kind]["root"][-1][0] + 3)], n, stood, seated, held)
        for rein, ks in zip(reins, before):
            moves, rein.d["keyframes"] = {k: track(keys(rein.d), k.upper(), n) * held for k in (("rot_x", "rot_y", "rot_z") if hasattr(self.mount, "looks") else ("rot_x",))}, {}
            for f in frames:
                rein.key(f, "linear", **{k: float(v[f]) for k, v in moves.items()})
            _still(rein.d, frames, ks)
        turn, spot, size = stand(who.p, next((t for t in who.p.data["timelines"] if t["id"] == parent), None), n)
        angles[None][:, :3] = [_angles(a.T @ b) for a, b in zip(turn, turns)]
        spots = np.einsum("fji,fj->fi", turn, spots - spot) / size[:, None]
        for name, o in own.items():
            last = stood[1][name][self.off + self.takes if self.on is None else self.on, :3]
            for f in frames[::-1] if self.on is None else frames:  # the same turns, in the angles that are nearest to those of the frame before, so that nothing spins in between
                x, y, z = angles[name][f, :3]
                last = angles[name][f, :3] = min((t + 360 * np.round((last - t) / 360) for t in (np.array((x, y, z)), np.array((180 - x, y + 180, z + 180)))), key=lambda t: np.linalg.norm(t - last))
            o.d["keyframes"], o.last = {}, dict(next((v for f, v in reversed(mine[name]) if f <= frames[0]), {}))
            for f in frames:
                o.last |= {k: v for k, v in dict(mine[name]).get(f, {}).items() if not k.startswith(("POS_", "ROT_", "BEND_"))}  # whether he is seen, his skin: as keyed
                at = dict(zip(("bend_angle_x",) if name else ("pos_x", "pos_y", "pos_z"), map(float, angles[name][f, 3:] if name else spots[f])))
                o.key(f, "linear", **dict(zip(("rot_x", "rot_y", "rot_z"), map(float, angles[name][f]))), **at)
            _still(o.d, frames, mine[name])

    def climb(self, during, n, stood, seated, held):
        """Put CLIMB in place of the seat, from the frame when he stands beside the mount to the one when he sits, forwards or backwards in time."""
        from .wear import places
        where, on = places(self.mount, n)[0], SEATS[self.kind][0]
        body, at = where[None if self.kind == "camel" else on]  # its body goes down while he stands on the ground
        ground, under = where[None][1], at if self.kind == "camel" else at - body @ _place(self.parts[on])
        under, parts, big = under + body @ (0, self.forward - SEATS[self.kind][1], 0), body_of(self.who)[1], self.who.last.get("SCA_Z", 1)

        def ends(pose, f):
            """Where everything of CLIMB is in that pose, seen from the mount."""
            (where, angles), seen = pose, lambda spot: body[f].T @ (spot - under[f])
            return dict(root=seen(where[None][1][f]), turn=_angles(body[f].T @ where[None][0][f])[2], lean=angles["body"][f, 0], look=angles["head"][f, [0, 2]],
                        **{f"{side}_{end}": seen(where[f"{side}_{limb}'"][1][f] - where[f"{side}_{limb}'"][0][f][:, 2] * sum(_halves(parts[f"{side}_{limb}"], self.who[f"{side}_{limb}"])) * big) for side in ("right", "left") for limb, end in (("leg", "foot"), ("arm", "hand"))})
        first, last = ends(stood, during[0]), ends(seated, during[-1])
        if np.ptp(ground[min(during):max(during) + 1], 0).max() > .3 or np.linalg.norm(first["root"] - (*SIDE[self.kind], 0)) > 3 or abs(first["turn"] + 90) > 30:
            raise ValueError(f"{self.who.d['name']} stands in the wrong place at {during[0]}, or the {self.kind} goes: he has to be beside({self.kind}) and look at it, and it stands still from {min(during)} to {max(during)}")
        rows = {name: _way([(t, v if v is not None else (last if t == marks[-1][0] else first)[name]) for t, v in marks], len(during) - 1) for name, marks in CLIMB[self.kind].items()}
        (turns, spots), angles = seated[0][None], seated[1]
        for i, f in enumerate(during[:-1]):
            row = {name: v[i] for name, v in rows.items()}
            face, root, held[f] = _turn(0, 0, row["turn"][0]), row["root"], row.get("reins", (0,))[0]
            chest, now = face @ _turn(row["lean"][0], 0, 0), dict(body=(row["lean"][0], 0, 0, 0), head=(row["look"][0], 0, row["look"][1], 0))
            for side, m in (("right", -1), ("left", 1)):
                leg, arm = parts[f"{side}_leg"], parts[f"{side}_arm"]
                turn, bend, _ = bend_to(face.T @ (row[f"{side}_foot"] - root) / big - _place(leg), row[f"{side}_knee"] * (m, 1, 1), *_halves(leg))
                now[f"{side}_leg"] = *_angles(turn @ np.diag((-1, -1, 1))), bend
                turn, bend, _ = bend_to(chest.T @ (row[f"{side}_hand"] - root - face @ _place(parts["body"]) * big) / big - _place(arm), np.array((m * row.get("elbows", (.6,))[0], -.8, -.7)), *_halves(arm, self.who[f"{side}_arm"]))
                now[f"{side}_arm"] = *_angles(turn), bend
            turns[f], spots[f], much = body[f] @ face, under[f] + body[f] @ root, min(1, i / 4)
            for name, v in now.items():
                angles[name][f] = stood[1][name][during[0]] * (1 - much) + np.array(v) * much  # out of the pose he had

    def nudge(self, begin):
        """The mount looks round at him, if it has nothing else to do, and gives in the knees when he sits down. A camel lies down for him and gets up again."""
        from .wear import track
        if not begin:
            return
        if joints := _joints(self.mount):
            joints.downs = []
        n, moves = max(last_frame(self.who.p), *(begins + self.takes for begins, _ in begin)) + 1, []
        for begins, way in begin:
            if self.kind == "camel":
                self.lie(begins, way, n)
                continue
            moves += [(begins, part, None, marks) for part, marks in NUDGE.get(self.kind, {}).items()]
            if way > 0 or self.kind != "horse":
                legs, (bend, deep, when) = Legs(self.mount), GIVE[self.kind]
                then = lambda marks: marks if way > 0 else [(self.takes - f, *much) for f, *much in marks[::-1]]
                when = then(when)
                for name, _, *leg in legs.legs:
                    height, swing = _stand(0, bend, *leg)
                    moves.append((begins, name, {"ROT_X": -swing, "BEND_ANGLE_X": bend, **({"POS_Z": height - legs.long + deep * legs.hang} if deep else {})}, [mark[:2] for mark in when]))
                moves.append((begins, legs.trunk, {"POS_Z": -deep or height - legs.long}, when))  # on the tips of its hooves
                if joints:
                    joints.downs.append((begins, way))
                if self.kind == "strider":
                    moves += [(begins, f"{side}_{row}_hair", {"ROT_Y": m}, then(FLAP[side])) for side, m in (("left", 1), ("right", -1)) for row in ("top", "middle", "bottom")]
        for begins, part, way, marks in moves:
            d = self.mount[part].d
            ks = keys(d)
            still = next((v for f, v in reversed(ks) if f <= begins), ks[0][1] if ks else {})
            if not any(np.ptp(track(ks, k, n)[begins:begins + self.takes + 1]) for k in ("ROT_X", "ROT_Y", "ROT_Z")):
                before = _rest(self.parts[part]) @ _turn(*(still.get(k, 0) for k in ANGLES[:3]))
                now = lambda much, *aside: {**{k: still.get(k, 0) + v * much for k, v in way.items()}, **({"ROT_Y": still.get("ROT_Y", 0) + aside[0]} if aside else {})} if way else dict(zip(ANGLES, map(float, _aim(self.parts[part], _turn(0, 0, much) @ before))))  # around the vertical, however neck and tail lie
                d["keyframes"] = {str(f): v for f, v in sorted({**dict(ks), **{begins + f: {**still, **now(*much), "TRANSITION": "easeinoutsine"} for f, *much in marks}}.items())}

    def lie(self, begins, way, n):
        """The camel lies down as LIE says, and gets up again: backwards when he gets off. Its feet stand on the ground, or its knees."""
        from .wear import track
        mob, legs, during = self.mount, Legs(self.mount), range(begins, begins + self.takes + 1)
        if joints := _joints(mob):
            joints.downs.append((begins, way))
        rows, was = {name: _way(marks, self.takes) for name, marks in LIE.items()}, {}
        for part in (legs.trunk, "neck", "tail", *legs.names):
            ks = keys(mob[part].d)
            was[part] = ks, next((v for f, v in reversed(ks) if f <= begins), {})
            if any(np.ptp(track(ks, k, n)[during[0]:during[-1] + 1]) for k in ANGLES):
                raise ValueError(f"{mob.d['name']} has to stand still from {during[0]} to {during[-1]}: it lies down for {self.who.d['name']}")

        def key(part, i, **values):
            now = {k.upper(): float(v) for k, v in values.items()} if 0 < i < self.takes else {}
            f = during[i if way > 0 else -1 - i]
            mob[part].d["keyframes"][str(f)] = {**was[part][1], **now, "TRANSITION": "linear"}
        for i in range(self.takes + 1):
            row = {name: v[i] for name, v in rows.items()}
            late = {name: v[max(0, i - 2)] for name, v in rows.items()}
            front, hind = row["hips"]
            tip = math.degrees(math.asin((hind - front) / (legs.legs[-1][1][0] - legs.legs[0][1][0])))
            body, middle = _turn(tip, 0, 0), np.array((0, -row["back"][0], (hind + front) / 2 - legs.legs[0][1][1] * math.cos(math.radians(tip))))
            key(legs.trunk, i, rot_x=tip, pos_y=middle[1], pos_z=middle[2] - legs.at[1])
            key("neck", i, **dict(zip(("rot_x", "rot_y", "rot_z"), _angles(_turn(0, 0, row["neck"][1]) @ _turn(row["neck"][0], 0, 0)))))
            key("tail", i, rot_x=row["tail"][0])
            for name, (fore, below), upper, lower, side, sole in legs.legs:
                part, now = legs.parts[name], late if "left" in name else row  # one after the other
                m, flat, thick = math.copysign(1, part["position"][0]), row["flat"][0], sole[1]
                inside = np.array((m, 0, 6.5) if side > 0 else (m, -5, 1.5)) * flat
                hip, stands = _place(part) + inside, np.array((part["position"][0], fore, 0))
                at = middle + body @ hip
                if side > 0:
                    ahead = _turn(0, 0, 0 - m * 10 * flat)[:, 1]
                    foot, over = stands + (at + ahead * (math.sqrt(max(0, upper ** 2 - (at[2] - thick) ** 2)) - lower) - stands) * (1, 1, 0) * now["kneel"], 5 * math.sin(math.pi * now["kneel"][0])
                else:
                    (fwd, out, over), ahead = now["hind"], np.array((-1.5 * m * flat, 1 - flat, 0))
                    foot = stands + (m * out, fwd, 0)
                low = 0
                for _ in range(8):  # it stands on its lowest edge
                    turn, bend, _ = bend_to(body.T @ (foot + (0, 0, low + over) - at), body.T @ ahead * side, upper, lower)
                    turn = turn @ np.diag((-side, -side, 1))
                    low = thick * abs((body @ turn @ _turn(side * bend, 0, 0))[2, :2]).sum() * min(1, i / 5, (self.takes - i) / 5)  # but one that is nearly straight would jump from one edge to the other
                key(name, i, **dict(zip(("rot_x", "rot_y", "rot_z"), _angles(turn))), bend_angle_x=bend, **dict(zip(("pos_x", "pos_y", "pos_z"), inside)))
        for part, (ks, _) in was.items():
            d = mob[part].d
            d["keyframes"] = {str(f): v for f, v in sorted({**{int(f): v for f, v in d["keyframes"].items()}, **dict(ks)}.items())}
        mob.strides = getattr(mob, "strides", {}) | {f: ("lies", i if way > 0 else self.takes - i, 1.) for i, f in enumerate(during[:-1])}

    def sit(self):
        from .wear import places
        who, n = self.who, last_frame(self.who.p) + 1
        for name in BODY:
            if name not in self.free and any(int(f) for f in who[name].d["keyframes"]):
                raise ValueError(f"{who.d['name']}: you keyed the {name} of somebody who rides; give Rider free=({name!r},)")
        for d in (who.d, *(who[name].d for name in BODY if name not in self.free)):
            d["keyframes"] = {}
        on, _, top = SEATS[self.kind]
        parts, big, middle, name = body_of(who)[1], who.last.get("SCA_Z", 1), np.zeros(3), on
        while name:  # where that part is on a mount that stands
            middle, name = middle + _place(self.parts[name]), self.parts[name]["owner"]
        hips = _place(parts["right_leg"])[2]
        middle = middle + (0, 0, (self.parts[on].get("bend") or {}).get("offset", 0))  # what hangs on a part that bends counts from the bend
        arms = -80 if body_of(who)[0] == "zombie" else -36
        reins = {s: self.mount[f"{s}_rein"] for s in ("right", "left")} if self.saddled() else {}
        (where, size), (lean, rise, nod), looks = places(self.mount, n), self.sway(n), getattr(self.mount, "looks", {})
        flat, apart = self.kind == "strider", 21.0 if self.kind == "spider" else 18.0  # 18 in the game, but there the corner of a spider's head shows through a thin leg
        top += .4 if reins else parts["right_leg"]["shapes"][0]["to"][2] * big - .05 if flat else HIPS.get(body_of(who)[0], .8)  # with his feet in the stirrups he sits deeper; flat legs lie on the head, thick or thin, a touch deeper or both faces flicker
        lean, rise = (lean + self.more, rise) if reins else (lean * .4 + self.more, rise * .2 * (not flat))  # without stirrups nobody stands up
        body, at = where[on]
        seat = np.array((0, self.forward, top)) - (0, middle[1], middle[2])
        for f in range(n):
            root = seat + (0, 0, (rise[f] - hips) * big)
            who.key(f, "linear", pos_x=0.0, pos_y=float(root[1]), pos_z=float(root[2]), rot_z=0.0)
            aside = .6 * looks.get(f, 0)  # into a bend: his chest turns with the neck before him, or a hand misses its rein, and his head as much again
            chest, tip = _turn(lean[f], 0, aside), math.degrees(math.asin(max(-1, min(1, -body[f][2, 1]))))
            for name, turn in (("body", lean[f]), ("head", nod[f] - .8 * (lean[f] + tip))):
                if name not in self.free:
                    who[name].key(f, "linear", rot_x=float(turn), **({"rot_z": aside} if looks else {}))
            for side, m in (("right", -1), ("left", 1)):
                leg, arm = parts[f"{side}_leg"], parts[f"{side}_arm"]
                if not reins:
                    for name, turn in ((f"{side}_leg", dict(rot_x=-90.0 if flat else -81.0, rot_z=m * apart)), (f"{side}_arm", dict(rot_x=float(arms - lean[f] + 2 * nod[f])))):
                        if name not in self.free:
                            who[name].key(f, "linear", **turn)
                    continue
                if f"{side}_leg" not in self.free:
                    way = (seat + (m * STIRRUP[0], *STIRRUP[1:]) - root) / big - _place(leg)
                    turn, bend, _ = bend_to(way, np.array((m * 1.4, 1, .5)), *_halves(leg))
                    self.key(f"{side}_leg", f, turn @ np.diag((-1, -1, 1)), bend)  # a knee folds the other way than an elbow
                goal, (neck, spot), rein = seat + (m * REIN[0], *REIN[1:]), where["neck"], self.parts[f"{side}_rein"]
                ring = body[f].T @ ((spot[f] - at[f]) / size[f] + neck[f] @ _place(rein))  # the end of the rein stays in his hand, wherever the head of the horse goes
                goal = ring + (goal - ring) / np.linalg.norm(goal - ring) * 15
                line = neck[f].T @ body[f] @ (goal - ring)
                if looks:  # the neck turns away from under the reins
                    back = _turn(0, 0, math.degrees(math.atan2(-line[0], -line[1]))) @ _turn(math.degrees(math.asin(line[2] / 15)), 0, 0)
                    reins[side].key(f, "linear", **dict(zip(("rot_x", "rot_y", "rot_z"), map(float, _aim(rein, back)))))
                else:
                    reins[side].key(f, "linear", rot_x=math.degrees(math.atan2(line[2], -line[1])) - rein["rotation"][0])
                if f"{side}_arm" not in self.free:
                    way = chest.T @ (goal - root - big * _place(parts["body"])) / big - _place(arm)
                    turn, bend, far = bend_to(way, np.array((m * .6, -.8, -.7)), *_halves(arm, who[f"{side}_arm"]))
                    self.miss = max(self.miss, float(far) * big)
                    self.key(f"{side}_arm", f, turn, bend)
        for o in (who, *(who[name] for name in BODY if name not in self.free), *reins.values()):
            _still(o.d, range(n))

    def key(self, name, f, turn, bend):
        self.who[name].key(f, "linear", **dict(zip(("rot_x", "rot_y", "rot_z"), map(float, _angles(turn)))), bend_angle_x=float(bend))

    def saddled(self):
        return "right_rein" in self.mount.parts and next(t for t in self.mount.p.data["templates"] if t["id"] == self.mount.d["temp"])["model"]["state"].get("saddle") == "true"  # a foal has nothing to hold on to


def takes(mount):
    """How many frames it takes to get on this mount, and to get off: MOUNT for a horse, 92 for a camel, which lies down and gets up again."""
    kind = body_of(mount)[0]
    if kind not in CLIMB:
        raise ValueError(f"nobody gets on a {kind} yet; there are {', '.join(CLIMB)}")
    return max(marks[-1][0] for marks in (LIE if kind == "camel" else CLIMB[kind]).values()) + 2


def beside(mount, frame=None, behind=False):
    """Where he has to stand to get on, at the left side of the mount: the point (x, y), and rot_z, for the frame or for where it is after its last key. Let him walk() there from further left, then he looks at it. behind: the second one on a camel, behind the hump."""
    now = mount.last if frame is None else {k: value(keys(mount.d), frame, k) for k in ("POS_X", "POS_Y", "ROT_Z")}
    big, turn, kind = mount.last.get("SCA_Z", 1), now.get("ROT_Z", 0), body_of(mount)[0]
    aside, ahead = SIDE.get(kind, SIDE["horse"])
    x, y, _ = (now.get("POS_X", 0), now.get("POS_Y", 0), 0) + _turn(0, 0, turn) @ (aside, ahead + (BACK[kind] - SEATS[kind][1] if behind else 0), 0) * big
    return (float(x), float(y)), turn - 90


def _way(marks, n):
    """What is where in the frames 0 to n, without a jerk where one way ends and the next begins."""
    spots = np.array([v for _, v in marks], float).reshape(len(marks), -1)
    return np.stack([np.convolve(np.interp(range(-2, n + 3), [t for t, _ in marks], c), np.ones(5) / 5, "valid") for c in spots.T], 1)


def _still(d, frames, others=()):
    """Nothing moves: no keys. And back with those that were there before and after."""
    ks = d["keyframes"]
    gone = {str(f) for f in frames[1:-1] if ks[str(f - 1)] == ks[str(f)] == ks[str(f + 1)]}
    ks = {int(f): v for f, v in ks.items() if f not in gone} | {f: v for f, v in others if f not in frames}
    d["keyframes"] = {str(f): ks[f] for f in sorted(ks)}


def _place(part):
    """Where a part hangs on its owner: aside, forwards, up."""
    return np.array(part["position"], float)[[0, 2, 1]]


def _halves(part, limb=None):
    """How long a limb is down to its joint, and from there to its end. limb: the one of the mob itself, which Hands(longer=) may have made longer."""
    joint = part["bend"]["offset"]
    return -joint, joint - min(s["from"][1] for s in part["shapes"][:1]) + getattr(limb, "longer", 0)
