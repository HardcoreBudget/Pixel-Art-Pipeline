"""Bodies as data: every stage reads its joints, parts and rig from a Body, so a four-legged animal, a winged beast
or an object goes through the same stages as a biped.

Body coordinates: X = the character's own left, Y down (0 top, 1 soles, in figure heights), Z forward."""
from dataclasses import dataclass, field, replace


@dataclass(frozen=True)
class Body:
    name: str
    rest: dict                     # joint -> (x, y, z)
    parents: dict                  # joint -> parent joint or None
    root: str
    scale_from: tuple              # two joints whose vertical span sets each view's scale in solve
    parts: dict                    # part -> {"bones": [(a, b)], "radius": r} or a held item {"bones": [], "hand": joint}
    rig: dict                      # part -> (pivot joint, (a, b) the bone whose direction the part turns with)
    part_parent: dict              # part -> parent part or None
    order: tuple                   # back to front as seen from the S view: breaks depth ties
    limb_pairs: tuple = ()         # base names of _l/_r parts: a far one the view hides gets a stand-in
    feet: tuple = ()               # joints that stand on the ground
    caps: dict = field(default_factory=dict)   # part -> joint: the part never reaches more than 1 px below it
    width: tuple = None            # (row_from, row_to, half_width) for the front-view width factor; None: no widening
    motions: tuple = ()            # template motions this body offers
    spin: frozenset = frozenset()  # parts that spin about their pivot (a full circle of cels)
    centre_top: bool = False       # read the top on the centre line (a sword raised beside a biped's head)


