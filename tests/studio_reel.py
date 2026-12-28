"""The photo studio: three figures, three wall colours, one camera. python tests/studio_reel.py [width height], then render "Studio reel" WITHOUT draft: a draft shows no lamps"""
import sys

from mineimator import Hands, PaintedFace, Project, act
from own_cast import blade, fenn, grubb

w, h = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (960, 540)
p = Project("Studio reel", w, h, 24, "balanced")
room = p.studio("#FF7F9C")
LONG = 72


def figure(i, make, name, feel, hand, color):
    """The next one steps into the light. Returns it, its hands and its first frame."""
    s = i * LONG
    m = make(p, name).key(0, "instant", subsurface=.3, visible=i == 0, rot_z=-20)
    if i:
        m.key(s, "instant", visible=True)
        room["wall"].key(s, "instant", light_color=color)
    face, hands = PaintedFace(m, depth=True).pose(0, feel, over=0), Hands(m).pose(0, hand, over=0)
    return m, face, hands, s


# Hands on the hips, and once around
hero, face, _, s = figure(0, fenn, "Fenn", "proud", "relaxed", None)
act(hero, 10, "hips")
hero.key(18, "easeinoutsine").key(60, rot_z=340).key(LONG, "instant", visible=False)

# The rival has won something
rival, face, hands, s = figure(1, grubb, "Grubb", "neutral", "relaxed", "#38D0B0")
face.pose(s + 14, "excited")
hands.pose(s + 12, "fist")
act(rival, s + 20, "cheer")
for j in range(3):
    rival.key(s + 22 + 10 * j, "easeoutquad", pos_z=0).key(s + 27 + 10 * j, "easeinquad", pos_z=6).key(s + 32 + 10 * j, "instant", pos_z=0)
rival.key(s + LONG, "instant", visible=False)

# The sword in both hands, clear of the face, from the guard to the top and down
fighter, face, hands, s = figure(2, fenn, "Fighter", "angry", "relaxed", "#FFB030")
sword = hands.both(p.item("ember", image=blade())).at(0, 7, 18, rot_x=-45)
act(fighter, s + 1, "guard")
blow = s + 44
act(fighter, blow, "slam")
sword.key(blow - 20, "easeinoutsine").key(blow - 14, "linear", pos_y=7.5, pos_z=21, rot_x=-70, rot_y=90).key(blow - 9, "easeinoutsine", pos_y=7, pos_z=23.5, rot_x=-94).key(blow - 3, "easeinquad", rot_x=-99)
sword.key(blow, "easeoutsine", rot_y=0, pos_y=7, pos_z=18, rot_x=-42).key(blow + 3, rot_x=-48)

p.camera().look(0, (0, 122, 24), (0, 0, 18), "linear", cam_fov=25).look(3 * LONG - 1, (0, 112, 23), (0, 0, 18), "instant")
print(p.save(), 3 * LONG, "frames")
