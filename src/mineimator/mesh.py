"""Shapes from Blender: a .obj file as Mine-imator keeps finished scenery, a "<name>.meshcache" beside the project.

    hat = p.mesh("hat.obj", parent=steve["head"]).at(0, 0, 8)

One metre in Blender is one block. What looks to the front in Blender (-Y) looks to +Y here, like the mobs. A shape stands still in itself: export what should move as files of its own.
"""
import gzip
import io
import struct
from pathlib import Path

import numpy as np
from PIL import Image

LIMIT = 8192  # points across the finished picture


def _materials(path):
    """name: a picture, or one colour as a small one."""
    out, now = {}, None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if path.is_file() else ():
        word, _, rest = line.strip().partition(" ")
        if word == "newmtl":
            now = rest.strip()
        elif word == "Kd" and now not in out:  # Blender writes light values, a picture holds what one sees
            c = [float(v) for v in rest.split()[:3]]
            out[now] = Image.new("RGBA", (16, 16), tuple(round(255 * min(1, 12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055)) for v in c) + (255,))
        elif word == "map_Kd":
            name = rest.strip()
            pic = next((f for f in (Path(name), path.parent / name, path.parent / Path(name.replace("\\", "/")).name) if f.is_file()), None)
            if pic is None:
                raise ValueError(f"{path.name} wants the picture {name}, and it is not there; export from Blender again with Path Mode: Copy")
            out[now] = Image.open(pic).convert("RGBA")
    return out


def read(path):
    """The corners of all triangles of a .obj, three by three: places (x, y, z up; in blocks), normals, places on the picture, and the picture."""
    path = Path(path)
    v, vt, vn, corners, uses, pics, now = [], [], [], [], [], {}, ""
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        word, *rest = line.split() or [""]
        if word in ("v", "vt", "vn"):
            {"v": v, "vt": vt, "vn": vn}[word].append([float(q) for q in rest[:2 if word == "vt" else 3]])
        elif word == "mtllib":
            pics |= _materials(path.parent / line.split(None, 1)[1].strip())
        elif word == "usemtl":
            now = line.split(None, 1)[1].strip() if rest else ""
        elif word == "f":
            face = [[(int(q) - 1 if int(q) > 0 else len(kind) + int(q)) if q else -1 for q, kind in zip((*c.split("/"), "", "")[:3], (v, vt, vn))] for c in rest]
            for a, b in zip(face[1:], face[2:]):  # shortcut: a fan, wrong for faces with a dent; Blender's own "Triangulated Mesh" has none of them
                corners += face[0], a, b
                uses.append(now)
    if not corners:
        raise ValueError(f"no faces in {path.name}")
    at = np.array(corners)
    x, y, z = np.array(v)[at[:, 0]].T
    place = np.stack((x, z, y), 1)  # the file has y up and looks to +z
    flat = np.repeat(np.cross(place[2::3] - place[::3], place[1::3] - place[::3]), 3, 0)
    normal = flat if not vn else np.where(at[:, 2:] >= 0, np.array(vn)[at[:, 2]][:, [0, 2, 1]], flat)
    normal = normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
    uv = np.where(at[:, 1:2] >= 0, np.array(vt)[at[:, 1]], .5) if vt else np.full((len(at), 2), .5)

    # all pictures side by side on one: a shape can only have one
    names = list(dict.fromkeys(uses))
    sheets = [pics.get(n) or Image.new("RGBA", (16, 16), (200, 200, 200, 255)) for n in names]
    if len(sheets) > 1:
        wide, high = sum(s.width for s in sheets), max(s.height for s in sheets)
        if max(wide, high) > LIMIT:
            raise ValueError(f"the {len(sheets)} pictures of {path.name} together are {wide} wide, more than {LIMIT}; make them smaller")
        sheet, left = Image.new("RGBA", (wide, high)), 0
        which = np.repeat([names.index(n) for n in uses], 3)
        for i, s in enumerate(sheets):
            sheet.paste(s, (left, 0))
            own = uv[which == i].reshape(-1, 3, 2)
            own = (own - np.floor(own.min(1, keepdims=True) + 1e-6)).reshape(-1, 2).clip(0, 1)  # shortcut: a picture that repeats inside one triangle is cut off, bake it in Blender if needed
            edge = .5 / np.array(s.size)
            own = own.clip(edge, 1 - edge)
            uv[which == i] = np.stack(((left + own[:, 0] * s.width) / wide, 1 - (1 - own[:, 1]) * s.height / high), 1)
            left += s.width
    else:
        sheet = sheets[0]
    return place, normal, uv, sheet


def cache(place, normal, uv):
    """The bytes of the .meshcache: format 2, a size, then per kind of block a list of meshes. Everything goes into the first kind."""
    n = len(place)
    turned = lambda a: np.stack((-a[:, 1], a[:, 0], a[:, 2]), 1)  # Mine-imator turns scenery by a quarter
    pack = lambda a: ((a + 1) / 2 * 255).astype(np.uint32) @ np.array([1, 256, 65536], np.uint32)
    side = np.cross(normal, np.where(abs(normal[:, 2:]) < .9, (0., 0, 1), (1., 0, 0)))
    points = np.zeros(n, np.dtype([("at", "<f4", 3), ("normal", "<u4"), ("color", "<u4"), ("uv", "<f4", 2), ("data", "<u4"), ("tangent", "<u4")]))
    points["at"], points["normal"], points["color"] = turned(place) * 16, pack(turned(normal)), 0xFFFFFFFF
    points["uv"], points["tangent"] = uv * (1, -1) + (0, 1), pack(turned(side / np.linalg.norm(side, axis=1, keepdims=True)))
    order = np.arange(n, dtype="<u4").reshape(-1, 3)[:, ::-1]  # mirrored, so every triangle runs the other way round
    return gzip.compress(struct.pack(">B3q3q", 2, 0, 0, 0, 1, n, n) + points.tobytes() + order.tobytes() + bytes(8 * 60), mtime=0)  # nothing in the other kinds


def png(sheet):
    b = io.BytesIO()
    sheet.save(b, "PNG")
    return b.getvalue()
