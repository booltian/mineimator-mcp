# mineimator-mcp
<!-- mcp-name: io.github.booltian/mineimator-mcp -->

An MCP server that lets Claude (or any other MCP client) make Minecraft animations in [Mine-imator](https://www.mineimator.com/):
write a scene in Python, check it, look at frames, render an MP4 with sound. **Mine-imator does not have to be open and never takes your screen, mouse
or keyboard**: a hidden copy runs on a second Windows desktop and closes itself after ten minutes without work.

> **NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.**
> Made by [booltian](https://github.com/booltian), who is responsible for it. Contact: [booltian.projects@proton.me](mailto:booltian.projects@proton.me). Bugs: the [issues page](https://github.com/booltian/mineimator-mcp/issues).

![A rider gallops through a village and past the camera, a purple creature stops a charging one with one straight arm and looks bored, a piglin slams both fists on the path and gets an uppercut from Steve](https://raw.githubusercontent.com/booltian/mineimator-mcp/main/docs/moves.webp)
*Eight seconds out of three films made with it, here without their sound: a gallop through a village of Minecraft's own houses, two home-made characters that try out costumes and a different style, and a fight*

![Four frames of a film made with it](https://raw.githubusercontent.com/booltian/mineimator-mcp/main/docs/frames.jpg)

Want whole films, with stories and acting? Add the skill: [mineimator-films](https://github.com/booltian/mineimator-films).

[![mineimator-mcp on Glama](https://glama.ai/mcp/servers/booltian/mineimator-mcp/badges/score.svg)](https://glama.ai/mcp/servers/booltian/mineimator-mcp) Its page on Glama. It can't be tried out there: it needs Mine-imator on a Windows PC.

## What you need
- Windows 10 or 11. Any screen size and Windows scaling should do: tried on 1920x1080 at 100%, the rest (125 to 200%, a small laptop screen) only imitated on that PC. If yours doesn't work, please say so on the [issues page](https://github.com/booltian/mineimator-mcp/issues)
- Mine-imator **2.0.2 Continuation Build** ([mbandersmc on GitHub](https://github.com/mbandersmc/Mine-imator-2.0.2-Continuation-Build/releases/tag/1.0.14)), started once by hand. Tested with build 1.0.14; the free version is enough
- [uv](https://docs.astral.sh/uv/) and ffmpeg: `winget install astral-sh.uv` and `winget install Gyan.FFmpeg`, then open a new terminal
- Only for Minecraft's own houses, villages and sounds: Minecraft Java Edition, started once

## Install
In Claude Code, from the folder you want to work in:
```
claude mcp add mineimator -- uvx mineimator-mcp@1.35.2
```
Other clients:
```json
{
  "mcpServers": {
    "mineimator": {
      "command": "uvx",
      "args": ["mineimator-mcp@1.35.2"],
      "env": { "MINEIMATOR_WORK": "C:\\MyFilms", "MINEIMATOR_DIR": "C:\\Mine-imator" }
    }
  }
}
```
Both settings can be left out. `MINEIMATOR_WORK` is your work folder (default: where the client was started). Make a folder `scenes` in it: scenes and films go there. `MINEIMATOR_DIR` is the folder with
`Mine-imator.exe` (default: it looks in the work folder, Desktop, Documents, Downloads, C:\ and Program Files).

Then say: "call doctor". If everything is there, say what you want to see, for example: "make a film of 5 seconds: Steve walks up to a chicken and waves, and the chicken hops away".

To update, put the newest number from [PyPI](https://pypi.org/project/mineimator-mcp/) in place of the one above (in Claude Code run `claude mcp remove mineimator` first). If you use the skill, update its plugin instead.

## Tools
| Tool | What it does |
|---|---|
| `doctor` | Is everything here that is needed? Says how to fix what is missing |
| `guide` | Tested values for posing, walking, camera, light, faces, worlds, particles, sound |
| `catalog` | Names of 68 mobs, all blocks, items, particles, scenery and the sounds of your own Minecraft, with settings and body parts |
| `build` | Runs a scene script, which writes the Mine-imator project |
| `check` | Finds mistakes at once, without rendering: who is in every shot, who stands in a wall or floats over a path, hands inside the own head, missing textures, limbs that drift, sounds that clip, go on for long or make the film longer, a camera inside a mob |
| `preview` | Chosen frames, or the middle of every shot, as one picture. It renders everything between the first and the last one, so with `high` keep them close together |
| `render`, `status`, `stop` | MP4 with sound in the background, with `draft` a small quick one for notes first; a finished film is checked for loudness, black and frozen parts |
| `projects` | Lists the Mine-imator projects: name, picture size, length, when they were saved |

## A scene
```python
from mineimator import B, Project, walk                   # B = 16 units = one block

p = Project("Hello", 1920, 1080, 24)                      # width, height, frames per second
p.block("grass_block", (-8, -8, -1), (16, 16, 1))
z = p.char("zombie").at(-2 * B, 0, 0, rot_z=90)           # two blocks left of the middle, facing right
end = walk(z, 0, (0, 0))                                  # walks to the middle; end is the frame when it stands there
z["head"].key(end).key(end + 8, rot_z=-70).key(end + 18)  # then it turns its head, looks at us and holds that
p.camera().look(0, (1.2 * B, 4 * B, 1.8 * B), (0, 0, B))  # stands here, looks there
p.save()
```
Save it as `scenes/hello.py` and say "build hello.py and show me a preview". The result is a normal project, `Projects\Hello\Hello.miproject` in Mine-imator's folder: open it there and go on by hand if you like. The whole guide: [GUIDE.md](https://github.com/booltian/mineimator-mcp/blob/main/src/mineimator/docs/GUIDE.md).
Real Java worlds and villages: `mineimator.world_map` and `mineimator.structures`.

**Mods, texture packs, skins, your own world, downloaded buildings, models from Blockbench, shapes from Blender:** [MODS.md](https://github.com/booltian/mineimator-mcp/blob/main/src/mineimator/docs/MODS.md) says how, with what works and what doesn't.

![Six test shots: mod blocks, a mob model that acts, a poster and a font, a skin, a world with mod blocks, building files](https://raw.githubusercontent.com/booltian/mineimator-mcp/main/docs/mods.jpg)

**Faces:** `PaintedFace(mob).pose(24, "scared")` gives almost every mob a face that feels and blinks, each with eyes of its own design. `depth=True` sinks eyes and mouth into the head and gives it lids. `.voice(40, "minecraft:mob/cow/say1")` opens the mouth as far as the sound is loud, `.say(40, "Who is there?")` makes mouth shapes for words. Animals keep their snout and get a jaw.

![Twenty-five mobs, each with a face of its own](https://raw.githubusercontent.com/booltian/mineimator-mcp/main/docs/mob-faces.jpg)

Or one of eight styles for all, `PaintedFace(mob, "anime")`, with the same 24 feelings:

![Seven of the eight styles of painted faces with ten feelings each](https://raw.githubusercontent.com/booltian/mineimator-mcp/main/docs/faces.jpg)

**Hands and moves:** `Hands(steve)` cuts the end of the arms into four fingers and a thumb that point, make a fist and hold a sword. `walk(steve, 0, (0, 160))` and `run` bend the knees and keep the feet on the ground, and `act(steve, 90, "punch", at=zombie)` lands on its frame: thirteen moves, from a hook to getting up again. Calm acting too: `act(steve, 24, "wave")`, also think, shrug, cheer, dance, carry, sit, sleep, open a chest and more, and `climb(steve, 24, 40)` goes up a ladder.

![Hands of a player, a zombie, a skeleton and a piglin: open, pointing, a fist, a thumb up, holding a sword](https://raw.githubusercontent.com/booltian/mineimator-mcp/main/docs/hands.jpg)

**Riding** (`from mineimator.ride import Rider, ride, jump`): `Rider(steve, horse)` seats him where Minecraft does, on any of 14 mounts, from horse and camel to chicken and spider. `ride(horse, 12, (300, 0), "gallop")` walks, trots or gallops with hooves that stay where they land; horse, camel, llama, cow and wolf bend their legs at hip, knee and ankle, or with `joints=2` only at hip and knee. Give it a list of points, and both lean into the bend. Out of a trot or a gallop, `jump(horse, end, (500, 0))` takes them over a fence. `Rider(steve, horse, on=40, off=200)` gets on and off again, also a camel, pig, strider or wolf. A camel lies down for it and carries two. `wield(spear, 40, "charge")` levels a spear, for a rider or on foot.

![A horse jumps over a fence, horse and rider lean into a bend, a leg goes over the horse's back, two riders with a spear and a bow on a camel husk, a camel gets up with its rider, a jump onto a strider](https://raw.githubusercontent.com/booltian/mineimator-mcp/main/docs/riding.jpg)

**Hair and clothes:** `Wear(alex, "long hair")`, `Wear(alex, "cape", "#3B6E8F")`: hair out of the skin's own pixels, a ponytail, cape, scarf and tunic. They swing by themselves with everything the mob does.

![Four players with long hair, a cape, a ponytail with a scarf and a long coat, a runner whose hair and cape stream behind, and a punch](https://raw.githubusercontent.com/booltian/mineimator-mcp/main/docs/wear.jpg)

**Wind, items that change, a camera that rides along:** grass, leaves and wheat bend in a breeze or a storm, and one gust can run over a field. `pail.key(24, "instant", item_name="water_bucket")` fills a bucket in the middle of a shot; the same way a bow is drawn and a clock runs, and a picture sheet of your own shows a donut eaten bite by bite. `p.camera("eyes", zombie["head"])` looks through its eyes; a camera can also ride on a horse, a boat or a bee.

![A gust runs over a wheat field, grass and flowers bend in a storm, Steve fills a bucket and eats a donut bite by bite, the camera jumps over a fence behind a rider and looks at a frightened Steve through a zombie's eyes](https://raw.githubusercontent.com/booltian/mineimator-mcp/main/docs/wind-items-camera.webp)

## Good to know
- Times on the test computer: 45 to 80 s for the first preview, then about 12 s for another project; 60 frames in 1080p high quality about a minute.
- **Building overwrites** the project of the same name. Previews and renders work on a copy; a render never overwrites a film.
- If the hidden program gets stuck, the message names a picture of what it showed. Add that to a bug report.
- A scene is a Python program and runs with your rights, like any script. Only build scenes you trust.
- `check` finds bodies and legs inside blocks, mobs that float over a path and hands inside the own head, not hands in a wall or things that hide the joke. Look at a preview too.
- It presses Mine-imator's buttons at measured places, so another version of the program can break rendering. Writing projects would still work.

## Tests
```
uv run python tests/test_scene.py      about five minutes; Mine-imator and Minecraft Java must be installed
uv run python tests/server_check.py    about two minutes; really renders
```

## Joining in
Bug reports, ideas and code are welcome: [CONTRIBUTING.md](https://github.com/booltian/mineimator-mcp/blob/main/CONTRIBUTING.md) says how.

## License
MIT, see [LICENSE](https://github.com/booltian/mineimator-mcp/blob/main/LICENSE). Nothing from Mojang or Mine-imator is included: art, models and structures come from your own installation.
Minecraft is a trademark of Mojang/Microsoft. This project is not connected to the makers of Mine-imator either.