BIPED = Body(
    name="biped",
    # A chibi-to-heroic middle ground (about 3 heads); the person drags joints where the art differs.
    rest={
        "head": (0.0, 0.16, 0.0), "neck": (0.0, 0.33, 0.0), "chest": (0.0, 0.44, 0.0), "pelvis": (0.0, 0.60, 0.0),
        "shoulder_l": (0.15, 0.37, 0.0), "elbow_l": (0.19, 0.49, 0.02), "hand_l": (0.20, 0.60, 0.05),
        "shoulder_r": (-0.15, 0.37, 0.0), "elbow_r": (-0.19, 0.49, 0.02), "hand_r": (-0.20, 0.60, 0.05),
        "hip_l": (0.07, 0.63, 0.0), "knee_l": (0.08, 0.80, 0.02), "foot_l": (0.08, 0.96, 0.04),
        "hip_r": (-0.07, 0.63, 0.0), "knee_r": (-0.08, 0.80, 0.02), "foot_r": (-0.08, 0.96, 0.04),
    },
    parents={
        "pelvis": None, "chest": "pelvis", "neck": "chest", "head": "neck",
        "shoulder_l": "chest", "elbow_l": "shoulder_l", "hand_l": "elbow_l",
        "shoulder_r": "chest", "elbow_r": "shoulder_r", "hand_r": "elbow_r",
        "hip_l": "pelvis", "knee_l": "hip_l", "foot_l": "knee_l",
        "hip_r": "pelvis", "knee_r": "hip_r", "foot_r": "knee_r",
    },
    root="pelvis", scale_from=("pelvis", "neck"),
    parts={
        "head": {"bones": [("neck", "head")], "radius": 0.16},
        "torso": {"bones": [("pelvis", "chest"), ("chest", "neck"), ("chest", "shoulder_l"), ("chest", "shoulder_r"),
                            ("pelvis", "hip_l"), ("pelvis", "hip_r")], "radius": 0.13},
        "upper_arm_l": {"bones": [("shoulder_l", "elbow_l")], "radius": 0.05},
        "forearm_l": {"bones": [("elbow_l", "hand_l")], "radius": 0.06},
        "upper_arm_r": {"bones": [("shoulder_r", "elbow_r")], "radius": 0.05},
        "forearm_r": {"bones": [("elbow_r", "hand_r")], "radius": 0.06},
        "thigh_l": {"bones": [("hip_l", "knee_l")], "radius": 0.06},
        "shin_l": {"bones": [("knee_l", "foot_l")], "radius": 0.06},
        "thigh_r": {"bones": [("hip_r", "knee_r")], "radius": 0.06},
        "shin_r": {"bones": [("knee_r", "foot_r")], "radius": 0.06},
        # Held items: pixels far from every bone, given to the nearer hand; they move rigidly with it.
        "item_l": {"bones": [], "radius": None, "hand": "hand_l"},
        "item_r": {"bones": [], "radius": None, "hand": "hand_r"},
    },
    rig={
        "head": ("neck", ("neck", "head")), "torso": ("pelvis", ("pelvis", "chest")),
        "upper_arm_l": ("shoulder_l", ("shoulder_l", "elbow_l")), "forearm_l": ("elbow_l", ("elbow_l", "hand_l")),
        "item_l": ("hand_l", ("elbow_l", "hand_l")),
        "upper_arm_r": ("shoulder_r", ("shoulder_r", "elbow_r")), "forearm_r": ("elbow_r", ("elbow_r", "hand_r")),
        "item_r": ("hand_r", ("elbow_r", "hand_r")),
        "thigh_l": ("hip_l", ("hip_l", "knee_l")), "shin_l": ("knee_l", ("knee_l", "foot_l")),
        "thigh_r": ("hip_r", ("hip_r", "knee_r")), "shin_r": ("knee_r", ("knee_r", "foot_r")),
    },
    part_parent={"head": "torso", "torso": None,
                 "upper_arm_l": "torso", "forearm_l": "upper_arm_l", "item_l": "forearm_l",
                 "upper_arm_r": "torso", "forearm_r": "upper_arm_r", "item_r": "forearm_r",
                 "thigh_l": "torso", "shin_l": "thigh_l", "thigh_r": "torso", "shin_r": "thigh_r"},
    # Both sides read as near enough at eye level that arms go over the torso and legs under it; a grip under the fingers.
    order=("thigh_r", "shin_r", "thigh_l", "shin_l", "torso", "head",
           "upper_arm_r", "item_r", "forearm_r", "upper_arm_l", "item_l", "forearm_l"),
    limb_pairs=("upper_arm", "forearm", "thigh", "shin"),
    feet=("foot_l", "foot_r"),
    caps={"head": "neck"},
    width=(0.54, 0.62, 0.10),      # the waist, below the arms, where held items rarely touch
    motions=("walk", "run", "idle"),
    centre_top=True,
)


