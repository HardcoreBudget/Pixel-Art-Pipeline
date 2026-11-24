"""Stage 4: split a view into part layers. Pixel → nearest bone (distance over the part's radius), then boundary
pixels move to the neighbouring part whose colours they match, then stray fragments join the part they touch."""
import numpy as np

from studio import bodies

PARTS = bodies.BIPED.parts
ITEM_COST = 1.6            # a pixel farther than this (in part radii) from every bone is a held item
PART_ORDER = list(bodies.BIPED.order)

_N8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def _seg_dist(px, py, a, b):
    ax, ay = a; bx, by = b
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / L, 0, 1) if L > 0 else 0.0
    return np.hypot(px - (ax + t * dx), py - (ay + t * dy))


SIDE_TIE = 0.02          # added to the far side's cost: where both sides are equally near, the near side wins
STANDIN_DARKEN = 0.72    # a far limb's stand-in is the near limb, this much darker
LIMB_PAIRS = list(bodies.BIPED.limb_pairs)


def far_side(yaw):
    """Which of the character's sides is farther from the camera at this yaw ("l", "r", or None face-on)."""
    s = np.sin(np.radians(yaw))
    return None if abs(s) < 1e-6 else ("l" if s > 0 else "r")


def side_bias(yaw, body=None):
    f = far_side(yaw)
    return {} if f is None else {n: SIDE_TIE for n in bodies.resolve(body).parts if n.endswith("_" + f)}


def standins(rgba, labels, yaw, body=None, min_share=0.1):
    """Far limbs the view all but hides (a side view stacks both legs) get the near limb's pixels, darkened, as a
    first draft of the hidden limb; they sit exactly behind the near limb at rest."""
    f = far_side(yaw)
    if f is None:
        return {}
    body = bodies.resolve(body)
    n = "r" if f == "l" else "l"
    names = list(body.parts)
    out = {}
    for limb in body.limb_pairs:
        if f"{limb}_{n}" not in body.parts or f"{limb}_{f}" not in body.parts:
            continue
        near = labels == names.index(f"{limb}_{n}")
        far = labels == names.index(f"{limb}_{f}")
        if near.any() and far.sum() < min_share * near.sum():
            img = np.zeros_like(rgba)
            img[near] = rgba[near]
            img[near, :3] = np.rint(rgba[near, :3] * STANDIN_DARKEN).astype(np.uint8)
            out[f"{limb}_{f}"] = img
    return out


def _geometry_cost(shape, joints, height, body=None):
    body = bodies.resolve(body)
    h, w = shape
    py, px = np.mgrid[0:h, 0:w]
    px = px + 0.5; py = py + 0.5                      # pixel centres in pixel-edge coordinates
    hands = [p["hand"] for p in body.parts.values() if "hand" in p]
    hand_d = {hd: np.hypot(px - joints[hd][0], py - joints[hd][1]) for hd in hands if hd in joints}
    costs = []
    for name, p in body.parts.items():
        if "hand" in p:                                # a held item: a flat cost on its hand's side
            other = next((hd for hd in hands if hd != p["hand"]), None)
            if p["hand"] not in hand_d:
                costs.append(np.full(shape, np.inf)); continue
            near = hand_d[p["hand"]] <= hand_d[other] if other in hand_d else np.ones(shape, bool)
            costs.append(np.where(near, ITEM_COST, np.inf)); continue
        ds = [_seg_dist(px, py, joints[a], joints[b]) for a, b in p["bones"] if a in joints and b in joints]
        d = np.min(ds, axis=0) if ds else np.full(shape, np.inf)
        c = d / (p["radius"] * height)
        if p.get("claim"):                              # an extra lies on its parent: it claims its own disc
            c = c - 1.0
        cap = body.caps.get(name)
        if cap in joints:                               # the head never reaches below the neck
            c = np.where(py > joints[cap][1] + 1, np.inf, c)
        costs.append(c)
    return np.stack(costs)                             # (parts, h, w)


def label_map(rgba, joints, height, iters=20, colour_weight=1.0, bias=None, body=None):
    body = bodies.resolve(body)
    opaque = rgba[..., 3] > 0
    geo = _geometry_cost(opaque.shape, joints, height, body)
    for k, name in enumerate(body.parts):
        geo[k] += (bias or {}).get(name, 0.0)
    lab = np.where(opaque, np.argmin(geo, axis=0), -1).astype(np.int16)
    rgb = rgba[..., :3].astype(float)
    h, w = opaque.shape
    for _ in range(iters):
        means = {k: rgb[lab == k].mean(0) for k in range(len(body.parts)) if (lab == k).any()}
        changed = 0
        new = lab.copy()
        for y, x in zip(*np.nonzero(opaque)):
            here = lab[y, x]
            near = {lab[y + dy, x + dx] for dy, dx in _N8 if 0 <= y + dy < h and 0 <= x + dx < w} - {-1, here}
            if not near:
                continue
            def cost(k):
                return geo[k, y, x] + colour_weight * np.linalg.norm(rgb[y, x] - means[k]) / 64.0
            best = min(near | {here}, key=cost)
            if best != here:
                new[y, x] = best; changed += 1
        lab = new
        if not changed:
            break
    return adopt_fragments(lab)


def _components(mask):
    h, w = mask.shape
    seen = np.zeros_like(mask, bool)
    comps = []
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        stack, comp = [(y, x)], []
        seen[y, x] = True
        while stack:
            cy, cx = stack.pop(); comp.append((cy, cx))
            for dy, dx in _N8:
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True; stack.append((ny, nx))
        comps.append(comp)
    return comps


def adopt_fragments(labels):
    out = labels.copy()
    h, w = out.shape
    for k in [k for k in np.unique(labels) if k >= 0]:
        comps = sorted(_components(out == k), key=len, reverse=True)
        for comp in comps[1:]:
            votes = {}
            for y, x in comp:
                for dy, dx in _N8:
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and out[ny, nx] not in (-1, k):
                        votes[out[ny, nx]] = votes.get(out[ny, nx], 0) + 1
            if votes:
                to = max(votes, key=votes.get)
                for y, x in comp:
                    out[y, x] = to
    return out


def part_masks(labels, body=None):
    return {name: labels == i for i, name in enumerate(bodies.resolve(body).parts)}
