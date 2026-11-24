"""Stage 6: motion. A joint's rotation (pitch about X, roll about Z, degrees) turns everything hanging from it;
templates give per-frame rotations and a root offset; forward kinematics turns them into 3D joints."""
import inspect
import math

import numpy as np

from studio import bodies


def _rot(pitch, roll):
    p, r = math.radians(pitch), math.radians(roll)
    rx = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    # roll: a child hanging down (+Y) swings toward +X (the character's left) for positive roll
    rz = np.array([[math.cos(r), math.sin(r), 0], [-math.sin(r), math.cos(r), 0], [0, 0, 1]])
    return rx @ rz


def _order(parents):
    out, seen = [], set()
    def visit(j):
        if j in seen:
            return
        if parents[j]:
            visit(parents[j])
        seen.add(j); out.append(j)
    for j in parents:
        visit(j)
    return out


def fk(rest, parents, rots, root_offset=(0, 0, 0)):
    R, pos = {}, {}
    for j in _order(parents):
        p = parents[j]
        local = _rot(*rots.get(j, (0, 0)))
        if p is None:
            pos[j] = np.add(rest[j], root_offset).astype(float)
            R[j] = local
        else:
            pos[j] = pos[p] + R[p] @ np.subtract(rest[j], rest[p])
            R[j] = R[p] @ local
    return {j: [float(v) for v in pos[j]] for j in pos}


def walk(frames=8, stride=28, knee=40, arm=22, elbow=12, bob=0.0):
    out = []
    for f in range(frames):
        ph = 2 * math.pi * f / frames
        s, c = math.sin(ph), math.cos(ph)
        out.append({"rots": {
            "hip_l": (stride * s, 0), "hip_r": (-stride * s, 0),
            "knee_l": (-knee * max(0.0, c), 0), "knee_r": (-knee * max(0.0, -c), 0),   # bent while swinging forward
            "shoulder_l": (-arm * s, 0), "shoulder_r": (arm * s, 0),                    # arms against the legs
            "elbow_l": (elbow, 0), "elbow_r": (elbow, 0)},
            "root": [0.0, -bob * (1 + math.cos(2 * ph)) / 2, 0.0]})   # extra lift when passing (the ground does the rest)
    return out


def run(frames=6, stride=40, knee=70, arm=35, elbow=60, bob=3.0):
    return walk(frames, stride, knee, arm, elbow, bob)


def idle(frames=8, breath=1.0, sway=2.0):
    out = []
    for f in range(frames):
        ph = 2 * math.pi * f / frames
        out.append({"rots": {"shoulder_l": (0, sway * math.sin(ph)), "shoulder_r": (0, -sway * math.sin(ph))},
                    "root": [0.0, -breath * (1 - math.cos(ph)) / 2, 0.0]})
    return out


LATERAL = {"hip_l": 0.0, "fshoulder_l": 0.25, "hip_r": 0.5, "fshoulder_r": 0.75}   # a walk's footfall sequence
LOWER = {"hip_l": "hock_l", "hip_r": "hock_r", "fshoulder_l": "felbow_l", "fshoulder_r": "felbow_r"}


def _quad(frames, stride, bend, phases, tail, bob, tail_rate=2):
    out = []
    for f in range(frames):
        ph = 2 * math.pi * f / frames
        rots = {}
        for upper, off in phases.items():
            q = ph - 2 * math.pi * off
            rots[upper] = (stride * math.sin(q), 0)
            rots[LOWER[upper]] = (-bend * max(0.0, math.cos(q)), 0)      # folded while it swings forward
        rots["tail_base"] = (0, tail * math.sin(tail_rate * ph))
        out.append({"rots": rots, "root": [0.0, -bob * (1 + math.cos(2 * ph)) / 2, 0.0]})
    return out


def quad_walk(frames=8, stride=22, bend=35, tail=10):
    return _quad(frames, stride, bend, LATERAL, tail, 0.0)


def quad_run(frames=6, stride=38, bend=60, tail=6, bob=3.0):
    """A gallop: both forelegs together, both hind legs together, half a cycle apart."""
    return _quad(frames, stride, bend, {"hip_l": 0.0, "hip_r": 0.0, "fshoulder_l": 0.5, "fshoulder_r": 0.5}, tail, bob, 1)


def quad_idle(frames=8, breath=1.0, tail=8):
    out = []
    for f in range(frames):
        ph = 2 * math.pi * f / frames
        out.append({"rots": {"tail_base": (0, tail * math.sin(ph)), "neck": (2 * math.sin(ph), 0)},
                    "root": [0.0, -breath * (1 - math.cos(ph)) / 2, 0.0]})
    return out


def wing_fly(frames=8, flap=40, tip=25, lag=0.6, bob=2.0, tuck=40):
    """Wings beat together (positive roll lifts the left wing, negative the right); the wrists follow a little late;
    the legs tuck back; the body rises on the down-stroke. Not grounded."""
    out = []
    for f in range(frames):
        ph = 2 * math.pi * f / frames
        a, b = flap * math.sin(ph), tip * math.sin(ph - lag)
        out.append({"rots": {"wshoulder_l": (0, a), "wshoulder_r": (0, -a), "wwrist_l": (0, b), "wwrist_r": (0, -b),
                             "hip_l": (-tuck, 0), "hip_r": (-tuck, 0), "knee_l": (tuck, 0), "knee_r": (tuck, 0)},
                    "root": [0.0, -bob * math.sin(ph), 0.0]})
    return out