QUADRUPED = Body(
    name="quadruped",
    # A fox-to-wolf middle ground facing +Z: the head in front, the tail behind, all four paws on the ground.
    rest={
        "pelvis": (0.0, 0.45, -0.35), "chest": (0.0, 0.42, 0.25), "neck": (0.0, 0.30, 0.42), "head": (0.0, 0.10, 0.58),
        "fshoulder_l": (0.10, 0.45, 0.28), "felbow_l": (0.10, 0.70, 0.30), "fpaw_l": (0.10, 0.97, 0.32),
        "fshoulder_r": (-0.10, 0.45, 0.28), "felbow_r": (-0.10, 0.70, 0.30), "fpaw_r": (-0.10, 0.97, 0.32),
        "hip_l": (0.10, 0.48, -0.32), "hock_l": (0.10, 0.75, -0.40), "hpaw_l": (0.10, 0.97, -0.34),
        "hip_r": (-0.10, 0.48, -0.32), "hock_r": (-0.10, 0.75, -0.40), "hpaw_r": (-0.10, 0.97, -0.34),
        "tail_base": (0.0, 0.40, -0.48), "tail_mid": (0.0, 0.32, -0.70), "tail_tip": (0.0, 0.30, -0.92),
    },
    parents={
        "pelvis": None, "chest": "pelvis", "neck": "chest", "head": "neck",
        "fshoulder_l": "chest", "felbow_l": "fshoulder_l", "fpaw_l": "felbow_l",
        "fshoulder_r": "chest", "felbow_r": "fshoulder_r", "fpaw_r": "felbow_r",
        "hip_l": "pelvis", "hock_l": "hip_l", "hpaw_l": "hock_l",
        "hip_r": "pelvis", "hock_r": "hip_r", "hpaw_r": "hock_r",
        "tail_base": "pelvis", "tail_mid": "tail_base", "tail_tip": "tail_mid",
    },
    root="pelvis", scale_from=("chest", "fpaw_r"),
    parts={
        "head": {"bones": [("neck", "head")], "radius": 0.14},
        "torso": {"bones": [("pelvis", "chest"), ("chest", "neck"), ("chest", "fshoulder_l"), ("chest", "fshoulder_r"),
                            ("pelvis", "hip_l"), ("pelvis", "hip_r")], "radius": 0.17},
        "fleg_upper_l": {"bones": [("fshoulder_l", "felbow_l")], "radius": 0.05},
        "fleg_lower_l": {"bones": [("felbow_l", "fpaw_l")], "radius": 0.045},
        "fleg_upper_r": {"bones": [("fshoulder_r", "felbow_r")], "radius": 0.05},
        "fleg_lower_r": {"bones": [("felbow_r", "fpaw_r")], "radius": 0.045},
        "hleg_upper_l": {"bones": [("hip_l", "hock_l")], "radius": 0.06},
        "hleg_lower_l": {"bones": [("hock_l", "hpaw_l")], "radius": 0.045},
        "hleg_upper_r": {"bones": [("hip_r", "hock_r")], "radius": 0.06},
        "hleg_lower_r": {"bones": [("hock_r", "hpaw_r")], "radius": 0.045},
        "tail": {"bones": [("tail_base", "tail_mid")], "radius": 0.07},
        "tail_tip": {"bones": [("tail_mid", "tail_tip")], "radius": 0.07},
    },
    rig={
        "head": ("neck", ("neck", "head")), "torso": ("pelvis", ("pelvis", "chest")),
        "fleg_upper_l": ("fshoulder_l", ("fshoulder_l", "felbow_l")), "fleg_lower_l": ("felbow_l", ("felbow_l", "fpaw_l")),
        "fleg_upper_r": ("fshoulder_r", ("fshoulder_r", "felbow_r")), "fleg_lower_r": ("felbow_r", ("felbow_r", "fpaw_r")),
        "hleg_upper_l": ("hip_l", ("hip_l", "hock_l")), "hleg_lower_l": ("hock_l", ("hock_l", "hpaw_l")),
        "hleg_upper_r": ("hip_r", ("hip_r", "hock_r")), "hleg_lower_r": ("hock_r", ("hock_r", "hpaw_r")),
        "tail": ("tail_base", ("tail_base", "tail_mid")), "tail_tip": ("tail_mid", ("tail_mid", "tail_tip")),
    },
    part_parent={"torso": None, "head": "torso", "tail": "torso", "tail_tip": "tail",
                 "fleg_upper_l": "torso", "fleg_lower_l": "fleg_upper_l", "fleg_upper_r": "torso", "fleg_lower_r": "fleg_upper_r",
                 "hleg_upper_l": "torso", "hleg_lower_l": "hleg_upper_l", "hleg_upper_r": "torso", "hleg_lower_r": "hleg_upper_r"},
    order=("tail_tip", "tail", "hleg_upper_r", "hleg_lower_r", "fleg_upper_r", "fleg_lower_r", "torso",
           "hleg_upper_l", "hleg_lower_l", "fleg_upper_l", "fleg_lower_l", "head"),
    limb_pairs=("fleg_upper", "fleg_lower", "hleg_upper", "hleg_lower"),
    feet=("fpaw_l", "fpaw_r", "hpaw_l", "hpaw_r"),
    motions=("walk", "run", "idle"),
)


