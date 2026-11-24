"""Stage data on disk (skeleton.json, label maps) and the plugin op lists that put it into the .pas."""
import json
import math
import os
import threading
from pathlib import Path

import numpy as np
from PIL import Image

from studio import bodies
from studio.segment import PART_ORDER, PARTS

LIMBS = ["upper_arm_l", "forearm_l", "upper_arm_r", "forearm_r", "thigh_l", "shin_l", "thigh_r", "shin_r"]


class SkeletonStore:
    def __init__(self, path):
        self.path = Path(path)
        self._mu = threading.Lock()
        self.data = (json.loads(self.path.read_text()) if self.path.exists()
                     else {"template": "biped", "views": {}, "solved": None, "approved": []})

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1))
        os.replace(tmp, self.path)

    def set_view(self, direction, joints):
        with self._mu:
            self.data["views"][direction] = {j: [float(x), float(y)] for j, (x, y) in joints.items()}
            self._save()

    def set_joint(self, direction, joint, x, y):
        with self._mu:
            self.data["views"].setdefault(direction, {})[joint] = [float(x), float(y)]
            if direction in self.data["approved"]:
                self.data["approved"].remove(direction)        # a moved joint needs a new look
            self._save()

    def set_solved(self, res):
        with self._mu:
            self.data["solved"] = res
            self._save()

    def approve(self, direction):
        with self._mu:
            if direction not in self.data["approved"]:
                self.data["approved"].append(direction)
            self._save()

    def unapprove(self, direction):
        with self._mu:
            if direction in self.data["approved"]:
                self.data["approved"].remove(direction)
            self._save()


def create_ops(asset_path, png_path, width, height):
    return [{"create": {"path": asset_path, "width": int(width), "height": int(height), "mode": "Rgba32"}},
            {"do": "pas.layer.importPng", "args": {"path": str(png_path), "layer": 0}},
            {"do": "pas.layer.properties", "args": {"layer": 0, "name": "design"}},
            {"save": True}]


def joint_mark_ops(asset_path, joints):
    ops = [{"open": asset_path}]
    for j, (x, y) in joints.items():
        ops.append({"do": "pas.marks.point", "args": {"frame": 0, "name": f"j.{j}", "x": int(math.floor(x)), "y": int(math.floor(y))}})
    return ops + [{"save": True}]


def write_part_pngs(rgba, labels, out_dir, direction, extra=None, body=None):
    """One PNG per part present in labels, plus extra {part: rgba} (stand-ins); a part image left from an earlier
    split of this direction is deleted, so a part that is gone cannot come back."""
    parts = bodies.resolve(body).parts
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob(f"{direction}_*.png"):
        if old.stem[len(direction) + 1:] in parts:
            old.unlink()
    pngs = {}
    for name, img in (extra or {}).items():
        p = out_dir / f"{direction}_{name}.png"
        Image.fromarray(img, "RGBA").save(p)
        pngs[name] = str(p)
    for i, name in enumerate(parts):
        m = labels == i
        if not m.any():
            continue
        img = np.zeros_like(rgba); img[m] = rgba[m]
        p = out_dir / f"{direction}_{name}.png"
        Image.fromarray(img, "RGBA").save(p)
        pngs[name] = str(p)
    return pngs


def part_layer_ops(asset_path, part_pngs, design_layer=0, existing=None, body=None):
    """existing: the document's layer names in index order (or {name: index}). A part that already has a layer is
    cleared and re-imported into its first one; a part layer whose part is gone, and every later layer repeating a
    part's name, is removed first (highest first, so the other indices hold); new parts go last."""
    if isinstance(existing, dict):
        existing = [n for n, _ in sorted(existing.items(), key=lambda kv: kv[1])]
    order = bodies.resolve(body).order
    names = list(existing or [])
    seen, gone = set(), []
    for i, n in enumerate(names):
        if n in order:
            if n not in part_pngs or n in seen:
                gone.append(i)
            seen.add(n)
    ops = [{"open": asset_path},
           {"do": "pas.layer.properties", "args": {"layer": design_layer, "visible": False, "locked": True}}]
    ops += [{"do": "pas.layer.remove", "args": {"layer": i}} for i in sorted(gone, reverse=True)]
    kept = [n for i, n in enumerate(names) if i not in set(gone)]
    for name in order:
        if name in part_pngs and name in kept:
            i = kept.index(name)
            ops += [{"do": "pas.pixels.clear", "args": {"layer": i, "frame": 0}},
                    {"do": "pas.layer.importPng", "args": {"path": part_pngs[name], "layer": i, "frame": 0}}]
    for name in order:
        if name in part_pngs and name not in kept:
            ops.append({"do": "pas.layer.importPng", "args": {"path": part_pngs[name], "name": name}})
    return ops + [{"save": True}]


def fill_check_ops(asset_path, layer_of, pivots, out_dir, degrees=40, limbs=None):
    ops = [{"open": asset_path}]
    for part in (LIMBS if limbs is None else limbs):
        if part not in layer_of or part not in pivots:
            continue
        px, py = pivots[part]
        for sign in (1, -1):
            ops.append({"query": "pas.check.pose", "args": {
                "frame": 0, "turns": [layer_of[part], sign * degrees, px, py, px, py, 1],
                "out": str(Path(out_dir) / f"fill_{part}_{'p' if sign > 0 else 'm'}{degrees}.json"), "overwrite": True}})
    return ops


def labels_path(character, direction):
    p = Path(character.render_dir) / "labels" / f"{direction}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def save_labels(path, labels):
    Image.fromarray((labels.astype(np.int32) + 1).astype(np.uint16)).save(path)


def load_labels(path):
    return np.asarray(Image.open(path)).astype(np.int16) - 1
