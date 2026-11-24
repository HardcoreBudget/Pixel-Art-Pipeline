"""Stage 0: the brief. Size, body, directions, animations, the review mode of each stage and who plays each role,
in brief.json beside the character's documents."""
import copy
import json
import os
import re
from pathlib import Path

from studio import bodies
from studio.skeleton import DIRECTIONS

REVIEW_STAGES = ["skeleton", "segment", "cels", "assembly"]
MODES = {"person", "judge", "auto"}
DEFAULT = {"prompt": "", "size": 64, "body": "biped", "directions": list(DIRECTIONS),
           "animations": [{"name": "walk", "template": "walk", "settings": {}, "fps": 10}],
           "review": {s: "person" for s in REVIEW_STAGES}, "roles": {"worker": "agent", "judge": None}}
_NAME = re.compile(r"^[a-z0-9_-]{1,32}$")


def path_for(size):
    """16-24 px characters are drawn pose by pose; 32 px and up are assembled from angle cels."""
    return "pose-drawing" if size < 32 else "cels"


def validate(b):
    if not isinstance(b.get("size"), int) or not 16 <= b["size"] <= 64:
        raise ValueError(f"size must be a whole number of pixels from 16 to 64, not {b.get('size')!r}")
    if b.get("body", "biped") not in bodies.ALL:
        raise ValueError(f"body must be one of {sorted(bodies.ALL)}, not {b.get('body')!r}")
    known = set(bodies.get(b.get("body", "biped")).parts)
    joints = set(bodies.get(b.get("body", "biped")).rest)
    for e in b.get("extras", []):
        n = e.get("name") if isinstance(e, dict) else None
        if not isinstance(n, str) or not _NAME.match(n) or "-" in n or n in known or n in joints:
            raise ValueError(f"extra {n!r}: a name needs lowercase letters, digits or _, not used by the body or another extra")
        if e.get("parent") not in known:
            raise ValueError(f"extra {n!r}: parent {e.get('parent')!r} is not a part of the body or an earlier extra")
        if e.get("kind", "rigid") not in bodies.EXTRA_KINDS:
            raise ValueError(f"extra {n!r}: kind must be one of {list(bodies.EXTRA_KINDS)}, not {e.get('kind')!r}")
        known.add(n)
    bad = [d for d in b.get("directions", []) if d not in DIRECTIONS]
    if bad or not b.get("directions"):
        raise ValueError(f"directions must be some of {DIRECTIONS}; not {bad or 'none'}")
    mi = b.get("mirror", {})
    if not isinstance(mi, dict) or any(t not in DIRECTIONS or s not in DIRECTIONS or t == s or s in mi
                                       or t not in b["directions"] or s not in b["directions"] for t, s in mi.items()):
        raise ValueError(f"mirror maps a listed direction to the listed one it is flipped from (e.g. {{'W': 'E'}}), not {mi!r}")
    for s in REVIEW_STAGES:
        m = b["review"].get(s)
        if m not in MODES:
            raise ValueError(f"review.{s} must be one of {sorted(MODES)}, not {m!r}")
    names = [a.get("name") for a in b.get("animations", [])]
    if not names or len(set(names)) != len(names) or not all(isinstance(n, str) and _NAME.match(n) for n in names):
        raise ValueError(f"animations need unique names of lowercase letters, digits, - or _: {names}")
    return b


def load(folder):
    folder = Path(folder)
    b = copy.deepcopy(DEFAULT)
    p = folder / "brief.json"
    if p.exists():
        got = json.loads(p.read_text())
        b.update({k: v for k, v in got.items() if k not in ("review", "roles")})
        b["review"].update(got.get("review", {}))
        b["roles"].update(got.get("roles", {}))
    elif (folder / "motion.json").exists():                   # step 2's single motion becomes the one animation
        b["animations"] = [json.loads((folder / "motion.json").read_text())]
    return b


def save(folder, b):
    validate(b)
    p = Path(folder) / "brief.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(b, indent=1))
    os.replace(tmp, p)
    return b