WINGED = Body(
    name="winged",
    # A wyvern: two legs, two wings (its arms), a neck and a tail; it faces +Z.
    rest={
        "pelvis": (0.0, 0.62, -0.05), "chest": (0.0, 0.42, 0.05), "neck": (0.0, 0.28, 0.14), "head": (0.0, 0.10, 0.24),
        "wshoulder_l": (0.10, 0.38, 0.0), "wwrist_l": (0.38, 0.22, -0.05), "wtip_l": (0.62, 0.48, -0.10),
        "wshoulder_r": (-0.10, 0.38, 0.0), "wwrist_r": (-0.38, 0.22, -0.05), "wtip_r": (-0.62, 0.48, -0.10),
        "hip_l": (0.08, 0.64, -0.02), "knee_l": (0.09, 0.80, 0.04), "foot_l": (0.09, 0.97, 0.02),
        "hip_r": (-0.08, 0.64, -0.02), "knee_r": (-0.09, 0.80, 0.04), "foot_r": (-0.09, 0.97, 0.02),
        "tail_base": (0.0, 0.66, -0.14), "tail_mid": (0.0, 0.82, -0.36), "tail_tip": (0.0, 0.94, -0.60),
    },
    parents={
        "pelvis": None, "chest": "pelvis", "neck": "chest", "head": "neck",
        "wshoulder_l": "chest", "wwrist_l": "wshoulder_l", "wtip_l": "wwrist_l",
        "wshoulder_r": "chest", "wwrist_r": "wshoulder_r", "wtip_r": "wwrist_r",
        "hip_l": "pelvis", "knee_l": "hip_l", "foot_l": "knee_l",
        "hip_r": "pelvis", "knee_r": "hip_r", "foot_r": "knee_r",
        "tail_base": "pelvis", "tail_mid": "tail_base", "tail_tip": "tail_mid",
    },
    root="pelvis", scale_from=("pelvis", "neck"),
    parts={
        "head": {"bones": [("neck", "head")], "radius": 0.13},
        "torso": {"bones": [("pelvis", "chest"), ("chest", "neck"), ("chest", "wshoulder_l"), ("chest", "wshoulder_r"),
                            ("pelvis", "hip_l"), ("pelvis", "hip_r")], "radius": 0.14},
        "wing_l": {"bones": [("wshoulder_l", "wwrist_l")], "radius": 0.10},
        "wingtip_l": {"bones": [("wwrist_l", "wtip_l")], "radius": 0.12},
        "wing_r": {"bones": [("wshoulder_r", "wwrist_r")], "radius": 0.10},
        "wingtip_r": {"bones": [("wwrist_r", "wtip_r")], "radius": 0.12},
        "thigh_l": {"bones": [("hip_l", "knee_l")], "radius": 0.06},
        "shin_l": {"bones": [("knee_l", "foot_l")], "radius": 0.05},
        "thigh_r": {"bones": [("hip_r", "knee_r")], "radius": 0.06},
        "shin_r": {"bones": [("knee_r", "foot_r")], "radius": 0.05},
        "tail": {"bones": [("tail_base", "tail_mid")], "radius": 0.06},
        "tail_tip": {"bones": [("tail_mid", "tail_tip")], "radius": 0.05},
    },
    rig={
        "head": ("neck", ("neck", "head")), "torso": ("pelvis", ("pelvis", "chest")),
        "wing_l": ("wshoulder_l", ("wshoulder_l", "wwrist_l")), "wingtip_l": ("wwrist_l", ("wwrist_l", "wtip_l")),
        "wing_r": ("wshoulder_r", ("wshoulder_r", "wwrist_r")), "wingtip_r": ("wwrist_r", ("wwrist_r", "wtip_r")),
        "thigh_l": ("hip_l", ("hip_l", "knee_l")), "shin_l": ("knee_l", ("knee_l", "foot_l")),
        "thigh_r": ("hip_r", ("hip_r", "knee_r")), "shin_r": ("knee_r", ("knee_r", "foot_r")),
        "tail": ("tail_base", ("tail_base", "tail_mid")), "tail_tip": ("tail_mid", ("tail_mid", "tail_tip")),
    },
    part_parent={"torso": None, "head": "torso", "tail": "torso", "tail_tip": "tail",
                 "wing_l": "torso", "wingtip_l": "wing_l", "wing_r": "torso", "wingtip_r": "wing_r",
                 "thigh_l": "torso", "shin_l": "thigh_l", "thigh_r": "torso", "shin_r": "thigh_r"},
    order=("wingtip_r", "wing_r", "tail_tip", "tail", "thigh_r", "shin_r", "thigh_l", "shin_l", "torso", "head",
           "wing_l", "wingtip_l"),
    limb_pairs=("wing", "wingtip", "thigh", "shin"),
    feet=("foot_l", "foot_r"),
    motions=("fly", "idle", "walk"),
)


