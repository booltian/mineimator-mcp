# Using Mine-imator by hand

From its own source and help texts for 2.0, plus the wiki's Controls page. Shortcuts marked ✓ were used here.

## Shortcuts
| Keys | Does | Keys | Does |
|---|---|---|---|
| Ctrl+O ✓ | open project | Space | play / pause |
| Ctrl+S | save | Enter | play from the start |
| Ctrl+Shift+S | save as | Left / Right | previous / next frame |
| Ctrl+I | import a file | F5 | switch view quality |
| Ctrl+Z / Ctrl+Y | undo / redo | F6 | second view |
| Ctrl+Q | add keyframes | W, G, R, S | select, move, rotate, scale |
| Ctrl+C / X / V | copy, cut, paste keyframes | B | bend |
| Delete | delete keyframes | T | all tools together |
| Ctrl+D | duplicate object | F | snap |
| Ctrl+R | **delete object** | Ctrl+F | new folder |
| Ctrl+H | hide object | Ctrl+A | select all |
| Ctrl+Alt+H | show hidden objects | X / C | spawn / clear particles |
| Ctrl+wheel | zoom the timeline | right-drag on the frame numbers | mark a part: only that part plays **and exports** |

In the view: left-drag orbits, Shift+drag pans, the wheel zooms, and holding the right button lets you fly:
W, A, S, D to move, E / Q up and down, Z / C roll, X undo the roll, R reset, V look at the selected object, Space faster, Shift slower.

## The screen
- **Workbench** (crafting table, top left): adds things: characters, blocks, items, scenery, text, shapes, lights, cameras, particles, sound.
- **Timeline** (bottom): one row per object, diamonds are keyframes. Open the arrow by a mob to reach its body parts.
- **Properties** (right): project size and frame rate, render settings, library, sky and ground, files.
- **View box** (top left of the view): "Work camera" is your free view; pick a camera to see the film, or "Active camera" if there are several.

## Making a move by hand
1. Pick the object or body part in the timeline.
2. Go to a frame and change it. That makes a keyframe.
3. Go to a later frame and change it again. Mine-imator fills in between.
4. Click the first keyframe to choose the transition: how it speeds up and slows down.

## Good to know
- Set a normal pose on frame 0 before animating a mob.
- See-through things drawn in the wrong order: change their render depth.
- A camera's picture can be used as a texture, for mirrors and screens.
- Very big schematics can fail to load.
- The sky is an object too: two keys on it change the time of day, fog or wind.

## Exporting
Render → Render animation… → size, MP4, frame rate, high quality → Save.
- Match the frame rate to the project (24 for the classroom): the box remembers the last choice, not the project's.
- **Open the project from the start screen or with Ctrl+O, not with File → Open**: after that menu everything that is hidden at first comes one frame late in the film.
- **With a texture pack, export twice** without closing the project and take the second film: in the first, everything that is hidden at first comes one frame late. The tools here do without it.
- High quality **off** is a draft without soft shadows: 15 s at 1080p in under 30 s here.
- High quality **on**: about 4 minutes for the same film.
- With the `balanced` preset and high quality on, 12 s at 480p took 6 to 9 minutes. You can use the PC meanwhile.
- Hold Escape to stop, then answer Yes.

## How the hidden copy is driven
- It runs on a second Windows desktop, so it never takes the screen, mouse or keyboard. Buttons are pressed with window messages, and so is Ctrl+O, Mine-imator's own key for opening a project: leave it as it is in its settings.
- Mine-imator draws its own buttons, so their places are fixed numbers, measured with 1920x1057 pixels inside the window. `background.py` gives it that size on any screen, also when it then hangs over the edge, and switches the doubling of the interface off that comes with Windows scaling from 200%. Checked on a 1920x1080 screen at 100% with imitations of 125, 150 and 200% and of a 1366x768 screen: the same film to the pixel. No real scaled screen has been tried yet.
- A custom scale in Mine-imator's own settings (only offered from 200% Windows scaling) can't be switched off from outside: `doctor` names it.
- It works on a copy of the project, `_hidden.miproject`. With a texture pack that copy shows everything hidden for a moment between two frames, which no film has, so that Mine-imator finds all textures before the export. The list of recent projects shows entries called "hidden 1", "hidden 2"; they do no harm.
- A first start shows a welcome message; it is closed. Any other message needs one start by hand.
- The export box always starts at 30 frames per second, whatever the project says; 24 is picked.

## Background reading
- [A to Z guide](https://www.mineimatorforums.com/index.php?/topic/51576-a-to-z-guide-to-mine-imator/): six videos from 2016 about version 1.0.5. The buttons have changed since.
- [Controls](https://mineimator.fandom.com/wiki/Tutorials/Controls), [Your first animation](https://mineimator.fandom.com/wiki/Tutorials/Your_first_animation) and [Namu](https://en.namu.wiki/w/Mine-imator): read from the copies saved on 2026-12-26. What was new is worked in above.
- [Grokipedia](https://grokipedia.com/page/Mine-imator): AI-written history. It gives 2.0.2 (November 2023) as the last official release, with the community's continuation builds after it. Not checked.
