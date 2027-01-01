# Mods, texture packs, skins and your own worlds

Everything here was seen in a picture on 2026-12-26: `tests/feature_reel_3.py` makes its own small mod, pack, skin and world, so nothing has to be downloaded to try it. `tests/real_files.py` does the same with two mods, a skin and a city by other people; it says where they are.
**First ask who made it.** A mod, pack, skin or map keeps its author's licence, also inside a film. Never put someone's files in a repository.

Installed with uvx? Put `uvx --from mineimator-mcp@<the number in your settings>` in front of the `python -m` lines here.

### Which one do I need
| You have | Use |
|---|---|
| A texture pack, `.zip` or folder | `p.pack("pack.zip")` before `p.save()` |
| A player skin, `.png` | `p.char("human", skin="me.png")` |
| A picture for a poster, sign or screen | `p.shape("surface", image="poster.png")` |
| A font, `.ttf` or `.otf` | `p.text("HELLO", font="my.ttf")` |
| A thing made in Blockbench as Java block, `.json` | `p.model("lamp.json")` |
| A mob made in Blockbench for Bedrock or GeckoLib, `.geo.json` | `p.model("owl.geo.json", texture="owl.png")` |
| A Mine-imator model, `.mimodel` | `p.model("x.mimodel")` |
| Any shape from Blender, exported as `.obj` | `p.mesh("hat.obj")` |
| A mod, `.jar` | `python -m mineimator.mods list the-mod.jar`, then below |
| A Java world, with or without mods | below |
| One building, `.schem` `.litematic` `.nbt` `.schematic` | `p.scenery("house.schem")` |
| A block that is newer than Mine-imator | `p.mod_block(jar().filename, "minecraft:poplar_planks")` with `from mineimator.structures import jar` |

