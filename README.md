# mineimator-mcp

An MCP server that lets Claude (or any other MCP client) make Minecraft animations in [Mine-imator](https://www.mineimator.com/):
write a scene in Python, check it, look at frames, render an MP4 with sound. **Mine-imator does not have to be open and never takes your screen, mouse
or keyboard**: a hidden copy runs on a second Windows desktop and closes itself after ten minutes without work.

![Four frames of a film made with it](docs/frames.jpg)

Want whole films, with stories and acting? Add the skill: [mineimator-films](https://github.com/booltian/mineimator-films).

## What you need
- Windows 10 or 11, main screen at least 1920x1080 with scaling at 100%
- Mine-imator **2.0.2 Continuation Build** ([mbandersmc on GitHub](https://github.com/mbandersmc)), started once by hand. Tested with build 1.0.14; the free version is enough
- [uv](https://docs.astral.sh/uv/) and ffmpeg: `winget install astral-sh.uv` and `winget install Gyan.FFmpeg`
- Only for Minecraft's own houses, villages and sounds: Minecraft Java Edition, started once

## Install
In Claude Code, from the folder you want to work in:
```
claude mcp add mineimator -- uvx --from git+https://github.com/booltian/mineimator-mcp mineimator-mcp
```
Other clients:
```json
{
  "mcpServers": {
    "mineimator": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/booltian/mineimator-mcp", "mineimator-mcp"],
      "env": { "MINEIMATOR_WORK": "C:\\MyFilms", "MINEIMATOR_DIR": "C:\\Mine-imator" }
    }
  }
}
```
Both settings can be left out. `MINEIMATOR_WORK` is the folder that holds `scenes/` (default: where the client was started). `MINEIMATOR_DIR` is the folder with
`Mine-imator.exe` (default: it looks in the work folder, Desktop, Documents, Downloads, C:\ and Program Files). Then say: "call doctor".

## Tools
| Tool | What it does |
|---|---|
| `doctor` | Is everything here that is needed? Says how to fix what is missing |
| `guide` | Tested values for posing, walking, camera, light, faces, worlds, particles, sound |
| `catalog` | Names of 68 mobs, all blocks, items, particles, scenery and the sounds of your own Minecraft, with settings and body parts |
| `build` | Runs a scene script, which writes the Mine-imator project |
| `check` | Finds mistakes at once, without rendering: who is in every shot, who stands in a wall, hands inside the own head, missing textures, limbs that drift, sounds that clip or go on for long, a camera inside a mob |
| `preview` | Chosen frames, or the middle of every shot, as one picture. It renders everything between the first and the last one, so with `high` keep them close together |
| `render`, `status`, `stop` | MP4 with sound in the background, with `draft` a small quick one for notes first; a finished film is checked for loudness, black and frozen parts |
| `projects` | Lists the Mine-imator projects |

## A scene
```python
from mineimator import B, Project                # B = 16 units = one block

p = Project("Hello", 1920, 1080, 24)
p.block("grass_block", (-8, -8, -1), (16, 16, 1))
z = p.char("zombie").at(-3 * B, 0, 0, rot_z=90)
z.key(48, pos_x=3 * B)                           # walks to the right in two seconds
z["head"].key(24).key(36, rot_z=60)              # and looks at us
p.camera().look(0, (0, 7 * B, 2.5 * B), (0, 0, B))
p.save()
```
The result is a normal project: open it in Mine-imator and go on by hand if you like. The whole guide: [GUIDE.md](src/mineimator/docs/GUIDE.md).
Real Java worlds and villages: `mineimator.world_map` and `mineimator.structures`.

**Mods, texture packs, skins, your own world, downloaded buildings, models from Blockbench, shapes from Blender:** [MODS.md](src/mineimator/docs/MODS.md) says how, with what works and what doesn't.

![Six test shots: mod blocks, a mob model that acts, a poster and a font, a skin, a world with mod blocks, building files](docs/mods.jpg)

**Faces:** `PaintedFace(mob).pose(24, "scared")` gives almost every mob a face that feels and blinks, each with eyes of its own design. `depth=True` sinks eyes and mouth into the head and gives it lids. `.voice(40, "minecraft:mob/cow/say1")` opens the mouth as far as the sound is loud, `.say(40, "Who is there?")` makes mouth shapes for words. Animals keep their snout and get a jaw.

![Twenty-five mobs, each with its own eyes and mouth](docs/mob-faces.jpg)

Or one of eight styles for all, `PaintedFace(mob, "anime")`, with the same 24 feelings:

![Seven of the eight styles of painted faces with ten feelings each](docs/faces.jpg)

**Hands and moves:** `Hands(steve)` cuts the end of the arms into four fingers and a thumb that point, make a fist and hold a sword. `walk(steve, 0, (0, 160))` and `run` bend the knees and keep the feet on the ground, and `act(steve, 90, "punch", at=zombie)` lands on its frame: thirteen moves, from a hook to getting up again. Calm acting too: `act(steve, 24, "wave")`, also think, shrug, cheer, dance, carry, sit, sleep, open a chest and more, and `climb(steve, 24, 40)` goes up a ladder.

![Hands of a player, a zombie, a skeleton and a piglin: open, pointing, a fist, a thumb up, holding a sword](docs/hands.jpg)

**Hair and clothes:** `Wear(alex, "long hair")`, `Wear(alex, "cape", "#3B6E8F")`: hair out of the skin's own pixels, a ponytail, cape, scarf and tunic. They swing by themselves with everything the mob does.

![Four players with long hair, a cape, a ponytail with a scarf and a long coat, a runner whose hair and cape stream behind, and a punch](docs/wear.jpg)

## Good to know
- Times on the test computer: 45 to 80 s for the first preview, then about 12 s for another project; 60 frames in 1080p high quality about a minute.
- **Building overwrites** the project of the same name. Previews and renders work on a copy; a render never overwrites a film.
- If the hidden program gets stuck, the message names a picture of what it showed. Add that to a bug report.
- A scene is a Python program and runs with your rights, like any script. Only build scenes you trust.
- `check` finds bodies and legs inside blocks and hands inside the own head, not hands in a wall or things that hide the joke. Look at a preview too.
- It presses Mine-imator's buttons at measured places, so another version of the program can break rendering. Writing projects would still work.

## Tests
```
uv run python tests/test_scene.py      seconds; Mine-imator must be installed
uv run python tests/server_check.py    about two minutes; really renders
```

## Licence
MIT, see [LICENSE](LICENSE). Nothing from Mojang or Mine-imator is included: art, models and structures come from your own installation.
Minecraft is a trademark of Mojang/Microsoft. This project is not connected to them or to the makers of Mine-imator.
