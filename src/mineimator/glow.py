"""Which pixels of a block shine: the burning mouth of a furnace, the eyes of a jack o'lantern, the specks in sculk.

p.glow() lays a copy of a building over itself that shows only these pixels, and takes them out of the building. The idea of two packs is SharpWind's
(youtube.com/watch?v=VvVvpeIF_WE); the pixels here are worked out from the textures of the game on this PC, so they fit every version and every texture pack.
"""
import functools
import io
import json
import re
import zipfile

import numpy as np
from PIL import Image

from .config import assets_dir

FOLDER = "assets/minecraft/textures/block/"
ALL = r"(soul_)?fire_[01]|(soul_)?campfire_fire|lava_(still|flow)|nether_portal|shroomlight|\w+_froglight_(side|top)|sculk_sensor_tendril_active|\w+_emissive|lightning_rod_on|redstone_dust_\w+|beacon|glow_lichen|(small|medium|large)_amethyst_bud|amethyst_cluster"
# lit texture -> the same block when it is off: what became brighter shines
OFF = [(r"(\w*furnace|smoker)_front_on", r"\1_front"), (r"redstone_lamp_on", "redstone_lamp"), (r"(soul_)?campfire_log_lit", "campfire_log"), (r"(cave_vines\w*|\w*candle|\w*copper_bulb)_lit(_powered)?", r"\1\2"),
       (r"jack_o_lantern", "carved_pumpkin"), (r"respawn_anchor_side[1-4]", "respawn_anchor_side0"), (r"respawn_anchor_top", "respawn_anchor_top_off"), (r"(creaking_heart(_top)?)_(awake|dormant)", r"\1"),
       (r"(trial_spawner_(side|top))_(active|ejecting_reward)(_ominous)?", r"\1_inactive\4"), (r"(vault_(front|side))_(on|ejecting)(_ominous)?", r"\1_off\4"),
       (r"(observer_back|comparator|repeater|\w+_rail)_on", r"\1"), (r"redstone_torch", "redstone_torch_off")]
# the bright pixels of one texture; a number is where bright begins (0 to 255), None finds the gap between dark and bright by itself
BRIGHT = {r"glowstone|(soul_)?lantern|end_portal_frame_eye": None, r"\w*copper_lantern": 220, r"sea_lantern": 200, r"magma": 150, r"(soul_|copper_)?torch": 200, r"end_rod": 200, r"sea_pickle": 200,
          r"crimson_(stem|hyphae)": None, r"crying_obsidian": 120}
BLUE = r"sculk|sculk_vein|sculk_catalyst_(side|top)(_bloom)?|sculk_shrieker_(can_summon_)?inner_top|warped_(stem|hyphae)"  # here the turquoise pixels shine
SLIGHT = r"redstone_(dust|torch)\w*|comparator_on|repeater_on|observer_back_on|\w+_rail_on|(crimson|warped)_\w+|sculk\w*|crying_obsidian|\w*amethyst\w*|creaking_heart\w*dormant"  # as bright as the rest they would look like neon
# Mine-imator lights these blocks as a whole; the pixels that should not shine are made darker instead
WHOLE = r"glowstone|sea_lantern|jack_o_lantern|\w*lantern|redstone_lamp_on|\w*torch|end_rod|magma|\w*campfire_log_lit|\w*copper_bulb_lit\w*|\w*_froglight_\w+|trial_spawner_(side|top)_(active|ejecting)\w*|vault_\w+|sculk_catalyst_\w+|cave_vines\w*_lit|comparator_on|repeater_on|sea_pickle"


def _gap(v):
    """Otsu: the brightness that best splits the pixels into a dark and a bright group."""
    levels = np.unique(v)[1:]
    return max(levels, key=lambda c: (v < c).mean() * (v >= c).mean() * (v[v >= c].mean() - v[v < c].mean()) ** 2, default=0)


def shining(name, read, extra=None):
    """True for every pixel of the block texture `name` that shines, or None if it has none. read(name) gives a texture as an RGBA array, or None. extra: {"diamond_ore": "stone"}, what differs from the other shines."""
    img = read(name)
    if img is None:
        return None
    seen, v = img[..., 3] > 0, img[..., :3].max(2).astype(int)
    off = (extra or {}).get(name) or next((m.expand(b) for a, b in OFF if (m := re.fullmatch(a, name))), None)
    if off and (dark := read(off)) is not None and dark.shape[1] == img.shape[1]:
        dark = dark[np.arange(img.shape[0]) % dark.shape[0]]  # one of the two may be a strip of moving pictures
        vivid = (v >= 90) & (v - img[..., :3].min(2) >= 50) | (v >= 225)  # grey metal beside a fire is lighter too, but does not shine
        out = vivid & ((np.abs(img[..., :3].astype(int) - dark[..., :3]).sum(2) > 45) & (v >= dark[..., :3].max(2)) | (dark[..., 3] == 0))
    elif re.fullmatch(ALL, name):
        out = seen
    elif rule := next((r for r in BRIGHT if re.fullmatch(r, name)), None):
        out = v >= (BRIGHT[rule] or _gap(v[seen]))
    elif re.fullmatch(BLUE, name):
        out = img[..., 2].astype(int) - img[..., 0] >= 60
    else:
        return None
    return out & seen if (out & seen).any() else None


def packs(pack=None, dim=.4, slight=.5, extra=None):
    """Two resource packs (.zip, as bytes): the blocks without their shining pixels, and nothing but these. pack: a texture pack to start from instead of the game's own look."""
    files = {}
    if pack:
        with zipfile.ZipFile(pack) as z:
            files = {n: z.read(n) for n in z.namelist() if n.startswith("assets/minecraft/textures/") and not n.endswith("/")}
    home = assets_dir() / "textures/block"

    def raw(name):
        f = home / name
        return files.get(FOLDER + name) or (f.read_bytes() if f.is_file() else None)

    @functools.cache
    def read(name):
        b = raw(name + ".png")
        return None if b is None else np.array(Image.open(io.BytesIO(b)).convert("RGBA"))

    rest, only = dict(files), {}
    for name in sorted({f.stem for f in home.glob("*.png")}):
        on = shining(name, read, extra)
        if on is None:
            only[name] = np.zeros((16, 16, 4), "u1")  # a texture that a pack does not have comes from the game, so each one has to be there
            continue
        img = read(name)
        a, b = img.copy(), img.copy()
        a[on], b[~on] = 0, 0
        if re.fullmatch(WHOLE, name):
            a[..., :3] = a[..., :3] * dim
        if re.fullmatch(SLIGHT, name):
            b[..., :3] = b[..., :3] * slight
        rest[f"{FOLDER}{name}.png"], only[name] = a, b
        if moves := raw(name + ".png.mcmeta"):
            rest[f"{FOLDER}{name}.png.mcmeta"] = moves
            only[name + ".png.mcmeta"] = moves

    def done(content):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for n, d in {"pack.mcmeta": json.dumps({"pack": {"pack_format": 34, "description": "glow"}}).encode(), **content}.items():
                if isinstance(d, np.ndarray):
                    Image.fromarray(d).save(b := io.BytesIO(), "PNG")
                    d = b.getvalue()
                z.writestr(zipfile.ZipInfo(n), d)  # without a date: the same textures give the same file
        return out.getvalue()
    return done(rest), done({FOLDER + (n if n.endswith(".mcmeta") else n + ".png"): d for n, d in only.items()})
