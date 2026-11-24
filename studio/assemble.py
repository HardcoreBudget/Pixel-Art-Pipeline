"""Stage 7: assembly. Project each motion frame into a view, pick each part's nearest approved cel, place it by
whole pixels (with hysteresis so anchored parts hold still), order parts by depth, write frames and a tag."""
import math

import numpy as np

from studio import bodies
from studio.cels import delta_angle, norm_angle
from studio.skeleton import project

HOLD_PX = 0.75
HOLD_STEP = 0.75            # of the cel step: a part changes cel only when the motion is this far from the shown one


def _step(angles):
    a = sorted(angles)
    return min((b - x for x, b in zip(a, a[1:])), default=float("inf"))


def to_screen(j3, yaw, offset, scale):
    u, v = project(j3, yaw)
    return (float(offset[0] + scale * u), float(offset[1] + scale * v))


def depth(j3, yaw):
    t = math.radians(yaw)
    return -j3[0] * math.sin(t) + j3[2] * math.cos(t)


def draw_order(rest3d, yaw, parts, body=None):
    """Back to front by depth; a tie (the head and torso on one spine) goes by PART_ORDER, never by input order."""
    body = bodies.resolve(body)
    tie = {p: k for k, p in enumerate(body.order)}

    def key(p):
        _, (a, b) = body.rig[p]
        if a not in rest3d or b not in rest3d:
            return (0.0, 0, tie.get(p, 0))
        mid = np.add(rest3d[a], rest3d[b]) / 2
        d = round(depth(mid, yaw), 6)
        return (d - 1e-3, 0, tie.get(p, 0)) if "hand" in body.parts[p] else (d, 1, tie.get(p, 0))   # an item just behind its forearm
    return sorted(parts, key=key)


class Placer:
    def __init__(self):
        self.last = {}
        self.angles = {}                                  # the cel angle each part showed last frame

    def place(self, part, ideal):
        prev = self.last.get(part)
        out = []
        for k in (0, 1):
            r = int(math.floor(ideal[k] + 0.5))
            if prev is not None and abs(ideal[k] - prev[k]) < HOLD_PX:
                r = prev[k]
            out.append(r)
        self.last[part] = tuple(out)
        return tuple(out)


def _slide(rest2d, posed2d, part, body=None):
    """A bone the view shortens (a knee bent toward the camera) slides its cel toward its pivot by the lost length,
    so the far end (the foot) lands where the skeleton puts it; the cel overlaps its parent the way a pixel artist
    draws a foreshortened limb. Never longer; an item rides its hand."""
    body = bodies.resolve(body)
    if "hand" in body.parts.get(part, {}):
        return (0.0, 0.0)
    _, (a, b) = body.rig[part]
    if a not in rest2d or b not in rest2d or a not in posed2d or b not in posed2d:
        return (0.0, 0.0)
    lr = math.dist(rest2d[a], rest2d[b])
    vx, vy = posed2d[b][0] - posed2d[a][0], posed2d[b][1] - posed2d[a][1]
    lp = math.hypot(vx, vy)
    if lp < 1e-6 or lp >= lr:
        return (0.0, 0.0)
    return (-(lr - lp) * vx / lp, -(lr - lp) * vy / lp)


def _parents_first(parts, body=None):
    pp = bodies.resolve(body).part_parent

    def depth(p):
        n = 0
        while pp.get(p):
            p = pp[p]; n += 1
        return n
    return sorted(parts, key=depth)


def _arc(a, b):
    return abs(norm_angle(a - b))


