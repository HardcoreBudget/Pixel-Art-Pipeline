"""Stage 5: the cel library. Each part needs a few turned versions per view; the plugin's RotSprite drafts them in
a cels document (one layer per part, one frame per angle), the agent cleans them, the person approves each."""
import json
import math
import os
import threading
from pathlib import Path

from studio import bodies
from studio.segment import PART_ORDER

PART_RIG = bodies.BIPED.rig
PART_PARENT = bodies.BIPED.part_parent


def hinges(body=None):
    """{part: the parts it turns against (its parent and its children)}: where its hidden fill may lie."""
    pp = bodies.resolve(body).part_parent
    out = {p: ({q} if q else set()) for p, q in pp.items()}
    for p, q in pp.items():
        if q:
            out[q].add(p)
    return out


def delta_angle(rest2d, posed2d, part, min_len=2.0, body=None):
    _, (a, b) = bodies.resolve(body).rig[part]
    rx, ry = rest2d[b][0] - rest2d[a][0], rest2d[b][1] - rest2d[a][1]
    px, py = posed2d[b][0] - posed2d[a][0], posed2d[b][1] - posed2d[a][1]
    if math.hypot(rx, ry) < min_len or math.hypot(px, py) < min_len:
        return 0.0
    d = math.degrees(math.atan2(py, px) - math.atan2(ry, rx))
    d = (d + 180) % 360 - 180
    return 180.0 if d == -180 else round(d, 6) + 0.0


def quantize(a, step):
    return int(math.floor(a / step + 0.5) * step) or 0


def step_for(height):
    return 15 if height >= 48 else 30


def norm_angle(a):
    """Degrees into (-180, 180], the range delta_angle gives."""
    a = (a + 180) % 360 - 180
    return 180 if a == -180 else a


def needed_by_part(frames2d, rest2d, step, parts, body=None, extra=None):
    """Per part, every quantized angle the frames turn it to: a spinning part needs its whole circle, a held item
    every angle of its forearm (it rides the forearm's cel), a loose part the angles its moves give it (extra)."""
    body = bodies.resolve(body)
    out = {p: {0} for p in parts}
    for p in parts:
        if p in body.spin:
            out[p] |= {norm_angle(a) for a in range(0, 360, step)}
    for f in frames2d:
        for p in parts:
            d = delta_angle(rest2d, f, p, body=body)
            q = quantize(d, step)
            out[p].add(q)
            if abs(abs(d - q) - step / 2) < 1e-6:                  # a tie: the placement may take either neighbour
                out[p].add(quantize(2 * d - q, step))
    for p, angs in (extra or {}).items():
        if p in out:
            out[p] |= {quantize(a, step) for a in angs}
    for p in parts:
        q = body.part_parent.get(p)
        if "hand" in body.parts[p] and q in out:
            out[p] |= out[q]
    return {p: sorted(v) for p, v in out.items()}


def needed_angles(frames2d, rest2d, step, parts, body=None, extra=None):
    """Every angle any part needs: the cels document's frames (one per angle)."""
    return sorted(set().union(*needed_by_part(frames2d, rest2d, step, parts, body=body, extra=extra).values()))


def cel_ops(asset, part_pngs, angles, pivots, width, height, body=None, part_angles=None):
    """One layer per part, one frame per angle; a part is drawn only on the frames of the angles it needs."""
    parts = [p for p in bodies.resolve(body).order if p in part_pngs]
    need = lambda p, a: part_angles is None or a in part_angles.get(p, angles)
    ops = [{"create": {"path": asset, "width": int(width), "height": int(height), "mode": "Rgba32"}}]
    for i, p in enumerate(parts):
        if i == 0:
            ops += [{"do": "pas.layer.importPng", "args": {"path": part_pngs[p], "layer": 0, "frame": 0}},
                    {"do": "pas.layer.properties", "args": {"layer": 0, "name": p}}]
        else:
            ops.append({"do": "pas.layer.importPng", "args": {"path": part_pngs[p], "name": p, "frame": 0}})
    for k in range(1, len(angles)):
        ops.append({"do": "pas.frame.add", "args": {"index": k}})
        for i, p in enumerate(parts):
            if need(p, angles[k]):
                ops.append({"do": "pas.layer.importPng", "args": {"path": part_pngs[p], "layer": i, "frame": k}})
    for k, a in enumerate(angles):
        if a == 0:
            continue
        for i, p in enumerate(parts):
            if not need(p, a):
                continue
            px, py = pivots[p]
            ops.append({"do": "pas.transform.free", "args": {"layer": i, "frame": k, "angle": a, "pivotX": px, "pivotY": py, "clean": True}})
    return ops + [{"save": True}]