def wing_idle(frames=8, breath=1.0, fold=6, tail=6):
    out = []
    for f in range(frames):
        ph = 2 * math.pi * f / frames
        a = fold * math.sin(ph)
        out.append({"rots": {"wshoulder_l": (0, a), "wshoulder_r": (0, -a), "tail_base": (0, tail * math.sin(ph))},
                    "root": [0.0, -breath * (1 - math.cos(ph)) / 2, 0.0]})
    return out


def wing_walk(frames=8, stride=24, knee=36, bob=0.0):
    return walk(frames, stride, knee, arm=0, elbow=0, bob=bob)


TEMPLATES = {"walk": walk, "idle": idle, "run": run}             # the biped's (kept for callers)
BODY_TEMPLATES = {"biped": TEMPLATES, "quadruped": {"walk": quad_walk, "run": quad_run, "idle": quad_idle},
                  "winged": {"fly": wing_fly, "idle": wing_idle, "walk": wing_walk},
                  "object": {"idle": lambda frames=8: [{} for _ in range(frames)]}}
GROUNDED = {"walk", "idle"}          # the lowest foot stays on the rest ground line; a run has a flight phase
FEET = bodies.BIPED.feet
LEGS = bodies.leg_joints(bodies.BIPED)   # a grounded lift raises the rest only


def _to_ground(joints, ground, feet=FEET):
    low = max(joints[f][1] for f in feet if f in joints)
    return {j: [p[0], p[1] + ground - low, p[2]] for j, p in joints.items()}


CHANNELS = ("spin", "cels", "move", "hide")


def _check_channels(spec, body):
    for k, key in enumerate(spec.get("keyframes", [])):
        for c in CHANNELS:
            v = key.get(c, [] if c == "hide" else {})
            names = v if c == "hide" else list(v)
            bad = [n for n in names if n not in body.parts]
            if bad:
                raise ValueError(f"keyframe {k}: {c} names {bad}, not parts of the {body.name} body")
            if c == "spin" and any(n not in body.spin for n in names):
                raise ValueError(f"keyframe {k}: spin names {[n for n in names if n not in body.spin]}: not spinning parts")
    bad = [n for n in spec.get("spin", {}) if n not in body.spin]
    if bad:
        raise ValueError(f"spin names {bad}: not spinning parts of this body (extras of kind spin)")


def frame_channels(spec, frames):
    """Per frame: the keyframe channels (spin, cels, move, hide); an animation's "spin": {part: degrees per frame}
    turns a spinning part steadily on top of any template (gears turning through an idle)."""
    keys = spec.get("keyframes") or [{} for _ in range(frames)]
    out = []
    for i, k in enumerate(keys[:frames]):
        ch = {c: k[c] for c in CHANNELS if c in k}
        if spec.get("spin"):
            ch["spin"] = {n: ch.get("spin", {}).get(n, 0) + r * i for n, r in spec["spin"].items()} | \
                         {n: v for n, v in ch.get("spin", {}).items() if n not in spec["spin"]}
        out.append(ch)
    return out


def motion_frames(spec, rest, parents, body=None):
    body = bodies.resolve(body)
    _check_channels(spec, body)
    if "keyframes" not in spec and spec.get("template") not in body.motions:
        raise ValueError(f"the {body.name} body has no {spec.get('template')!r} motion; it has: {', '.join(body.motions)}")
    if "keyframes" in spec:
        keys = spec["keyframes"]
    else:
        fn = BODY_TEMPLATES.get(body.name, TEMPLATES)[spec["template"]]
        takes = [n for n in inspect.signature(fn).parameters]
        bad = [k for k in spec.get("settings", {}) if k not in takes]
        if bad:
            raise ValueError(f"the {body.name} {spec['template']} takes {', '.join(takes)}; not {', '.join(bad)}")
        keys = fn(**spec.get("settings", {}))
    out = [fk(rest, parents, {j: tuple(v) for j, v in k.get("rots", {}).items()}, k.get("root", (0, 0, 0))) for k in keys]
    feet = body.feet
    if spec.get("ground", spec.get("template") in GROUNDED) and feet and all(f in rest for f in feet):
        ground = max(rest[f][1] for f in feet)
        lift = [k.get("root", (0, 0, 0))[1] for k in keys]          # a template's extra lift rides on top
        legs = bodies.leg_joints(body)
        out = [{j: [p[0], p[1] + (0 if j in legs else l), p[2]] for j, p in _to_ground(f, ground, feet).items()}
               for f, l in zip(out, lift)]
    return out


def parse_prompt(text):
    t = text.lower()
    for word, template in (("run", "run"), ("walk", "walk"), ("idle", "idle"), ("breath", "idle")):
        if word in t:
            return {"name": template, "template": template, "settings": {}, "fps": 10}
    return None