def place_frame(rest2d, posed2d, parts, angles, placer, body=None, channels=None, all_angles=None):
    """A child's whole-pixel offset is its parent's plus its own rounded (and held) offset from the parent, so
    when only the parent moves the joint between them cannot open by a rounding pixel. channels: this frame's
    keyframe channels ({"spin": {part: degrees}}: a spinning part turns by that on top of its parent)."""
    body = bodies.resolve(body)
    spin = (channels or {}).get("spin", {})
    own = angles if isinstance(angles, dict) else {}             # each part's own cel angles, or one shared list
    shared = all_angles or (sorted(set().union(*own.values())) if own else angles)
    angles_for = lambda p: own.get(p, shared)
    out, ideal = {}, {}
    for p in _parents_first(parts, body):
        pivot, _ = body.rig[p]
        if pivot not in rest2d or pivot not in posed2d:
            continue
        q = body.part_parent.get(p)
        if "hand" in body.parts[p] and q in out:
            # an item rides the hand its forearm's cel draws: the forearm's angle, and the offset that cel turned
            # about the elbow gives the hand (the posed hand differs by the cel step and the foreshortening slide)
            a = out[q]["angle"]
            placer.angles[p] = a
            e, h = rest2d[body.rig[q][0]], rest2d[pivot]
            t = math.radians(a)
            vx, vy = h[0] - e[0], h[1] - e[1]
            rel = (vx * math.cos(t) - vy * math.sin(t) - vx, vx * math.sin(t) + vy * math.cos(t) - vy)
            ideal[p] = (ideal[q][0] + rel[0], ideal[q][1] + rel[1])
            out[p] = {"angle": a, "dx": out[q]["dx"] + int(math.floor(rel[0] + 0.5)), "dy": out[q]["dy"] + int(math.floor(rel[1] + 0.5)),
                      "ix": round(ideal[p][0], 3), "iy": round(ideal[p][1], 3)}
            continue
        d = delta_angle(rest2d, posed2d, p, body=body)
        if p in body.spin:
            d = norm_angle(d + spin.get(p, 0))
        mine = angles_for(p)
        a = min(mine, key=lambda x: (_arc(x, d), abs(x)))
        prev = placer.angles.get(p)
        if prev in mine and _arc(d, prev) < HOLD_STEP * _step(shared):
            a = prev                                       # a cel holds until the motion is well past it
        placer.angles[p] = a
        ideal[p] = (posed2d[pivot][0] - rest2d[pivot][0] + _slide(rest2d, posed2d, p, body)[0],
                    posed2d[pivot][1] - rest2d[pivot][1] + _slide(rest2d, posed2d, p, body)[1])
        if q in out:
            rx, ry = placer.place(p, (ideal[p][0] - ideal[q][0], ideal[p][1] - ideal[q][1]))
            dx, dy = out[q]["dx"] + rx, out[q]["dy"] + ry
        else:
            dx, dy = placer.place(p, ideal[p])
        out[p] = {"angle": a, "dx": dx, "dy": dy, "ix": round(ideal[p][0], 3), "iy": round(ideal[p][1], 3)}
    return _channels(out, angles_for, body, channels or {})


def _channels(out, angles, body, ch):
    angles_for = angles if callable(angles) else (lambda p: angles)
    """A frame's drawn states, loose parts and hidden parts, on top of the rig's placement."""
    for p, name in ch.get("cels", {}).items():
        if p in out:
            out[p]["state"] = name
            out[p]["angle"] = 0
    kids = {}
    for p, q in body.part_parent.items():
        kids.setdefault(q, []).append(p)
    for p, mv in ch.get("move", {}).items():
        if p not in out:
            continue
        stack = [p]
        while stack:                                    # the part and everything hanging from it
            q = stack.pop()
            if q in out:
                out[q]["dx"] += int(mv[0]); out[q]["dy"] += int(mv[1])
            stack += kids.get(q, [])
        if len(mv) > 2 and not out[p].get("state"):
            out[p]["angle"] = min(angles_for(p), key=lambda x: (_arc(x, mv[2]), abs(x)))
        out[p]["loose"] = True                          # no crack, jitter or stray check against its parent
    for p in ch.get("hide", []):
        out.pop(p, None)
    return out


def compose_part(cel, dx, dy):
    h, w = cel.shape[:2]
    out = np.zeros_like(cel)
    ys, ye = max(0, dy), min(h, h + dy)
    xs, xe = max(0, dx), min(w, w + dx)
    if ys < ye and xs < xe:
        out[ys:ye, xs:xe] = cel[ys - dy:ye - dy, xs - dx:xe - dx]
    return out


def reorder_ops(names, desired):
    sim = list(names)
    others = [n for n in sim if n not in desired]
    ops = []
    for k, n in enumerate(desired):
        to = len(others) + k
        i = sim.index(n)
        if i != to:
            ops.append({"do": "pas.layer.move", "args": {"layer": i, "to": to}})
            sim.insert(to, sim.pop(i))
    return ops


def first_frame(tags, name, frames):
    """Where an animation's frames will start once it is (re)assembled: after every frame it does not own."""
    own = next((t for t in tags if t["name"] == name), None)
    return frames - (own["to"] - own["from"] + 1 if own else 0)


def assembly_ops(asset, frame_pngs, layer_index, tags, name, fps, frames):
    """Replaces the animation called name (its tag and frames) and leaves every other animation as it is; the new
    frames go at the end of the document. tags: the document's tag list; frames: its frame count."""
    ops = [{"open": asset}]
    own = next((t for t in tags if t["name"] == name), None)
    if own:
        ops.append({"do": "pas.tag.remove", "args": {"tag": own["index"]}})   # the tag first: it dies with its frames
        for f in range(own["to"], own["from"] - 1, -1):
            ops.append({"do": "pas.frame.remove", "args": {"frame": f}})
    start = first_frame(tags, name, frames)
    ms = max(1, int(round(1000 / fps)))
    for i, parts in enumerate(frame_pngs):
        f = start + i
        ops.append({"do": "pas.frame.add", "args": {"index": f}})
        for part, path in parts.items():
            if part in layer_index:
                ops.append({"do": "pas.layer.importPng", "args": {"path": path, "layer": layer_index[part], "frame": f}})
        ops.append({"do": "pas.frame.duration", "args": {"frame": f, "durationMs": ms}})
    if frame_pngs:
        ops.append({"do": "pas.tag.add", "args": {"name": name, "from": start, "to": start + len(frame_pngs) - 1,
                                                  "direction": "Forward", "loops": True}})
    return ops + [{"save": True}]