def export_ops(asset, parts, angles, out_dir, part_angles=None):
    ops = [{"open": asset}]
    for i, p in enumerate(parts):
        for k, a in enumerate(angles):
            if part_angles is not None and a not in part_angles.get(p, angles):
                continue
            ops.append({"query": "pas.layer.exportPng", "args": {"layer": i, "frame": k, "out": str(Path(out_dir) / f"{p}_{a}.png"), "overwrite": True}})
    return ops


def state_key(name):
    return f"state:{name}"


def cel_png(part, angle_or_state):
    """A cel's exported file name: <part>_<angle>.png or <part>_state_<name>.png."""
    s = str(angle_or_state)
    return f"{part}_state_{s[6:]}.png" if s.startswith("state:") else f"{part}_{int(angle_or_state)}.png"


def state_ops(asset, layer, frame, png, new=True):
    """A state cel: a frame of its own in the cels document, holding png on the part's layer."""
    ops = [{"open": asset}]
    if new:
        ops.append({"do": "pas.frame.add", "args": {"index": frame}})
    ops += [{"do": "pas.pixels.clear", "args": {"layer": layer, "frame": frame}},
            {"do": "pas.layer.importPng", "args": {"path": str(png), "layer": layer, "frame": frame}}, {"save": True}]
    return ops


class CelStore:
    def __init__(self, path):
        self.path = Path(path)
        self._mu = threading.Lock()
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}

    def _save(self):
        tmp = self.path.with_suffix(".tmp"); tmp.write_text(json.dumps(self.data, indent=1)); os.replace(tmp, self.path)

    def set_built(self, d, parts, angles, states=None, part_angles=None):
        with self._mu:
            self.data[d] = {"parts": list(parts), "angles": list(angles), "approved": [], "states": states or {}}
            if part_angles is not None:
                self.data[d]["part_angles"] = {p: list(v) for p, v in part_angles.items()}
            self._save()

    def add_state(self, d, part, name, frame):
        with self._mu:
            self.data[d].setdefault("states", {}).setdefault(part, {})[name] = int(frame)
            key = f"{part}|{state_key(name)}"
            if key in self.data[d]["approved"]:
                self.data[d]["approved"].remove(key)     # a redrawn state needs a new look
            self._save()

    def keys(self, d):
        """Every cel of a direction: (part, angle) for the turned ones, (part, "state:NAME") for the drawn ones."""
        e = self.data.get(d) or {}
        own = e.get("part_angles") or {}
        out = [(p, a) for p in e.get("parts", []) for a in own.get(p, e.get("angles", []))]
        out += [(p, state_key(n)) for p, ns in e.get("states", {}).items() for n in ns]
        return out

    def toggle(self, d, part, angle):
        with self._mu:
            key = f"{part}|{_k(angle)}"
            ap = self.data[d]["approved"]
            on = key not in ap
            ap.append(key) if on else ap.remove(key)
            self._save()
            return on

    def approve_all(self, d):
        with self._mu:
            e = self.data[d]
            e["approved"] = [f"{p}|{_k(a)}" for p, a in self.keys(d)]
            self._save()

    def approved(self, d, part, angle):
        return f"{part}|{_k(angle)}" in self.data.get(d, {}).get("approved", [])


def _k(angle):
    s = str(angle)
    return s if s.startswith("state:") else str(int(angle))


def angles_of(e):
    """What placement chooses from: each part's own angles when the build recorded them, else the shared list."""
    return e.get("part_angles") or e["angles"]
