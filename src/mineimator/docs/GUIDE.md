# Feature guide

Everything under "Tested" was exported from Mine-imator 2.0.2 Continuation Build 1.0.14 and checked in the picture on
2026-12-26 and 27. Sources: `tests/feature_reel.py` (shot numbers below), `tests/feature_reel_2.py`
(numbers with an R, exported with the `balanced` preset and high quality on), `tests/feature_reel_3.py` (mods, packs, own worlds), `tests/hands_reel.py`, `tests/reach_reel.py`, `tests/stiff_reel.py`, `tests/wind_reel.py`, `tests/item_reel.py`, `tests/mobcam_reel.py` and the example films of [mineimator-films](https://github.com/booltian/mineimator-films),
which are the `.py` files named below.

## Start

```python
from mineimator import B, Project, hop
p = Project("My film", 1920, 1080, 24)            # width, height, frames per second
p.block("planks", (-8, -8, -1), (16, 16, 1))      # name, lowest corner, size: all in blocks
z = p.char("zombie").at(0, 0, 0)                  # positions are in units: 16 units = 1 block = B
z["head"].key(0).key(12, rot_z=45)                # body parts by name; key(frame, values)
p.camera().look(0, (0, 160, 40), (0, 0, 16))      # frame, stand here, look there
p.save()
```
Lines that begin with `python -m mineimator` need the Python that runs the server. Installed with uvx, put `uvx --from mineimator-mcp@<the number in your settings>` in front of them.

## Tested

### Space and directions (shots 1, 7)
- Z is up. 16 units = 1 block. Mobs and text face +Y when not rotated.
- With the camera on the +Y side looking back, +X is screen right.
- `rot_z` turns from +Y towards +X: 90 faces +X, 180 faces -Y, -90 faces -X.
- An object's position is the middle of its base. `p.block` takes the lowest corner and converts it.

### Keyframes, hop (shot 11)
- `obj.key(frame, ease, **values)`. A key carries every earlier value forward, because Mine-imator resets anything a key leaves out.
- The ease shapes the move **from this key to the next one**.
- **To hold a pose, repeat it** with `key(f)` just before the next move. Without that, the pose drifts slowly to the next key.
- **To jump in one frame** (cuts, teleports, showing or hiding), put `"instant"` on the last key before the jump.
- Eases seen: `linear`, `easeinoutquad` (default), `easeoutback` (overshoots), `easeoutbounce`, `easeoutelastic`, `easeinquad` (falling), `easeinoutsine`, `instant`.
- `obj.curve(f0, f1, fn)` keys every frame from a function, for moves where each axis needs its own curve. `hop(a, b, height)` is such a function, a jump from one point to another: `chicken.curve(95, 104, hop((24, 0, 0), (50, 0, 0), 10))`. Three in a row, and it hops away.
- The tail of a wolf and a horse, a horse's neck, a hoglin's head and a spider's legs are turned by themselves. Keys start from there and go along the part's own directions, so `rot_z` alone spins a wolf's tail around itself. To wag it 40 degrees to one side: `rot_x=6.7, rot_y=-27.2, rot_z=27.2`; to the other: `rot_x=6.7, rot_y=27.2, rot_z=-27.2`.

### Mobs, Steve (shots 3, 4)
- Steve is `p.char("human")`. Alex, a husk, a donkey and many more are variants: `p.char("zombie", variant="husk")`.
- `p.char(name)`: all 68 load. Seen on screen: human (Steve), zombie, skeleton, creeper, enderman, witch, villager, piglin, spider, slime, chicken, wolf, iron_golem, ghast.
- Scale the whole mob with `sca_x`, `sca_y`, `sca_z`. A ghast at 0.2 is about iron golem width.
- Part names: `print(list(mob.parts))`. Human, zombie, skeleton, enderman: `body`, `head`, `right_arm`, `left_arm`, `right_leg`, `left_leg`. Creeper: `right_front_foot` and so on.
- "Right" is the mob's own right, so it is on screen left when it faces us.

### Posing (shots 5, 6, 7)
| Part | Value | Result |
|---|---|---|
| Arm, leg | `rot_x=-90` | straight out in front |
| Arm, leg | `rot_x=90` | straight out behind |
| Right arm | `rot_y=-90` | out to its side (left arm: +90) |
| Right arm | `rot_x=-90, rot_z=90` | across the chest |
| Both arms | `rot_x=-180`, `rot_y` -15 right, +15 left | cheering; without the tilt the arms hide behind the head |
| Right arm | `rot_x=-125, rot_z=35`, head `rot_x=14` | facepalm |
| Arm | `bend_angle_x=90` | bent elbow, forearm forward. Negative does nothing |
| Both arms | `rot_x=-60, bend_angle_x=30` | forearms flat on a table one block high, for a player at .9375 whose middle is .3 blocks from its edge |
| Leg | `rot_x=-60, bend_angle_x=90` | raised knee |
| Body | `bend_angle_x=40` or `rot_x=30` | leans forward, head and arms go along |
| Head | `rot_x=30` / `-30` | looks down / up |
| Head | `rot_z=45` | turns to its left |
| Head | `rot_y=25` | tilts sideways |

- **Walking, running, fighting: use `walk`, `run` and `act`** (below), which bend the knees and keep the feet on the ground. By hand, for the old stiff look: swing legs ±40° opposite each other and arms opposite the legs, one swing every 4 frames at 24 fps, moving about 10 units per swing with `linear`. A calm walk is ±30° and 12 units per swing.
- **Sit on a stair:** `pos_z=-2`, both legs `rot_x=-90`.
- **Land:** `sca_z=.8` for 3 frames, then back to 1.
- **Fall to pieces:** `curve` each part with `hop` and a spin. Part positions are offsets from their normal place.

### Walk, run, fight (walking, running, act; test fight, 24 s)
```python
from mineimator import act, place, run, walk
end = walk(steve, 24, (0, 160))                       # from where it stands to there; turns first, gives the frame when it is there
act(steve, 90, "punch", at=zombie), act(zombie, 90, "hit")     # the frame is the moment of the blow; the wind-up comes before it
act(steve, 99, "hook", "left", at=zombie)             # breaks off the way back from the punch: a combination
place(steve, 200, (40, 0), 90)                        # at a cut: somewhere else, everything it did is broken off
```
- For every body with `body`, `head`, two arms and two legs: people, zombies, skeletons, piglins and their kin. Villagers, witches and wandering traders have one crossed arm piece, so they can't.
- `walk`, `run` and `act` move the head and the arms too, and `act` begins before its frame. Call them first, then add keys of your own: a key can't go before one that is there already.
- `run` is the same with a longer, faster step. A limp: `from mineimator.moves import go`, `go(zombie, 0, (100, 0), "limp")`. `on="grass"` (stone, wood, gravel, sand, snow) adds Minecraft's own steps. `free=("left_arm",)` leaves a part alone, for something to do on the way.
- Moves: punch, hook, uppercut, kick, swing (a weapon), slam (both fists from above), block, dodge, duck, hit, gut (hit in the belly), fall, rise. Poses to rest in: `stand`, `guard` and the calm ones below; `home="stand"` ends a move there.
- **`at=` makes a blow land**: the lunge is as long as it has to be. Too near or too far it stops and says from where to where the move works. Best between the middles of the two bodies: punch 28 units, swing 32, slam 27, kick 20, uppercut 19, hook 17. Give the one who is hit its moves first.
- Two bodies nearer than 20 units read as a hug. Let the arm or leg on the camera's side strike.
- `check` finds hands that go into the own head. From the front that looks almost right, from above it is plain.

### Riding (ride reel)
```python
from mineimator.ride import Rider, cycle, pace, ride
horse, steve = p.char("horse", saddle="true").at(0, 0, 0, rot_z=90), p.char("human")
Rider(steve, horse)                                   # seat, legs, hands, reins: p.save() works them out; key nothing on him
end = ride(horse, 12, (90, 0), "walk", stop=False)    # sets off by itself; gives the frame when it is there
end = ride(horse, end, (300, 0), "trot", stop=False)  # from one gait into the next
end = ride(horse, end, [(600, 0), (720, 160), (600, 320)], "gallop")  # in a bend through these points, and comes to a halt
```
Over a fence (scene Ride jumps):
```python
from mineimator.ride import jump
end = ride(horse, 12, (100, 0), "gallop", stop=False) # a trot or a gallop, already in the direction of the fence
end = jump(horse, end, (300, 0))                      # over the fence at x=300: it rides up to it, jumps and lands; gives the frame when it goes on
end = ride(horse, end, (600, 0), "walk")              # in any gait, or right into the next jump()
p.block("fence", size=(1, 3, 1), north=True, south=True).at(300, 0, 0)  # three wide, across the way
```
Getting on and off a saddled horse (scene Get on), a camel, a pig, a strider or a wolf (scene Get on more):
```python
from mineimator.ride import MOUNT, Rider, beside, ride
spot, turn = beside(horse)                            # where he has to stand for it, at its left side, and his rot_z
on = walk(steve, 0, spot)                             # from further left, so that he looks at the horse when he is there
end = ride(horse, on + MOUNT, (300, 0), "trot")       # MOUNT frames later he sits; the horse stands still until then
Rider(steve, horse, on=on, off=end + 8)               # after ride(), before what he does next
walk(steve, end + 8 + MOUNT, (320, 60))               # MOUNT frames later he stands beside it and is free again
from mineimator.ride import takes                     # any other mount: the same, with takes(camel) in place of MOUNT
end = ride(camel, on + takes(camel), (300, 0))        # camel 92 frames, strider 36, pig and wolf 30
spot, turn = beside(camel, behind=True)               # the second one on a camel; on= for both in the same frame
```
- Mounts: horse (also as skeleton or zombie horse), camel, llama, pig, strider, ravager, polar bear, wolf, goat, cow, hoglin, chicken, spider, zombie. Riders: everybody with a body, head, two arms and two legs, babies too (`variant="zombie_baby"`).
- **Everybody sits where Minecraft puts them**, with the game's legs (forwards, a little apart) and arms. On a saddled horse he has his feet in the stirrups and holds the reins. Only on the strider he sits higher than in the game, where his legs come out of its forehead. A camel carries two: the first `Rider` sits before the hump, the second one behind it. The camel husk (`variant="camel_husk"`) of the game has a husk with an iron spear in front and a parched (`p.char("skeleton", variant="parched")`) with a bow behind. A spear at rest: right arm `rot_x=-44, rot_z=6`, left `rot_x=-36`, for a zombie too; level or in a stab: `wield`, see Items.
- The hooves stand still on the ground until they are lifted. Before it sets off and after the halt a mob stands on straight legs, all hooves below its hips; a horse gives a little in the knees when somebody sits down. On the way the legs swing as those of real horses and camels: a hind leg first goes far back with its lower half hanging down, and reaches forwards only just before the hoof lands; only pig and chicken, with their short legs, take quick little steps with bent knees. To one point `(x, y)` it goes in a straight line: turn the mob with `rot_z` before it sets off. `start=False, stop=False`: at full speed all the time, for a shot in the middle of a ride; `pace(mob, "gallop")` says how far it comes in a frame (camel, llama and cow 4.2 units, horse 4, wolf 3.4, goat 3, polar bear 2.8, pig 2.7, ravager and strider 2.5, chicken 2.3, hoglin 2.2).
- **Bends: a list of points instead of one point**, for every mob, gait and way of going. It is one smooth way through all of them. It begins the way the mob looks or goes, and begins and ends without a bend, so straight rides, other gaits and other bends fit on without a kink; `[(x, y)]` goes to one point in a bend. The mob leans into it like a real horse, more when it is faster and the bend sharper, 20 degrees at the most (goat 12), and the rider leans with it. Neck and head look into the bend first, his head too, and the tail swings out. The hooves stand still as on a straight line, left and right of the way; the legs on the inside slide up into the body a little. With `stiff=True` the mob only turns, as in the game.
- **Smallest radius of a bend** in walk, trot, gallop: horse 36, 39, 42 units; camel 48, 51, 53; ravager 44, 48, 48; hoglin 35, 38, 39; cow 25, 32, 42; llama 25, 31, 42; polar bear 32, 29, 40; wolf 24, 29, 34; goat 19, 22, 30; pig 22, 24, 26; strider and chicken 25 in a gallop. A gallop with `stiff=True` is faster and needs 10 times what `pace` says: horse 65, polar bear 73. Twice as much looks best at a gallop. If it is too sharp, the error says how sharp it is: move the points apart.
- A circle: a point straight ahead, then one every 45 degrees, all in one ride. With points 80 units from its middle the sharpest bend is 63. In a gallop a horse leads with its left front leg, as real ones do in a bend to the left, so the left is the better side for it.
- **The body works, too.** Llama, cow, goat, wolf and polar bear go low and bounce in a trot and a gallop, and in a gallop they dive with the nose and come up again in every stride. Horse and camel stay calmer. The wolf then reaches out low with its front legs and carries its head a little higher, so that its paws stay under its chin. The polar bear has a gallop of its own, heavy and rocking, with legs that hardly bend, and in a walk it waddles from side to side.
- **Legs with three joints or two.** Horse, camel, llama, cow and wolf go on legs with hip, knee and ankle: a hoof lands on its heel, tips up before it leaves the ground, and hangs back in the air. Nothing to do for it. `p.char("cow", joints=2)` gives her the simpler ones, hip and one knee, all through the film. Body, speed and where every hoof stands are the same in both, so it can be changed at any time; bends, jumps, `Rider` and the camel that lies down work in both. All other mobs and all young ones have two joints; `joints=3` is an error there.
- With three joints a mob shows its own plain legs wherever it goes with `stiff=True` or `stiff="rock"` and where you pose a leg by hand, and all the time if something hangs on a leg, or a leg wears a picture of its own or follows a `Stiff`. For a leg in a pose, key the mob's own (`horse["left_front_leg"]`). The project file gets about twice as big.
- **Stiff legs as in the game: `ride(horse, 12, (300, 0), "gallop", stiff=True)`**, for every mob that `ride` takes. The legs stay straight and only swing from the hip, right hind with left front (a camel's by side), the body stays level, and the feet slide, all as in Minecraft. The speeds are the game's own too: `pace(horse, "gallop", True)` (polar bear 7.3 units, horse 6.5, wolf 5.9, cow and goat 4.7, llama 4, camel 3.8, chicken 3.6, pig 2.9). The mob sets off and stops within a few frames, and its legs swing out after that; the frame `ride` gives is when they are straight again. Riders, step sounds and going over from one gait or way into the other work as usual.
- **Straight legs under a lively body: `stiff="rock"`**, for the same mobs as `stiff=True` without ravager, strider and hoglin. No knee bends for the whole ride; a leg that must get shorter slides up into the body. The body does the work: it leans from side to side in a walk, bounces in a trot, and in a gallop first the rump goes up and then the shoulders. The feet stand still on the ground, and the speeds are the usual ones: `pace(cow, "gallop", "rock")`. The camel bounces less for its size, and the chicken waddles in every gait. All three ways can follow each other in one ride; out of the usual way the knees get straight within the first stride or two. When a pig's hind leg slides up, it shows a little behind its rump.
- **Jumps**: every mob that `ride` takes, with whoever rides it, in all three ways. The point is the middle of what it jumps over. As it is, it clears a fence, 16 units high and 4 deep; a block is `jump(horse, end, (300, 0), deep=16)`, something higher `high=24`. It jumps no higher than it has to, at the speed it has, and nothing touches the fence. With an error it says how high it can, how much way it needs, or that the point is not straight ahead. The usual way: a horse gathers itself, lifts its front, pushes off with both hind legs, folds the front ones, puts its nose down and lands on one front leg after the other; the rider rises, folds forwards, gives the reins and sits down again. `stiff="rock"`: the same with straight legs that slide into the body. `stiff=True`: as in the game, level, up and down fast while the legs go on.
- **How high and how long a jump is**, in a gallop: the most it gets over, the way it needs before a fence, and how far behind it the next ride begins: horse 34, 128, 64; camel 35, 149, 85; llama 33, 140, 69; cow 35, 138, 67; wolf 32, 102, 55; polar bear 33, 94, 49; ravager 29, 98, 45; strider 28, 93, 45; goat 32, 82, 45; hoglin 26, 82, 38; pig 31, 71, 43; chicken 27, 63, 35. In a trot all get over a fence, but in a steep hop of more than a second, and only horse, camel, llama, cow, strider and ravager over a whole block; a goat then throws its horns against its rider's chest. From standing or out of a walk: a few strides of `trot` first.
- `on="mob/horse/soft"` or `"mob/pig/step"` puts the mob's own steps on every landing, `on="grass"` the ground's. After a jump the first one is louder, and a horse has the game's own sounds for jumping and landing.
- A spider has eight legs: `cycle(spider, 0, (200, 0), 2.6)`, 2.6 units a frame, which is a run in the game. Its feet stand where they land and no leg crosses the next one. With `stiff=True` they are straight and row like oars, as in the game, and the feet slide. A list of points works here too, with bends of at least 10 times the speed; it doesn't lean. For other mobs `cycle` plays Mine-imator's own walk, where the feet slide. A zombie that carries somebody walks with `walk` or `run`.
- A sword, a bow or a wave: `Rider(who, mount, free=("right_arm", "left_arm"))`, then key those arms. A bow drawn: right `rot_x=-90, rot_z=6`, left `rot_x=-90, rot_z=-28`. `lean=10` bends him further forwards.
- Getting on: hands on the saddle, left foot into the stirrup, up, the right leg over the horse's back, down into the seat; getting off is the same backwards. Without `on` he sits there from the start, without `off` to the end. The horse looks round at him by itself. It shows best from the horse's left side: with `rot_z=-90` that is the side of a camera at +Y. A horse only with a saddle, every mount in its own size, and riders with legs as long as a player's: no babies.
- **Getting on the others, each in its own way**; off is the same backwards, and each stands still until `takes(mount)` frames are over.
  - Camel: it lies down for him, front knees first, he swings his leg over between neck and hump, and it gets up rump first, so that he is thrown forwards and then back. When he gets off it lies down again and stands up without him. Two get on together, in the same frame; or the second one after the camel is up, then it lies down once more. It has to have stood up before the next `ride`.
  - Pig: hands on its back, a leg over its rump, down with a bump. It looks round at him and sinks in the knees. A wolf does the same.
  - Strider: a jump, he pushes himself up with both arms, a knee up, a turn, down on flat legs. It staggers under him, and its hair flies up.
- Side by side they need a lane each, 20 units apart (ravager 26, spider 38), or the faster one rides through the other.
- Ravager, strider and hoglin have no knees, as in the game: stiff legs that swing only from the hip, right hind with left front. Lifted like a horse's, their feet went into their own bodies and faces. Their steps are short, so they are slower than a horse.
- A camel moves both legs of one side together, as in the game, so front and hind legs never meet under its belly.
- Not made: getting on and off a cow, llama, goat, polar bear, hoglin, ravager, chicken, spider, zombie or a horse without a saddle; a spider that jumps, happy ghast, nautilus.

### Calm poses: wave, sit, carry, sleep (poses reel)
```python
act(steve, 24, "wave")                                # reached at frame 24, begun 8 before, and held until the next one
for j in range(6):                                    # a pose is dead without a small movement
    steve["right_arm"].key(27 + 5 * j, "easeinoutsine", bend_angle_x=(60, 14)[j % 2])
act(steve, 70, "stand")
```
- wave, point, think (hand on the chin), scratch (the back of the head), look_up, shrug, hips (hands on the hips), behind_head (hands behind the head), cheer, dance, push, carry, sit, sit_floor, open, torch, sleep, climb. The right arm acts; `act(steve, 24, "wave", "left")` is the mirror image. For the bodies `act` works for, in any size.
- A wave reads from the front. Up to 15 degrees off it, to either side, the hand stays clear of the head (1 block aside at 4 blocks' distance). At 30 it touches the head at every bend and still reads. From 45 on it looks like scratching his head; from the side the near hand covers the face, and the far one is behind the head.
- To keep them alive: `dance` right and left in turn every 11 frames; `cheer` with small jumps (`key(pos_z=6)`); `push` with `rot_z` 1 and -1 on the body every 2 frames; else a turn of the head after a second.
- `carry` and walk: `act(m, 0, "carry")`, the load as a child of `m["body"]` at `(0, 10.5, -1.5)`, then `walk(m, 8, to, free=("right_arm", "left_arm"), home="carry")`.
- `sit` is for a slab or a stair behind him: its front edge 2 units behind his middle (a slab at y -10 when he looks to +Y). His feet hang.
- `open`: hands on the lid of `chest = p.special("chest").at(x, 17, 0, rot_z=180)` before him. The lid is `chest["top"]` and `chest["lock"]`, both `rot_x=-70` when open; the arms go up with it to `rot_x=-62, bend_angle_x=66`.
- `torch`: `p.block("torch", parent=m["right_arm"]).at(0, -3, -8.6, rot_x=90)` stands in his fist, with fingers or without. It gives no light: add a `p.light()`.
- `sleep`: on his back on a bed, `p.block("bed", color="red", part="head").at(x, -24, 0)` with the pillow away from +Y; he stands at its foot, at `(x, 0)`. Lie him down in a cut: `place(m, 48, (x, 0), pose="sleep")`.
- Up a ladder: `climb(m, 24, 40)`, 40 units in 48 frames, down with -40; `home="stand"` at the top. The ladder is in his own block, `p.block("ladder", size=(1, 1, 5), facing="east").at(x, 0, 0)`, the wall at y 16.
- His arms are short: a hand reaches the chin, the brow and the back of the head, not the top of it.
- A body part can't be stretched: `sca_z` on an arm did nothing. Endless arms are thin blocks on a `folder` at the shoulder, with the real arms hidden.
- An own one: `POSES["bow"] = dict(root=..., ...)`, written like those in `moves.py`. Feet are `(forwards, up, out to the side)`, the knees follow.

### Hands (hands reel, test fight)
```python
from mineimator import Hands
h = Hands(steve)                                      # after skin and place are set
h.pose(24, "point", "right").pose(60, "fist")         # one hand or both; reached 4 frames later (over=)
h.hold("right", p.item("diamond_sword"))              # the hand closes round the handle, blade square to the arm
h.hold("left", p.item("golden_carrot"), size=.5)      # food and small things
h["right"].key(70, rot_z=-90)                         # turns the hand at the wrist
```
- The end of the arm is cut off the skin and comes back as a palm with four fingers and a thumb in the skin's own pixels, sleeves and hooves too.
- Styles: `block`, the standard (fingers as wide as the arm and one pixel thick; shut, it is the arm's own square with a hole for a handle), and `spread` (gaps between the fingers). A thin arm like alex's gets a thinner hand with shorter fingers. `fingers=3`, or `1` for a mitten.
- `longer=1`: arms one pixel longer (0 to 4), with more forearm above the hand. `hold`, `both`, `press`, `Stiff`, `Rider` and `check` know it. Angles stay as they are, so the hand goes 1 further: stand 1 further away for `press`, and 18.8 instead of 17 apart for a handshake. A bite in the same place: `rot_x=-46, bend_angle_x=76, rot_z=28`. `ik_target` still counts with Minecraft's arm.
- Poses: relaxed, open, fist, point, grip, thumbs_up, claw, two; `press` through `hands.press()`, see "Limbs that reach". An own one is written like those in `HANDS`. `relaxed` is as solid as Minecraft's own arm, with the lines of the fingers on it; `open` and `claw` are for a gesture, not for resting.
- `tilt=15` in `hold` leans the blade forward.
- **One sword in both hands** (reach reel, impact reel): key only the sword; arms and wrists follow by themselves and both fists stay shut around the handle, in every frame.
```python
sword = Hands(steve).both(p.item("diamond_sword")).at(0, 7, 18, rot_x=-45)       # a guard clear of the face; rot_x: 0 points the blade forward, -90 up
act(steve, 60, "slam")                                # the body moves, and the sword with it
sword.key(40, "easeinoutsine").key(46, "linear", pos_y=7.5, pos_z=21, rot_x=-70, rot_y=90).key(51, "easeinoutsine", pos_y=7.5, pos_z=23.5, rot_x=-94).key(57, "easeinquad", rot_x=-99)
sword.key(60, "easeoutsine", rot_y=0, pos_y=7, pos_z=18, rot_x=-42)
```
  - Its place counts from the ground under him as if he stood upright. His arms are short: 5.5 to 7 before him and 17 to 25 high can be reached, less far the more the blade leans back. Out of reach, `save` says at which frame and by how much.
  - **Nothing in his mouth:** a weapon inside the head or the chest is refused by `save`, with the frame. Hold it 7 before him and lean it forward. Raised, roll it flat to the front with `rot_y=90`, or the guard goes through the forehead.
  - `check` measures the end of a straight arm, not the turned hand: with the sword held high it may report a hand in the head by up to 2 units. Look at that frame.
  - `until=90` gives the arms back to your own keys after that frame.
- A handshake: 17 units apart, both right arms `rot_x=-76, bend_angle_x=10, rot_z=24`. Look at it from above too: hands that pass each other look joined from the side. A bite: `rot_x=-60, bend_angle_x=58, rot_z=28` for the right arm, for the left one `rot_z=-28`; the hand stops in front of the chin.
- Not for villagers, witches and wandering traders (crossed arms) and not for old 64x32 skins: both say so. With a texture pack the arms keep Minecraft's own skin.
- A picture for one body part (`TEXTURE_OBJ` in its keys) has to be a resource of type `skin`; Mine-imator ignores a `texture` there without a word.

### Hair and clothes (wear reel)
```python
from mineimator import Wear
Wear(alex, "long hair")                               # after the skin is set; nothing to key
Wear(alex, "cape", "#3B6E8F")
Wear(steve, "scarf", wind=(45, 10))                   # a wind to the right, in units a second
```
- Pieces: `hair` (the skin's own hair as thick locks), `long hair` (goes on down the back), `ponytail`, `cape`, `scarf`, `coat` (a tunic with a belt; without a color it goes on in the shirt's own pixels).
- **They swing by themselves.** `p.save()` works out how they move from what the mob does: they trail behind a runner, whip round in a hook, sway a little when nothing happens, stay outside the body and come along at a cut. After a cut a standing mob's clothes hang still, and a runner's already fly behind. So put everything on before `save()`, and never key it yourself.
- Hair needs a player, with any skin that has hair; all nine of the game were looked at. The other pieces fit everything with an upright body and a head, a creeper too. Not cows and other bodies that lie.
- One item takes about half a second to paint and one second per 600 frames.
- A mob that rides along a `path` or on another mob does not feel that movement. Arms do not push the clothes away.
- Built like the makers' tutorials do it: strips two pixels high, each hanging on the one above and bending in its own middle. Own hats and stiff things: `p.mesh` or `p.model` with `parent=steve["head"]`.

### Blocks (shots 1, 2)
- One call makes a box: `p.block("wool", (x, y, z), (3, 2, 1), color="red")`.
- Variants are settings: `planks`/`fence`/`slab`/`stairs` take `variant="oak"`, `wool`/`concrete`/`carpet` take `color=`. A wrong name or value stops with the list of allowed ones.
- Fences: `north=True, south=True` for a run along Y, `east=True, west=True` for one along X.
- Stairs: `facing="east"` puts the back at -Y, so a mob sits facing +Y. `north` puts it at -X, `south` at +X, `west` at +Y.
- Lift carpets and floors by .02 where faces would touch, so they don't flicker.
- **A thin line of green, pale or dark dots along the edge of a row of blocks**: the camera stands still, looks straight along X or Y, and that edge falls exactly on a row of pixels. The land is fine. Move the camera up or down by .1 to .3 units. It depends on the size of the picture: look at a frame of the draft and of the final.

### Ready-made places (R1 to R4)
- `p.scenery("Hamlet", parent=st).at(0, 0, 0)`. Mine-imator ships 89, in its `Schematics` folder. Seen: Hamlet, Forest, Graveyard. A path to your own `.schematic` or `.nbt` should work too, not tried.
- They can stand straight on the default ground. Hamlet is about 72 by 33 blocks: a camera at `(0, 700, 330)` looking at `(0, 0, 40)` shows most of it.

- Hamlet's street, for a Short (`village_kick.py`): the gravel runs along Y at x = -168, ground top at z = 32, poles at x = -240, a garden fence at x = -128. Blue sky and blue fog give Anvey's look. Check for leaves close to the camera.
- Forest has a few loose fence posts high in the air: keep the camera from looking up more than about 24 degrees.

### Real Minecraft worlds (yard fight, `world` version)
Java worlds only. Bedrock saves are stored differently: convert them to Java first, for example with Chunker (not tried).
1. See the land: `python -m mineimator.world_map <region folder> map.png`. The region folder is `<world>/region`, or `<world>/dimensions/minecraft/overworld/region` in newer worlds. Zoom with `x z size`.
2. Copy the part you want: `python -m mineimator.world_map convert <region folder> worlds/<name>/region x0 z0 x1 z1`. **Needed for worlds from 26.3 and up**: opened directly, they crash Mine-imator. It keeps the blocks but drops signs' text, chest contents and mobs. 26.3 leaves out normal block settings, so logs lay on their side at first; `mc_defaults.json` (the game's own list) puts them back.
3. `p.world("worlds/<name>/region", (x0, y0, z0), (x1, y1, z1), origin=(x, y, z), turn=0)`: positions as on the F3 screen. Block `origin` lands in the middle of the scene; `turn` swings the land round it (0 looks north, 90 east, -90 west).
- 316 x 158 x 300 blocks loaded in about 3 s and exported as fast as a small set.
- **Never let a set float.** Real ground is never flat, so level the place first (see the start of `yard_fight.py`):
  1. `land = Land("worlds/<name>/region")` (or `Land.flat(x0, z0, x1, z1, top)` for a meadow without any world), then `land.best(xs, zs, half, turn)` lists the spots where the least soil has to move. It avoids water, trees and bare rock. Stay 40 blocks or more from the edge of the copy.
  2. `h = land.level((x, z), half=(14, 12), turn=turn, blend=20, clear=(10, 9))` makes that rectangle flat and runs it out into the land over 20 blocks. `half` covers everyone who stands there, `clear` is the built floor (no plants). Soil goes on top, so no stone shows; trees in the way are taken out whole.
  3. `land.save("worlds/<set>/region")`, then `p.world(..., origin=(x, h + 1, z), turn=turn)`. Height 0 of the scene is now the top of the grass, and a floor of blocks with its top at .02 lies flush in it.
- **A path and farmland are one unit lower than grass** (drawn 15 of 16 pixels high). Grass is at 0, so whoever stands on a path is at -1. When nearly everybody is on the path, raise the land by 1 instead, `origin=(x, h + 1 - 1/16, z)`: 0 is then the path, and those on grass go up to 1 with it. `check` reports who floats. Soul sand and mud are drawn full height: 0.
- **Minecraft's own structures** (arena fight), after `level()` and before `save()`. `python -m mineimator.structures village` lists the names; they come out of the Minecraft on this PC.
  - One piece: `place(land, "village/plains/houses/plains_small_house_1", (x, z), turn=1)`. It stands on the ground with dirt under it.
  - A whole one, put together by the game's rules: `grow(land, "village/plains/town_centers", (x, z), seed=0, reach=45, step=5, keep=[(x0, z0, x1, z1)])`. `keep` holds places to stay out of, `reach` is how far it may spread, `step` how uneven the ground under a house may be. Another `seed` gives another village.
  - Other start pools: `pillager_outpost/base_plates`, `trial_chambers/chamber/end`, `bastion/starts`, `ancient_city/city_center`. Give the last three a height `y`. All were put together without errors; the plains village and the ancient city were seen in Mine-imator.
  - The ancient city comes **without its cave**. Take `Land.blank(-144, -144, 144, 144)`, fill it with deepslate, carve out a room about 125 blocks in radius and 40 high with an uneven roof, turn patches of the open faces into sculk, then `grow(land, "ancient_city/city_center", (0, 0), y=64, seed=4, depth=7, reach=110)`: about 85 pieces in 2 seconds. An avenue leads to the portal frame in the middle and has holes to mend where somebody stands. Sunlight can't get in.
  - Not possible: whole mansions, temples and strongholds (the game's program builds those). Their pieces, where there are any, work with `place`.
- **Own buildings** (`arena.py`): `land = Land.blank(x0, z0, x1, z1)`, then `land.b[y - land.y0, z - land.z0, x - land.x0] = land.id(state("oak_stairs[facing=east]"))`. Save it as its own small world and add it with a second `p.world(...)` at `turn=0`: the building keeps straight to the scene while the landscape turns freely. Take the land's top layer away where the building has its own floor, or the two flicker.
- **A set inside the land** (knocking lesson): with the landscape turned by a quarter (`turn=-90`), `stamp(land, set, (x, y, z), turn=3)` writes the building into the land itself. No seams, no flicker. Things that must vanish, such as the house, stay a world of their own: show and hide it with `.key(f, "instant", visible=...)`.
- **Players, villagers and witches are drawn at `sca_x=sca_y=sca_z=.9375` in the game**; Mine-imator shows them full size. A villager is then 34 units high and his head sticks into the wall over a 2-block (32 units) door. Set the scale.
- A door that opens: two `p.block("door", half="lower"/"upper", facing="north", hinge="right")` in a folder that sits on the hinge; turn the folder with `rot_z=-92`. A second folder at the foot of the door, `rot_y=90`, makes it fall in. `facing="north"` here looks to the right of the picture.
- A mob that only acts later: key all its parts at frame 0 and again just before it starts, or it drifts slowly into the first pose.
- **Exporting without the screen**: `python -m mineimator.background "Mob knocking" scenes/x.mp4 [draft]`. It runs its own Mine-imator on a second Windows desktop and presses the buttons with window messages. Same picture and sound as an export by hand. It never overwrites a video. `draft` makes it small (960 on the long side) with plain light and all sound, about ten times as quick: for notes, before the full quality. The `mineimator` tools do the same and keep Mine-imator loaded between calls; `preview` shows chosen frames as one picture. Both work on a copy, `_hidden.miproject`, so the project itself is never touched.
- **Render only one shot**: put `region_start` and `region_end` (both included) in `p.data["project"]["timeline"]`; the export box then does only those frames. `python mob_knocking.py 1920 1080 348 397` is the enderman shot, about a minute.
- Tall mob behind a low door: crouch him, don't sink him into the floor. `CROUCH` in `mob_knocking.py` has the angles; tilt the `mouth` part back, not the `head`, because the head hangs on it.
- A villager's folded arms are 15 units wide and an open door leaves 13: `villager["arms"]` with `sca_x=.8`, standing 1.6 away from the door.
- Dark mobs in a dark room: `emissive=1` on the head makes the enderman's eyes show.
- `end` of `p.world` is left out itself: go one block further, or the last wall is missing.
- 43 spectators made the 1080p export take about 5 minutes instead of 2-3. The 27 s lesson took about 11.
- Open with a high shot that swoops down, so people see the place first.
- Turn the flat default ground off (`bg_ground_show=False`), and use fog (`bg_fog_distance=5200`) to hide where the box ends.
- Mountains look right from 150 blocks or more; closer, they fill the picture. From low down, grass slopes look brown, because you see the dirt sides.

### Texture packs (yard fight)
More, with mods, own models, posters and own worlds: `guide("mods")`, the file MODS.md.
- `p.pack("some pack.zip")` just before `p.save()` puts a Minecraft resource pack on every mob, block, item and place. Shapes, sky and particles keep their own look. The `Face` pieces fit it as they are.
- Bare Bones gives the plain "Mojang trailer" look: solid leaves, flat colors. Its license is "all rights reserved" and the author asks people to write first for commercial use: fine for tests, get permission before posting a video that earns money.

### Faces (village kick, yard fight)
- `f = Face(mob, "#6E9859")` covers the painted face with moving eyes, brows and mouth; the color is the skin's. Works on human and zombie heads.
- `f.pose(frame, gaze=(0, -.6), lids=.5, brow=25, eyes=1.2, mouth=(4, 2))`: brow above 0 is angry, below 0 worried. Give only what changes; repeat a pose to hold it.

### Painted faces (face reel, face reel animals)
Python paints the whole face and lays it on the head. For close-ups, talking and big feelings; the cubes of `Face` keep the old blocky look.
```python
from mineimator import PaintedFace
f = PaintedFace(villager)                       # after skin and place are set; PaintedFace(villager, "anime") for a style
f.pose(24, "scared").pose(60, "smug", gaze=(-1, 0)).blink(80)
end = f.say(90, "Nice weather today.")          # mouth shapes, 2 frames a sound; gives the frame after the last one
f.pose(end, "laugh", over=6)
end = PaintedFace(cow).voice(120, "minecraft:mob/cow/say1", .8)   # plays the sound, the mouth opens as far as it is loud; own recordings too
```
- **Without a style every mob has its own eyes and mouth.** They keep the place, colors and shape the mob has in the game, only bigger: bar pupils for the sheep, slits for cat, fox and dragon, beads for panda, axolotl and polar bear, heavy lids for cow, squid and turtle, eight red eyes for the spider. The creeper keeps its own mouth, the snow golem's is made of coal, and enderman, blaze, iron golem, breeze, allay and creaking have none until it opens.
- What a mob doesn't have it doesn't get. The warden has no eyes: its mouth and feelers show the feeling. An endermite has only its glowing red patch. A ghast keeps its eyes shut (red ones open in anger and fear).
- **Animals keep their snout or beak**, and a small jaw opens under it (`f.jaw`); wolf, cat, fox, polar bear and bat have teeth in it. Ravager and ender dragon open the mouth they have, the spider spreads two fangs. Bee, squid, guardian and endermite have no mouth. Their feeling is all in the eyes, so help with head, ears and body.
- At height 0 these hang into the ground, face or legs first: phantom, axolotl, dolphin, vex, allay, bat (1 to 2 units), guardian 4, squid 17, happy ghast 26, ghast 49. Lift them at least that far with `.at(x, y, z)`; what flies looks right a block or more up.
- Turtle and dolphin have their eyes on the sides: show them from the side or half turned.
- Styles, the same for every mob: `pixel` (Minecraft's own grid), `block` (square white eyes, a tall pupil on the nose side, brows that stand out of the head: what most face rigs look like), `cartoon`, `anime`, `comic` (big white eyes), `dots` (cute and small), `horror` (black sockets, fangs), `screen` (a glowing robot face). One style per film, or one per character on purpose.
- Feelings: neutral, happy, laugh, excited, love, proud, relieved, smug, sly, evil, sad, cry, worried, scared, shocked, surprised, angry, furious, disgusted, bored, sleepy, thinking, dizzy, dead.
- Add or change single values: `left` and `right` (how open its own eyes are; `left=0` winks), `low` (lower lid), `pupil`, `gaze=(right, up)`, `brow` (degrees, + angry, - worried), `lift`, `cock` (one brow up), `smile` (-1 to 1), `open`, `wide`, `skew`, `teeth` ("", "top", "clench", "sharp"), `tongue`, `eyes` ("happy", "squeeze", "cross", "heart", "star", "spiral", "line"), and `blush`, `tear`, `sweat`, `vein`, `shade` (0 to 1). `pose(f, open=.8)` without a feeling keeps the rest.
- The pose starts at its frame and is reached `over` frames later (4; 0 is at once). Frames only go forward: write the face of one mob in the order of the film.
- Works on 49 of the 68 mobs and on player skins (`skin=`). A snow golem needs `p.char("snow_golem", pumpkin="false")`. With a texture pack (`p.pack`) the painted front keeps Minecraft's own picture of the mob; take the cubes there. Not on fish, parrot, horse, llama, camel, wither (no head of their own) and goat, frog, hoglin, sniffer, armadillo, nautilus (eyes on top or on a tilted head): those say so.
- `PaintedFace(mob, "anime", iris_color="#2E8B57", brow_color="#5A3A1A", y=4.2, mouth=1.2)` changes the style for one character (`STYLES` lists every measure). `clean=False` leaves a beard on. `skin="#B07B62"` helps when a mask was taken for skin.
- `PaintedFace(steve, jaw=True)`: the chin goes down with the mouth. People, zombies, skeletons, villagers and their kin, in every style but `screen`.
- `PaintedFace(steve, depth=True)`: eyes and an open mouth are holes in the head, and blocky lids stand out and move with the feeling. The eyes turn square with it, as round ones look wrong under square lids; colors, places and sizes stay. Same mobs and styles as `jaw`, and all piglins, which keep the jaw under their snout; not together with `jaw=True`. Looked at on Steve, Alex, Kai with hair, zombie, skeleton, villager and the five piglins. An open mouth stays below the eyes, with some face between them. Best in close-ups; from far away nobody sees the difference.
  - In a close-up in which the sun only grazes the face, the shadows of lids and brows turn into jagged smudges, in high quality only. For that mob: `for _, *pieces in face.bars + face.lids: [piece.set(shadows=False) for piece in pieces]`.
- Without `depth` it is one flat picture: turned 50 degrees away it still reads, from the side there is nothing to see. Turn the head to the camera for a feeling.
- A villager's nose hides the middle of the mouth, so talking shows at both sides of it. A creeper or player talks better in a close-up.
- Every new picture is a small file in the project (about 27 KB). The face reel, 27 mobs and 415 pictures, builds in 11 s.

### Other skins (R18)
- `p.char("human", variant="alex", type="slim")`: Minecraft's own nine players: steve, alex, zuri, sunny, noor, makena, kai, efe, ari. `type` is `"wide"` (arms of 4 pixels) or `"slim"` (3). Steve looks wrong with thin arms.
- `p.char("human", skin="me.png")` takes any player skin. Thin arms are seen in the picture itself; say `type="wide"` or `"slim"` if it guesses wrong.

### Limbs that reach, and routes (R15, R16, reach reel)
- `steve["right_arm"].key(0, ik_target=ball)`: the hand follows the object `ball` and the elbow bends by itself. Works for legs too. Out of reach (an arm and a leg are 12 long), the arm just points at it. In the very first frame of an export the limb still hangs as without it: begin one frame earlier and cut that one off.
```python
hand, elbow = p.folder("hand", steve), p.folder("elbow", steve)              # folders are never seen; right is -x, left is +x
hand.at(-6.5, .5, 14.5), elbow.at(-30, -6, 18)                                # a hand on the hip, the elbow out to the side
steve["right_arm"].key(0, ik_target=hand, ik_target_angle=elbow)
```
- `ik_target_angle` is where the elbow or knee points; the hand stays where it is. Without it the elbow hangs down and the knee points forward, which is right for most moves. Needed for hands on the hips and behind the head (hand `(-4.5, -5.5, 28)`, elbow `(-30, 0, 26)`). Not in one line with shoulder and hand, or the elbow goes anywhere; for a knee keep it in front of the leg.
- Lead a hand round the head and body with a key out to the side, `(-12, 1, 24)`: it takes the straight way otherwise, right through them.
- **Two layers** make a stiff move lively: `life = p.folder("life", hand)`, the arm follows `life`. `hand` gets the plain keys, `life` starts and ends at 0 and adds the rest: 5 back in the 7 frames before the start, 4 up halfway, 1.5 too far at the end, back to 0 within 11 frames. The plain poses stay exact.
- **Both hands on one sword:** `Hands(m).both(...)`, see Hands. It needs no `ik_target`.
- **Reaching with a straight arm or leg** (stiff reel), the look of old block animations: the limb stays on its target and never bends, whatever the body does.
```python
from mineimator import Stiff
brow = p.folder("brow", grubb["head"]).at(-1.3, 4, 4.6)      # any object, or a folder that hangs on a moving head or a crate
hold = Stiff(fenn, "right_arm", brow, 20, 96)                # swings there in 6 frames (over=), and from 96 on back to its own keys
```
  - Nothing to key, `p.save()` works it out. It starts on frame 0 too, and at a cut: begin 6 frames before it. Own keys outside that stretch, bent ones too, stay as they were.
  - A straight arm has one length: the hand touches what is 10 from the shoulder, a foot what is 12 from the hip. After `p.save()`, `hold.miss[40]` says how far the target is from the hand at frame 40 (below 0: the hand goes through it). Move the mob until it is near 0.
  - **A hand against something** (stiff reel, shot 2): `hands.press("right", 14, 100)`. The arm keeps its flat Minecraft end and four fingers stand up at its front edge; no palm and no thumb, they stick out under it. `turn=0` for an arm that points out to the side. An `open` hand goes right into what it touches.
    - Let the fingers go (`last`) about 8 frames after the arm (`Stiff`'s `last`), or they swing through the face.
    - `check` does not see a hand in somebody else's face. After `p.save()`, `hands.into("right", grubb, "head", range(20, 96))` gives how deep the worst finger is and in which frame: below .06 is a clean touch.
    - The more the arm points aside or up, the further a corner of its end reaches: 10 + 2 * (aside + up) / 10 units from the shoulder. Keep the head that is held level (its turn the reverse of the body's) and let the body work behind it.
    - A hand covers half a face. Put the spot 1.3 to the side away from the camera: one eye and the teeth stay in the picture.
  - The arm goes the shortest way. For a target high above or behind, lead it round with a target that moves.
  - Good for holding somebody off, pushing a crate, pointing at what flies past. For hips, a chin or a bite the elbow has to bend: `ik_target`. A limb can have one or the other.
  - Seen from the side, somebody who looks to the right shows his **right** arm, one who looks to the left his left one: Mine-imator's world is a mirror.
- On frame 0 of a film the arm does not reach yet: pose it by hand there too, or start one frame later.
- `route = p.path([(x, y, z), ...])`, then `pig.key(f0, "linear", path_obj=route, path_offset=0).key(f1, path_offset=420)`. The offset is distance along the route in units, and the pig turns with the curve.
- Keep the traveler **out of the path's folder**, or the folder's position counts twice and it ends up far away.

### Running and hitting (R27, R28)
- Run from the tutorial: legs ±20 swapped every 10 frames, arms ±40 with elbows at 25, body leaning 10; halfway, the leg coming forward bends 50 and lifts 3. It is softer than the stiff run above.
- Punch: 10 frames of wind-up (body turned -35, fist back), 4 frames to the hit, hold 6, 14 back. On the hit frame the other one starts a 13-frame `hop` backwards with body and head thrown back, and the camera shakes for 6 frames.

- Whole fight, copy `yard_fight.py`: bodies first, then arms and heads, then legs, then the camera.
- With the camera at +Y, a swing with the **far** arm turns the chest and face to us; with the near arm they turn away. For a character facing +X that is a negative body `rot_z`, facing -X a positive one.
- A hit reads best with the pose held 3 to 4 frames, a shake of 6, and the next move only after that.
- A flip: turn the whole character with `rot_x` and move the feet round the middle of the body (see `flip`).

### Items and held things (shot 8)
- An item of your own: `p.item("ember", image="ember.png")`, a square picture, see-through around it, 16 x 16 like the game's. A blade has its handle in the lower left corner; `hold` and `both` take it too.
- **Another picture in the middle of a shot** (item reel): an empty bucket is full, a bow is drawn, a cake is eaten.
```python
pail = p.item("bucket").at(0, 0, 0)
pail.key(24, "instant", item_name="water_bucket")     # full in frame 24, its thickness too
clock.key(0, "linear", item_name="clock_00").key(70, "instant", item_name="clock_32")      # the hands run from noon to midnight
cake = p.item("cake", image="bites.png", sheet=(4, 1))  # your own: 4 pictures side by side in one file, in 1 row
cake.key(30, "instant", item_slot=1)                  # counted from 0, from the upper left, as you read
```
  - **`"instant"` on every key with a name.** With any other ease Mine-imator runs through its whole list of items up to the next name, a new one in every frame. The package refuses that, and names that don't exist, which would be a diamond sword. Only pictures with numbers that are neighbors may run: `clock_00` is noon, `clock_16` sunset, `clock_32` midnight, `clock_48` sunrise, and after `clock_63` begin again with `"instant"`. The sky that fits goes from `bg_sky_time=0` to 180. A compass (`compass_00` to `compass_31`) is numbered the same way, not tried.
  - To move it at the same time, key the hand or a folder it is in, not the item itself.
  - A bow at the speed of the game: `bow = held(stray, "bow")`, then `bow_pulling_0`, 16 frames later `bow_pulling_1`, 6 after that `bow_pulling_2`, and `bow` when he lets go. Arms: right `rot_x=-90, rot_z=6`, left `rot_x=-90, rot_z=-28`. The arrow that flies is an item of its own, `p.item("arrow")` with `rot_y=-45` for one that flies to the right.
  - **The grip stays the one of the first thing.** Sword, axe and pickaxe can take each other's place, in `held` and in `hold`. A sword that becomes a bow, a fishing rod, a bucket or an apple sits wrong in the hand: take a second item and change `visible` in the same frame.
  - A sheet begins with its first picture, without a key. `"linear"` from `item_slot=0` to the last number shows all pictures for the same time; the last one comes with the second key. An empty picture at the end is how the last bite disappears. All pictures are the same size, and the package refuses a sheet that does not divide evenly.
  - Right in the same frame with a texture pack, with `glint_mode`, `alpha` and on something that was hidden before. Drafts show it, and a frame rendered alone is the same as in the whole film.
- **A bucket that hangs upright from a fist**, whatever the arm does: a folder in the hand that goes along but does not turn. `x, z = hands.grip["left"]`, `p.folder("upright", hands["left"]).set(inherit={"rotation": False}).at(x, 0, z)`, and the bucket in it `.at(0, 0, -9.8, sca_x=.7, sca_y=.7, sca_z=.7)`. Close the fist with `hands.pose(0, "grip", "left", over=0)`.
- Held in a fist: `Hands(...).hold(...)`, see Hands. **Without fingers: `held(steve, "diamond_sword")`** (`from mineimator import held`; `"left"` for the other hand) holds it exactly as the game does: tools, spears, rods and sticks with bait, bows with the arm between string and wood, `crossbow_standby`, food. Not a trident or a shield, which have a shape of their own in the hand. A spear has more ways, see below. What you hang on an arm yourself counts from the elbow, 4 units under the shoulder, and turns around the middle of its lower edge.
- **The ways to hold a spear**: `spear = held(husk, "iron_spear")`, then `wield(spear, 0, "rest")`, `wield(spear, 40, "charge")`, `wield(spear, 90, "rest")`, `wield(spear, 96, "stab")` (`from mineimator import held, wield`), in time order, for a rider or on foot.
  - `"rest"` points up at a slant, `"charge"` is level and points forwards with the blade lying flat, `"stab"` draws back, thrusts and comes to rest by itself. It keys the spear and the arm that holds it, with the angles and times of the game; the other arm is yours. It returns the frame when he is there: iron is level after 15 frames and home from a stab after 19, wood and stone are slower to level and quicker to stab, netherite the other way round.
  - Two more, from pictures of riding zombies and not from Minecraft 26.3, reached in 6 frames: `"low"`, the arm hangs and the spear is level beside the hip, blade upright, tip next to the horse's neck; `"upright"`, the arm reaches forwards and the spear stands beside the head. The other arm looks right with `rot_x=0` for `"low"` and `rot_x=-80` for `"upright"`.
  - `"low"` is for a mount that stands or walks: in a gallop the rider leans forwards and the shaft dips into his thigh.
  - It begins at that frame; at frame 0 he holds it so from the start. Begin a stab from `"rest"`.
  - A rider needs `free=("right_arm", "left_arm")`, and the left arm `rot_x=-36`. On a horse without a saddle and on a camel the spear stays level in a gallop. On a saddled horse he leans forwards, and it dips by 11 to 23 degrees: `lean=-20` makes it level.
  - Drawn back for a stab on a horse, the tip is in the horse's shoulder for 3 frames: the angles are the game's own.
  - Who walks keeps the spear with `walk(husk, 0, to, free=("right_arm",))`. Not for fists from `Hands`.
- An open lesson book on the palm: `.at(0, 3, -10, rot_x=90, sca_x=.6, sca_y=.6, sca_z=.6)`.
- Special blocks (R20), empty air as a `p.block`: `p.special("chest")`, `boat`, `minecart`, `sign`, `lever`, `banner` (plain white), `armor_stand`, `piston`.
- Items (R19): `spin=True, bounce=True` for a floating pickup; `.set(glint_mode=1)` gives the purple enchanted shine.

### Color and look (shot 9)
- Flash white: `mix_color="#FFFFFF", mix_percent=.75`. Half see-through: `alpha=.4` and `.set(depth=1)`, or the sky shows in place of the set behind it (slimes have it already). Tint: `rgb_add="#800000"`. Darken (soot): `rgb_mul="#6A6462"`.
- `visible=False` hides an object and its parts.
- **Impact flash** (impact reel), for the one blow that decides a fight: one white frame, 6 frames of white figures on black with lines that run to the blow, then the colors again.
```python
ring = p.folder("ring")                               # both fighters are made in it, parent=ring, and nothing else
back = p.impact(cam, 82, ring, (3, 0, 20))            # the frame of the blow, and the point it lands on; the camera already has a key before it
act(zombie, back, "fall")                             # he flies only when the colors are back: until then everything holds still
```
  - The camera makes the colors, so skin, hands, faces and swords all turn white by themselves. The two are lifted into the empty sky for these frames, which is why the set is gone.
  - It lives on the outline: film from the side, with air between the two and the weapon against black. Seen from behind the zombie the sword was gone.
  - Leave the sword where it hit until `back`, then let it go on. The shake starts at `back` too, 6 frames.
  - `white=2, lines=16, push=.25` is slower and grander: three quarters of a second, and the camera glides a quarter of the way to the blow. The one who strikes has to stay down for as long: `*slam, stay, home = MOVES["slam"]; MOVES["held slam"] = *slam, (stay[0] + 20, *stay[1:]), (home[0] + 20, *home[1:])`. Once per fight, and never more than three flashes in a second: some viewers get fits from it.
- A picture (`texture_obj`) that changes on something hidden shows the old one for a frame when that is switched on. Change it in the same frame as `visible`.
- On a character's own row these reach all its parts.

### Text and shapes (shot 10)
- `p.text("TODAY", parent=room)` is white Minecraft lettering facing +Y, centered, about 5 units per letter. Turned 180 it reads mirrored.
- `face_camera=True` always turns to the camera.
- `p.shape("cube" | "cone" | "cylinder" | "sphere" | "surface")` is 16 units wide.

### Camera (shots 14 to 17)
- `cam.look(frame, src, dst)` also stops the camera from spinning the long way round between two keys.
- Cut: end each shot with a key marked `"instant"` on its last frame, and start the next shot one frame later.
- `cam_fov` changes the lens: 20 is a long lens, 90 very wide, the default sits between.
- Blurred background: `cam_dof=True, cam_dof_depth=<distance to subject>, cam_dof_range=20, cam_dof_fade_size=60, cam_dof_blur_size=.02`.
- Shake: `cam_shake=True, cam_shake_strength_x=3, cam_shake_strength_y=1, cam_shake_strength_z=3`. Set `cam_shake=False` on the next shot.

- Circle round a point (R17): `cam.orbit(f0, point, 90, 180).orbit(f1, point, 90, 450)`: distance, then angle (180 is in front). It must turn the camera as well as move it, which `orbit` does.

#### A camera that rides along (`tests/mobcam_reel.py`)
```python
plain = p.camera()                                    # first: it films whenever the others are off
ride = p.camera("ride", horse).key(0, "instant", visible=False)
ride.key(100, "instant", visible=True).look(100, (-9, -58, 62), (-3, 40, 26))   # from here the picture is its own
ride.key(180, "instant", visible=False)               # and here the plain camera is back
```
- It hangs on a mob, a body part (`zombie["head"]`), a boat or a folder, also a folder in a folder. `look` then counts from there: +Y is ahead of the mob, -X its right. One key is enough. It moves in the same frame as the mob, not one later.
- **On the mob as a whole the picture is steady**, also at a gallop and over a jump. This is right for nearly every shot: over the shoulder `look(f, (-13, -36, 38), (-2, 60, 20))`, behind a rider as above.
- On its body or head the picture sways as it does. A walker's head nods about 3 degrees and turns 5, to and fro: good for two or three seconds through someone's eyes. Running it is twice as much. Not on the body of a galloping horse.
- **Through its eyes**: `p.camera("eyes", zombie["head"]).look(f, (0, 0, 4), (0, 40, -4))` with `cam_fov=70`, as in the game. Arms show when they point forwards (`rot_x=-88`), so does a sword in the hand (arm at `rot_x=-62`). The heads of Steve, zombie and creeper do not show from inside. Those of a skeleton or enderman, a villager's nose, hair and faces with depth do: start at (0, 6, 4) for them. Without the sway: the same height on the whole mob, `look(f, (0, 0, 28), (0, 40, 20))`.
- **Circle round someone who walks**: `p.camera("round", steve).set(inherit={"rotation": False}).orbit(f0, (0, 0, 19), 74, 60).orbit(f1, (0, 0, 19), 74, 190)`. The circle does not turn with the mob, so `orbit` refuses a camera that does.
- **It goes along but keeps its side when the mob turns or leans**: hang it in a folder that does not turn, `p.camera("side", p.folder("still", steve).set(inherit={"rotation": False}))`. Setting this on the camera alone is not enough: its view stays, but its place still swings round with the mob.
- **Which camera films**: of all that are visible, the one made last. One on a mob goes off when the mob is hidden. If none is visible the film shows the free view; `check` says so.
- A horse leans in a bend and tilts the picture with it, 12 degrees in a tight one. Make the bend wide, or use the folder above.
- Let a walk start about 12 frames before the cut: the first step is a small jolt.
- Words that stay in the picture: `p.text("...", parent=cam)` a few units before the lens, with `rot_z=180`. They do not shake along with `cam_shake`.
- Lens, shake and blurred background work as on any camera. `impact` does not: cut to the plain camera before the blow. Do not hang a camera on something stretched in one direction only, the picture gets skewed.
- `check` works out where such a camera really is. On something that goes along a path, or on a part of a boat or another model, it cannot and says so; look at a preview there.

### Camera effects (R6 to R10)
| Look | Values |
|---|---|
| Brighter, richer (Academy) | `cam_light_management=True, cam_tonemapper=2, cam_exposure=2, cam_gamma=2.2` |
| Strong colors | the above and `cam_color_correction=True, cam_contrast=.1, cam_saturation=1.3, cam_vibrance=.3`. Nearly too much: halve it |
| Color burn | `cam_color_correction=True, cam_color_burn="#A8C8FF"` turns everything dark blue-green. Use a color much closer to white |
| Old film | `cam_vignette=True, cam_vignette_softness=.8, cam_vignette_strength=.8, cam_grain=True, cam_grain_strength=.3`. Grain .3 is heavy |
| Broken lens | `cam_ca=True, cam_distort=True, cam_distort_amount=.15`. Blurs the edges; hits only |

### Surfaces and glow (R11 to R14)
- **Light edges** (last shot of the second reel): a thin line of light along a figure's outline. Two spotlights close behind it, `(x - 20, -32, 42)` and `(x + 20, -32, 42)` for Steve, aimed at his chest, `light_range=70, light_strength=5, light_size=0, light_fade_size=0, light_spot_radius=50`, and `subsurface` on the figure.
  - The lamps must cast shadows (the default): with `.set(shadows=False)` nothing happens. With the sun behind hardly anything is seen either. Keep the range short, so that they light nothing but the figure and the ground at its feet. Seen **only in high quality**.
  - `subsurface=.3` to `.7` is a line. From 1.5 on thin bodies like Steve shine all over. It reacts to **every** lamp with shadows: beside a strong one stay at .3 (warden, strength 3), or his arms burn out to white.
  - Parts as thin as paper (the warden's feelers) turn white all over, even at .1. Leave them out: `d = mob["right_tendril"].d; d["inherit"] = {**d["inherit"], "subsurface": False}`.
  - Softer: `light_size=16, light_fade_size=1`, and more strength. Two colors give two edges.
- `emissive=1` lights up a mob or block in the dark. With `cam_bloom=True` bright blocks get a halo. `glow_color` with `.set(glow=True)` added little beyond that.
- **One lamp with a wide, warm glow around it**, as in AnxiousCynic's [Lighting and Glow](https://www.youtube.com/watch?v=Y0gQWA4rW0g), who makes it with render settings of the paid upgrade. Nearly the same without: `lamp.set(glow=True, shadows=False)`, and on the camera `cam_bloom=True, cam_bloom_threshold=.9, cam_bloom_radius=10, cam_bloom_intensity=1.2, cam_bloom_blend="#FFBA98"`. It shows in drafts too. For dark rooms: a pale wall beside the lamp burns out to white.
- **Only the shining pixels of blocks** (`tests/glow_reel.py`): `lit = p.glow(place)`, where `place` comes from `p.world`, `p.scenery` or `p.block`. The mouth of a furnace, the eyes of a jack o'lantern, the cracks in magma, the specks in sculk, copper bulbs, vaults, froglights: 117 textures, worked out from the game on this PC, so new blocks are in it.
  - The soft halo shows **only in high quality**. Rendering a city took no longer with it (24 frames: 20 s without, 19 s with).
  - It lights up nothing around it: put a `p.light` there as well.
  - Power cut: `lit.key(f, "instant", emissive=0, glow_color="#000000", mix_color="#000000", mix_percent=.8)`. `emissive=0` alone is not enough: Mine-imator lights about 43 kinds of block by itself. Back on: `emissive=1, glow_color="#FFFFFF", mix_percent=0`.
  - Ores: `extra={"diamond_ore": "stone"}`, what differs from stone shines. With a texture pack: `p.glow(place, pack="pack.zip")` before `p.pack()`. By day the rest of a lamp looks a little dark: `dim=.57`.
  - The sides of a jack o'lantern stay bright, since they share the pumpkin's texture, and unlit redstone ore shines like the lit one.
  - A project with a texture pack, and this makes two, often crashes Mine-imator when it is **closed**. The tools here start it again by themselves. By hand: save first.
- **Light that can be seen: beams, mist, a soft ring round a flame.** A surface with a white picture that fades to see-through at every edge:
  `s = p.shape("surface", "Beam", image="beam.png").set(glow=True, only_render_glow=True, shadows=False, ssao=False, fog=False, backfaces=True, texture_blur=True)`, then
  `s.at(x, y, z, sca_x=wide / 16, sca_z=high / 16, rot_y=22, mix_color="#7FDFFF", mix_percent=1, glow_color="#7FDFFF", alpha=.6)`.
  - Its handle is the middle of the **lower edge**, not of the card: put the foot where the light lands. `rot_y` leans it.
  - `only_render_glow` shows **only in high quality** (`preview` with `high`); a normal draft leaves it out. Without that field the see-through part of the card hides what is behind it.
  - A glow card also hides every **glow card behind it**: a card of mist before the camera wiped out a shining portal 60 blocks away. Keep them out of each other's way, give the nearer one a higher `depth`, or make the far one a plain bright card (`glow=False`, `emissive=1`): beams pass before that without harm.
  - It gives no light. Put a spotlight in the same direction beside a beam and a small lamp in a flame. Three beams at different depths look like one with a body.
- `roughness=0, metallic=1` on a floor makes a mirror. It takes on the sky's color. Needs `balanced` or `extreme` and high quality on.

### Light and sky (shots 18, 19)
- `p.sky().key(0, bg_sky_time=-45)`: -45 is day (default), 60 a low sun in front of the camera, 180 night with stars.
- **In a draft the color of the sunlight comes one frame late.** The first frame after a cut from night or sunset to day is too dark, under a sky that is right already. High quality has it right, so there is nothing to repair. In a draft that others will see, put the night last.
- `p.light().at(x, y, z, light_color="#FFB060", light_range=120, light_strength=2)` is a lamp.
- `p.light(spot=True)` with `rot_x` tipping it down makes a cone with a sharp pool of light.
- **Lamps with shadows cost time.** In high quality each point lamp draws the whole scene six more times per sample, a spotlight once, a lamp with `.set(shadows=False)` hardly anything. A room with three shadow lamps rendered about eight times slower. Use one spotlight for the shadows and shadowless lamps for the rest, and hide lamps that are off (`visible=False`).

- **Photo studio** (studio reel), to show one figure or for a thumbnail: a pale floor that runs up into the wall without an edge, and five lamps.
```python
room = p.studio("#FF7F9C")                            # the color of the lamp for the wall
m = p.char("human", skin="me.png").key(0, subsurface=.3, rot_z=-20)   # .3 is for the light along the edges
p.camera().look(0, (0, 122, 24), (0, 0, 18), cam_fov=25)
room["wall"].key(72, "instant", light_color="#38D0B0")   # another color at a cut
```
  - Turn the figure, not the camera: the wall is open to the front, and the edge lamps stand close behind the middle, for one figure of Steve's size.
  - Lamps: `room["wall"]`, `["key"]`, `["fill"]`, `["left edge"]`, `["right edge"]`. Stronger edges: `light_strength=20` for the last two.
  - A draft shows neither shadows nor light edges: look with `preview` and `high`, and render small instead of as a draft. 9 s at 960 x 540 took a few minutes.
  - The film has a sky already: `p.studio(sky=that_sky, frame=100)` makes it dark from there on.
- Three lamps at night (R12): warm key at the front side (strength 2), dim blue fill opposite (.4), strong blue behind (4). Gives a clear figure with an edge of light.
- The blue Shorts look (R2) is `SHORTS` and `SHORTS_CAM` in `tests/feature_reel_2.py`: 9:24 on the clock, strong blue sky, blue fog that swallows the far houses.
- Fog (R2, R3): `bg_fog_distance` is where it is full, `bg_fog_size` how long it takes to build. The distance must be more than the camera's distance to the subject, or everything is white. Own colors: `bg_fog_custom_color=True, bg_fog_color=...` for the sky, `bg_fog_custom_object_color=True, bg_fog_object_color=...` for things.
- Clouds: `p.data["background"]["sky_clouds_mode"] = "flat"`. One setting for the whole film.

### Wind (wind reel)
```python
p.sky().key(0, "instant", bg_wind_direction=90, bg_wind_strength=.2, bg_wind_speed=.25, bg_wind_directional_strength=14, bg_wind_directional_speed=.18)
```
- **Every film has wind**, a faint one, also when you say nothing: strength .5, speed .1, directional strength 1.5, directional speed .2, direction 45. To hold all plants still: `bg_wind_strength=0`. Not `bg_wind=False`: that stops them bent over, as in the strongest blow.
- It is two movements at once. They **tremble**: every corner of a plant goes up to `bg_wind_strength` units to each side, about 1.3 times `bg_wind_speed` in a second. And **blows** run over the land: each one pushes everything by `bg_wind_strength` times `bg_wind_directional_strength` units and lets go again. After it they sway on a little, up to a third as far.
- **The directional speed decides whether it looks calm or nervous**, not the strength. A blow goes out and back in .28 seconds divided by it, the next one comes after 2.2 seconds divided by it, and it runs 18 blocks a second times it. At .18 that is 1.6 seconds, every 12 seconds. At .8 the grass snapped over in a third of a second and turned back five times a second: far too wiggly, and with less strength it only snaps less far. So: slow and wide, with little trembling on top.
- **Blows are rare when they are slow**, so lay the shot where one comes. They count from frame 0 and are 40 blocks apart. With `speed` for the directional speed, at 24 frames a second: in a `p.world` whose box begins at block `x0` and height `y0`, a blow to the right (90) is at block `x`, height `y`, in the frames `(n + (x - x0) / 40 + .019 * (y - y0)) * 53.3 / speed`, for every whole number n; for one to the left (-90) turn it round to `(x0 - x) / 40`. In `p.block` it is `n * 53.3 / speed`. If none fits, change the speed by a few hundredths, or load the land a second time with another edge of the box (`x0`) and show each one in its own shots. Give a blow a second or two before and after it, and don't cut in the middle of one.
- `bg_wind_direction` counts like `rot_z`: 0 blows to +Y, 90 to +X (screen right), -90 to the left. It belongs to the scene: what you turn is still pushed the same way. Only in a land with `turn=` the blows run turned with it: at `turn=-90` the plants bend to the right, and the wave goes towards the camera.

| | `bg_wind_strength` | `bg_wind_speed` | `bg_wind_directional_strength` | `bg_wind_directional_speed` | a blow |
|---|---|---|---|---|---|
| Breeze | .1 | .2 | 12 | .1 | 1 unit, 2.8 s, every 22 s |
| Wind | .2 | .25 | 14 | .18 | 3 units, 1.6 s, every 12 s |
| Storm | .4 | .4 | 13 | .3 | 5 units, .9 s, every 7 s |

- Livelier, if you want it: wind with .3, .3, 14 and .25. That is 4 units in 1.1 seconds, every 9 seconds.
- **Inside a shot key only the two strengths.** Speeds and direction are multiplied by the time since frame 0, so a small change makes every plant race: speed .5 to .6 within a second was a new picture in every frame. Change those at a cut with `"instant"`, or while the strength is 0. `check` warns.
- A gust: make one blow stronger while it crosses. `sky.key(a, "easeinoutsine").key(a + 50, "easeinoutsine", bg_wind_strength=.35).key(a + 120, "easeinoutsine").key(a + 180, "instant", bg_wind_strength=.2)`, with the frame of the blow between `a + 50` and `a + 120`. Without a blow there only the trembling grows. At a directional speed of .225 it runs over a field of 32 blocks in 8 seconds.
- What moves: grass, ferns, flowers, two-high plants, saplings, wheat, leaves, vines, a campfire's flame, a banner's cloth; the surface of water and lava goes up and down. Sugar cane, fire, torches, lanterns, cobwebs and fences stay still.
- Feet stay on the ground, two-high plants hold together and leaves show no gaps. But a crown slides on its trunk by as much as the grass bends, and that is too much for a tree. **Give the trees a land of their own**: logs and leaves in a second `Land.blank` with the same corners, no plant where a trunk stands, loaded with the same box and `origin` (or the blows come at another time) and `.key(0, wind_influence=.3)`: crowns then move a bit less than 1 unit in the wind of the table, 1 to 2 in the storm.
- In `p.world` the blow runs over the land like a wave. In `p.block` all plants bend at the same moment, those of one big box too. So take a land for a meadow or a field (`Land.flat`).
- One thing less or not at all: `wind_influence=.3` in its keys, or in those of its folder (0 is still, 2 is double). `.set(wind_terrain=False)` on a world or block holds all its plants still.
- `.set(wind=True)` makes a shape, a text, a `p.mesh` or a plain block sway like rubber, feet too; on a `p.world` even walls and ground. It does nothing for mobs and items.
- **Hair and clothes** feel only their own wind, one for the whole film: direction 90 is `Wear(steve, "cape", wind=(30, 0))`, -90 is `(-30, 0)`. At 30 a cape leans about as far as a blow bends the grass in the wind of the table, at 45 as in the livelier one; for the breeze take about 15, for the storm about 55 (these two are calculated). Let him look into the wind, or the cape lies on his back. For another direction take a second mob at the cut.
- **Particles don't feel it**: turn them. For a wind to the right `rot_y=15` on `Rain` and `Snow`, which fall, 20 in a storm, and `rot_y=-15` on `Smoke`, which rises. Put rain and snow as far to the left as they drift. Thicker rain: `p.particles("Rain", size=1.5, spawn_amount=40000, destroy_at_amount_val=20000)`; without the last value there are never more than 2000 drops.
- Rain that already falls at the cut: `.at(x, y, z, a - 90, ease="instant", spawn=True, visible=False).key(a, "instant", visible=True)`.
- It shows in a draft, in high quality the shadows move along, and a frame rendered alone is the same as in the whole film.

### Particles (shots 12, 13, R21 to R26)
- `p.particles("Explosion").at(x, y, z, spawn=False, ease="instant").key(f, "instant", spawn=True).key(f + 10, "instant", spawn=False)`. It peaks after 9 frames and is mostly gone by 25. Scale 1.8 covers about 3 blocks.
- `grass_explosion` throws whole dirt blocks with white smoke: big, good for impacts. `firework_blast` is a white ball of sparks about 5 blocks wide.
- `high_fire` is a torch-sized flame, `electric_spark` a single tiny spark: scale them up or film them close.
- `size=.35` makes the pieces themselves smaller; `sca_x` and so on only spread them. For a punch `Explosion` at .1 is enough; at .16 the smoke rings already hang over the next shot.
- Remove leftovers at a cut with `.key(f, "instant", clear=True)`. `bounding_box_ground_z=` sets the height where pieces land.
- Particles are born from the first frame that is rendered: a preview or render that begins in the middle of an effect shows too few. Begin before it starts.
- `Rain` and `Snow`: put them 120 to 200 units up and start them about 90 frames before the shot, so drops have fallen. They look thin from 200 units away. `spawn_amount` is 2000 as it comes; more is thicker.
- Snow from the first frame on, over a clearing: three at the heights 34, 60 and 90, each `p.particles("Snow", spawn_amount=5000, spawn_region_box_size=[340, 0, 210])`. Keep the box away from the camera: near the lens one flake is as big as a head.
- A mob on fire: `p.block("fire")` twice, a tall one 6 units behind it (`sca_z=1.7`) and a low one on it (`sca_z=.6`), so that the face stays free.
- `Smoke` starts very small and needs more than half a second to show.

### Sound (shot 12)
- `p.sound(path, frame, volume, pitch)` starts on the exact frame. The file is copied into the project folder. `.ogg`, `.mp3` and `.wav` work.
- **Minecraft's own sounds:** `p.sound("minecraft:mob/villager/no1", 24)`, taken from the game on this PC (start it once in its launcher). `catalog("sound", "villager")` finds names; a creeper's fuse is `random/fuse`, a blast `random/explode1`. Nothing of them belongs in a repository; the files are Mojang's.
- **Only a piece of it:** `p.sound("minecraft:records/cat", 0, .4, start=20, length=15, fade=2)` takes 15 s from second 20 on, and it comes and goes over 2 s. For files of your own too. Without `length` a song of 3 minutes makes a film of 3 minutes.
- **The film ends with its last sound**, not with its last key: a step of .4 s on the last frame made it 9 frames longer, in which nobody moves. `check` names the sound that ends last and how many frames it adds. Start it earlier, or cut it with `length` and `fade`; an end that fades out over a still picture is fine.
- **Some of Minecraft's sounds are long and get louder**: an enderman's `mob/endermen/stare` goes on for 14.5 s and is loudest after 9. Give it the length of its moment: `start=3, length=1.6, fade=.25`. `check` names every sound of more than 3 s, with the frame it ends on.
- **Music that fits the steps**: note blocks, `minecraft:note/bd`, `snare`, `bass`, `flute`, `trumpet`, `bell`, one note every 4 frames with `pitch=2 ** ((n - 12) / 12)` for a note block clicked `n` times. No song to cut, no rights to ask for.
- One key per sound: every further key on it starts it again, so volume can't be faded with keys.
- Loud sounds on the same frame add up and clip: keep the total under about 1.6.

### Quality presets
The fifth value of a project: `Project("My film", 1920, 1080, 24, "balanced")`. Without it you get `performance`. It shows in high quality only, not in a draft.

| Preset | What it adds | Used |
|---|---|---|
| `performance` | shadows, 24 samples | yes, right for the old look |
| `balanced` | soft corner shadows, bounced light, reflections | yes, second reel |
| `extreme` | the same with 128 samples | no |

## Did not work as expected
- `p.special("bell")`: only a small yellow piece showed, in both reels.
- A wrong value name is ignored by Mine-imator without a word. The `mineimator` package refuses names that are not in `data/mi_values.txt`.
- `bg_fog_object_color` as "#RRGGBB" came out black: Mine-imator reads that one color only as a number. The package converts it.
- The program's log fills with "invalid type String" warnings during export. Cause not found; no visible harm.

## Not tested yet
Bedrock worlds, GeckoLib animations, lens dirt, freezing or attracting particles, the `extreme` preset, the other special blocks and particle presets.
Add a shot to a feature reel before using one in a film.