OBJECT = Body(
    name="object",
    # A thing that stands on the ground: one part to begin with; lids, doors, gears and pieces come as extras.
    rest={"base": (0.0, 1.0, 0.0), "top": (0.0, 0.0, 0.0)},
    parents={"base": None, "top": "base"},
    root="base", scale_from=("top", "base"),
    parts={"body": {"bones": [("base", "top")], "radius": 0.6}},
    rig={"body": ("base", ("base", "top"))},
    part_parent={"body": None},
    order=("body",),
    feet=("base",),
    motions=("idle",),
)

ALL = {b.name: b for b in (BIPED, QUADRUPED, WINGED, OBJECT)}


def get(name):
    try:
        return ALL[name or "biped"]
    except KeyError:
        raise KeyError(f"unknown body {name!r}; known: {', '.join(ALL)}") from None


def resolve(body):
    """A Body, a body name, or None (the biped)."""
    return body if isinstance(body, Body) else get(body)


def leg_joints(body):
    """The joints of every leg: from each foot up to the first joint whose parent branches (the hip, the shoulder).
    A grounded motion's extra lift raises everything else."""
    kids = {}
    for j, p in body.parents.items():
        kids.setdefault(p, []).append(j)
    out = set()
    for f in body.feet:
        j = f
        while j is not None and body.parents.get(j) is not None:
            out.add(j)
            if len(kids.get(body.parents[j], [])) > 1:
                break
            j = body.parents[j]
    return out


EXTRA_KINDS = ("rigid", "spin")


def with_extras(body, extras):
    """The body plus the brief's extras: each a part (a lid, a gear, a panel, a coin) with two joints of its own,
    <name>_pivot and <name>_tip, hung from its parent part's pivot joint so it moves rigidly with that part until a
    keyframe moves it. Their rest sits at the parent's pivot; the worker places them on every view."""
    if not extras:
        return body
    rest, parents = dict(body.rest), dict(body.parents)
    parts, rig, pp = dict(body.parts), dict(body.rig), dict(body.part_parent)
    order, spin = list(body.order), set(body.spin)
    for e in extras:
        n, parent = e["name"], e["parent"]
        piv, tip, at = f"{n}_pivot", f"{n}_tip", rig[parent][0]
        x, y, z = rest[at]
        rest[piv], rest[tip] = (x, y, z), (x, y + 0.1, z)
        parents[piv], parents[tip] = at, piv
        parts[n] = {"bones": [(piv, tip)], "radius": float(e.get("radius", 0.06)), "claim": True}
        rig[n] = (piv, (piv, tip))
        pp[n] = parent
        i = order.index(parent) + 1
        while i < len(order) and pp.get(order[i]) == parent and order[i] not in body.parts:
            i += 1                                       # after its parent and the extras already hung there
        order.insert(i, n)
        if e.get("kind", "rigid") == "spin":
            spin.add(n)
    return replace(body, rest=rest, parents=parents, parts=parts, rig=rig, part_parent=pp, order=tuple(order),
                   spin=frozenset(spin))
