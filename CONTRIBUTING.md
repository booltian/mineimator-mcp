# Joining in

Bug reports, ideas and code are all welcome. You don't have to be a programmer: a clear report from a computer that isn't mine helps the most.

## Something doesn't work
Open an [issue](https://github.com/booltian/mineimator-mcp/issues) with:
- what `doctor` says (remove your user name from the paths if you like)
- the error message, and the picture it names, if it names one
- your screen size and Windows scaling (Settings > System > Display). **Scaled and small screens were only imitated so far, so reports from laptops are worth a lot, also "it works"**
- the scene script, as short as you can make it, and what you expected to see

## An idea
Open an issue and say what you want to film, not only which function you would like. "My wolf should shake itself dry" is easier to help with than "add a parameter".
What is known to be untested stands at the end of the [guide](src/mineimator/docs/GUIDE.md).

## Code
1. Fork the repository, clone your fork, and work on a branch. You need Windows, [uv](https://docs.astral.sh/uv/), ffmpeg and Mine-imator, as in the [README](README.md), and Minecraft Java Edition for the tests. If Mine-imator is in none of the places the README names, set its folder first: `$env:MINEIMATOR_DIR = "D:\Mine-imator"`.
2. Keep a change small and about one thing. For something big, open an issue first, so that nobody works for nothing.
3. To use your copy in Claude Code: `claude mcp remove mineimator`, then `claude mcp add mineimator -- uv run --project C:\path\to\your\clone mineimator-mcp`. Start a new session after every change.
4. Look at it in a real export. A value that looks right in the code is often wrong in the picture. Put a picture or a few seconds of film in the pull request.
5. Add a test to `tests/test_scene.py` where it can be checked without the program, and a line to the guide if others should use it. The guide lists only what was seen in a real export.
6. Run both:
   ```
   uv run python tests/test_scene.py      every test, about five minutes
   uv run python tests/server_check.py    about two minutes; really renders
   ```

Where things are: `scene.py` writes projects, `moves.py`, `limbs.py` and `ride.py` move bodies, `faces.py` and `wear.py` dress them, `check.py` finds mistakes, `background.py` drives the hidden Mine-imator, `server.py` holds the tools.

## What can't go in
- Files from Minecraft or Mine-imator: textures, models, sounds, structures. Read them from the user's own installation instead
- Mods, packs, skins, maps, rigs or sounds by other people, unless their license clearly allows it; sounds only if they are CC0
- Names, paths or keys from your own computer

Your contribution is published under the [MIT license](LICENSE), like the rest. Be kind to each other.
