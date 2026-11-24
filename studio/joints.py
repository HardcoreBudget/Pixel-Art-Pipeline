"""First-draft joints from a character's own parts: a joint sits where a child part meets its parent.

Used to give a cel-animated .pas a rig (zero-angle poses that carry only a pivot, so the picture is unchanged).
Contact is the child's pixels that overlap the parent; when they only touch, the child's pixels within one pixel
(8-neighbour) of the parent. No contact means no joint: the agent or the person places it.

  python3 -m studio.joints CHARACTER_DIR LAYER_PNG_DIR OUT_OPS.json
    reads character.json ("bones": {child layer name: parent layer name}) and l{layer}_f{frame}.png files,
    writes a plugin op list of pas.pose.set pivots for every frame.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np


def _dilate(m):
    p = np.pad(m, 1)
    out = np.zeros_like(m)
    h, w = m.shape
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            out |= p[dy:dy + h, dx:dx + w]
    return out


def _centre(m):
    """Centre of the pixels in the plugin's pixel-edge coordinates (the middle of column 21 is 21.5)."""
    ys, xs = np.nonzero(m)
    return (float(xs.mean()) + 0.5, float(ys.mean()) + 0.5)


def find_joints(masks, parents):
    """masks: {part name: bool array (y-down)}; parents: {child: parent}. Returns {part: (x, y)} in canvas pixels."""
    joints = {}
    for child, parent in parents.items():
        c, p = masks.get(child), masks.get(parent)
        if c is None or p is None or not c.any() or not p.any():
            continue
        contact = c & p
        if not contact.any():
            contact = c & _dilate(p)
        if contact.any():
            joints[child] = _centre(contact)
    for root in set(parents.values()) - set(parents):
        m = masks.get(root)
        if m is not None and m.any():
            joints[root] = _centre(m)
    return joints


def pose_ops(joints_by_frame, layer_index):
    """{frame: {part: (x, y)}}, {part: layer index} -> pas.pose.set ops that set only the pivot."""
    ops = []
    for frame in sorted(joints_by_frame):
        for part, (x, y) in sorted(joints_by_frame[frame].items(), key=lambda kv: layer_index[kv[0]]):
            ops.append({"do": "pas.pose.set", "args": {"layer": layer_index[part], "frame": frame,
                                                       "pivotX": round(x, 2), "pivotY": round(y, 2)}})
    return ops


def main(argv):
    char_dir, png_dir, out = Path(argv[0]), Path(argv[1]), Path(argv[2])
    manifest = json.loads((char_dir / "character.json").read_text())
    parents = manifest["bones"]
    names = manifest["layers"]                       # {layer name: index}, written by whoever exported the PNGs
    from PIL import Image
    frames = {}
    for f in png_dir.glob("l*_f*.png"):
        l, fr = map(int, re.match(r"l(\d+)_f(\d+)\.png", f.name).groups())
        frames.setdefault(fr, {})[l] = np.asarray(Image.open(f).convert("RGBA"))[:, :, 3] > 0
    by_name = {v: k for k, v in names.items()}
    joints = {fr: find_joints({by_name[l]: m for l, m in ms.items() if l in by_name}, parents) for fr, ms in frames.items()}
    ops = pose_ops(joints, names)
    path = manifest["directions"][next(iter(manifest["directions"]))]
    out.write_text(json.dumps({"ops": [{"open": path}] + ops + [{"save": True}]}, indent=0))
    missing = sorted({c for fr in joints for c in parents if c not in joints[fr]})
    print(f"{len(ops)} pivots over {len(joints)} frames; parts with no contact on some frame: {missing or 'none'}")


if __name__ == "__main__":
    main(sys.argv[1:])