### Things of your own (Blockbench, or written by hand)
- A Java block model is boxes in 1/16 block with a picture on them. The class photo film writes its photo camera, sun lamp, locker and globe that way, about 5 lines each: `hall.py` in [mineimator-films](https://github.com/booltian/mineimator-films).
- The pictures lie next to the `.json`. A missing one is told by name.
- Block models may go from -16 to 32, so up to 3 blocks. Boxes turn in steps of 22.5 degrees around one axis. Bigger things: scale them with `sca_x`, `sca_y`, `sca_z`.
- North in the model is away from the camera. The model stands on the middle of its block: `.at(x, y, 0)` is the middle of its foot.
- A model of one piece can't bend. For something that acts, use `.geo.json` or `.mimodel`: its bones become parts, `owl["wing_r"].key(10, rot_y=100)`.

### Shapes from Blender
```python
p.mesh("chest.obj").at(0, 0, 0)                                 # one metre in Blender is one block; p.mesh("chest.obj", .5) is half as big
p.mesh("hat.obj", .6, parent=steve["head"]).at(0, 0, 8)         # sits on the head and moves with it
```
- Blender: File, Export, Wavefront (.obj), with "Triangulated Mesh" on and Path Mode "Copy". Without its window: `blender -b my.blend --disable-autoexec --python-expr "import bpy; bpy.ops.wm.obj_export(filepath='my.obj', export_triangulated_mesh=True, path_mode='COPY')"`.
- Seen in Mine-imator: a round, bevelled chest in three colours, a smooth head with 16,000 triangles, two whole player rigs with their skins. Shadows, light and smooth edges are right; modifiers and the pose of the current frame are in the file.
- What looks to the front in Blender (-Y) looks to +Y here, like the mobs. The zero point of the file is the one it turns around.
- Several pictures or plain colours in one shape are fine: they are put on one picture. A picture that repeats inside one triangle is not: bake it first.
- Not taken over: bones and animation (a shape is stiff; export what should move as files of its own), shine, see-through colours, bump maps. Materials of files from before Blender 2.8 come out without their picture: link it to the Principled shader's Base Color first.
- Mine-imator has no import of its own for this. We write the file in which it keeps finished scenery (`.meshcache`), so another version of the program may refuse it.

### Blocks and mobs out of a mod
```python
mod = "mods/furniture.jar"                                     # also a .zip pack or an unpacked folder
p.mod_block(mod, "furniture:lamp", (2, -3, 0), facing="south")  # corner in blocks, like p.block
owl = p.model((mod, "assets/birds/geo/owl.geo.json"), texture="assets/birds/textures/entity/owl.png").at(0, 0, 0)
```
- `python -m mineimator.mods list the-mod.jar` lists the blocks that work, the ones that don't with the reason, and the mobs.
- Nothing in the `.jar` is run. Only pictures and `.json` files are read.
- `tint="#7DB24C"` colours what the game colours by itself. Without it plants turn green and dyed things white, so give a lampshade its colour here: `tint="#B02E26"`.
- Blocks with several states want all of them: `facing="north", horizontal_connection="single"`. Leave one out and the message lists what there is.
- **Only works when the shape is a file.** Many mods build their mobs, chests and machines in program code; those can't be read. Nearly all plain blocks and mobs made with GeckoLib can.
- A mod's own animations are not taken over: act it yourself, like any mob. A wing that disappears has turned into the body: other sign.
- Tried with a made-up mod and with 2802 of Minecraft 26.3's own block models (114 more are drawn by the game's code: air, chests, skulls).
- Real mods: [Untitled Duck Mod](https://modrinth.com/mod/untitled-duck-mod) 2.0.0, goose and duck with every part moving (a test only: its models and sounds may be used only for work on that mod, so not in a film you post). [Lucky's Cozy Home](https://modrinth.com/mod/cozy-home) 1.1.20: 218 of 277 blocks (desks, lamps, tables); its chairs, sofas and wall clocks are drawn by the mod's code.

### Texture packs
- The pack goes on every block, mob, item and place; not on shapes, sky and particles.
- Own pack: a `.zip` with `pack.mcmeta` and pictures under Minecraft's names, `assets/minecraft/textures/block/oak_planks.png`. Only the changed ones are needed. `texture_pack()` in `feature_reel_3.py` makes one in ten lines.
- The game colours grass and leaves itself: a white `grass_block_top` turns out light green.
- Packs in high resolution work, but load slower. Packs that need OptiFine or shaders lose that part.
- **Flat colours without a downloaded pack**: `flat_pack()` in the skill's `blue_village.py` makes one from the textures of the game on this PC, 3 plain colours per block. For films; the pack itself holds Mojang's pictures and must not be passed on.
- Untitled Duck Mod's goose brings its own honk: `assets/untitledduckmod/sounds/goose_honk_1.ogg` to 3 in the jar.
- One pack for the whole film. Two looks in one film: render twice and cut.

### Your own skin
A skin is 64 x 64. Take a player's from the game's own textures and paint on it: face at x 8 to 15, y 8 to 15; front of the body at x 20 to 27, y 20 to 31. `skin()` in the reel paints a shirt.

### Your own world
1. Where it is: `%APPDATA%/.minecraft/saves/<world>/region`; in worlds from 26.3 `.../dimensions/minecraft/overworld/region`. Work on a copy and close the game first.
2. Stand in the place, press F3, and note the block position. Then copy the part you need: `python -m mineimator.world_map convert <region> worlds/mine/region x0 z0 x1 z1`.
3. A map of it: `python -m mineimator.world_map worlds/mine/region map.png`.
4. `p.world("worlds/mine/region", (x0, y0, z0), (x1, y1, z1), origin=(x, y, z))`. More in "Real Minecraft worlds" of this guide: levelling, villages, turning.
- Builders' worlds often hold marker blocks for tools (ore blocks at corners, striped edges). Take them out of your copy: `land.swap(emerald_block="air")`, `land.save(...)`. It changes that block everywhere, so look for it in the walls first.
- A server's world: ask its owner for the world folder. Bedrock worlds have to be converted to Java first (not tried).

### A world with mods in it
Mine-imator leaves out blocks it does not know, so there would be holes.
```python
from mineimator.world_map import Land
land = Land("worlds/mine/region")
# python -m mineimator.mods world worlds/mine/region        lists what Mine-imator does not know, and how many
land.swap(**{"mod:marble": "quartz_block", "mod:rope": "air"})      # walls and floors: the nearest Minecraft block
land.save("worlds/mine-plain/region")
place = p.folder("place")
p.world("worlds/mine-plain/region", (x0, y0, z0), (x1, y1, z1), origin=(x, y, z), parent=place)
print(p.mod_blocks("mods/furniture.jar", land, origin=(x, y, z), parent=place))   # the few that matter, as real models; prints what is left out
```
Up to 400 mod blocks: each one is an object of its own. Many of the same kind are quicker as `swap`.

### Buildings to download
- `p.scenery("house.schem")` puts the middle of its floor at the folder's place: `.at(x, y, 0)`. Signs lose their text; chests and frames their contents.
- Opened directly, `.nbt` files close Mine-imator (build 1.0.14), and it does not know `.schem` and `.litematic`. So the building is written as a small world in `worlds/_<name>_<number>` first; you don't notice it.
- To build it **into** a landscape: `stamp(land, Land.file("house.schem"), (x, y, z), turn=1)` from `mineimator.structures`.
- At most 256 blocks high.

### Pictures of the film inside the film
Photos on a wall, a television, a wanted poster: render once, take a frame out with ffmpeg, use it as `image=`, and build again. `mob_photo.py` does it with four photos.
- **A surface stands on its lower edge**: for its middle at height z, place it at `z - 8 * sca_z`.
- It is 16 x 16 units: `sca_x` and `sca_z` give it the shape of the picture. It faces the camera side (+Y).
- See-through `.png` works: a frame of corners right in front of the camera makes a viewfinder. `emissive=1` keeps it white.
- Half see-through things (`alpha=.5`, a mod's glass, a ghost) need `.set(depth=1)`: things with a higher render depth show what has a lower one behind them. Without it they show the sky in place of the set. Fully see-through and fully solid parts need nothing.
