"""Stage 3: one skeleton for all eight eye-level views.

Body coordinates: X = the character's own left, Y down (0 top of head, 1 soles, in figure heights), Z forward.
A view at yaw θ shows a body point at u = X·cosθ + Z·sinθ, v = Y (before that view's own offset and scale).
"""
import math

import numpy as np

from studio import bodies

DIRECTIONS = ["S", "SE", "E", "NE", "N", "NW", "W", "SW"]
YAW = {"S": 0.0, "SE": 45.0, "E": 90.0, "NE": 135.0, "N": 180.0, "NW": -135.0, "W": -90.0, "SW": -45.0}

TEMPLATES = {n: {"parents": b.parents, "rest": b.rest} for n, b in bodies.ALL.items()}
FLAG_PX = 1.5


def project(p3, yaw_deg):
    t = math.radians(yaw_deg)
    x, y, z = p3
    u = x * math.cos(t) + z * math.sin(t)
    return (round(u, 12) if abs(u) > 1e-12 else 0, y)


def _frame(alpha, centre_top=True):
    """Top (of the head, read on the centre line for a biped, so a sword raised beside it does not count), height and
    the horizontal centre (from the legs)."""
    ys, xs = np.nonzero(alpha)
    top, bottom = ys.min(), ys.max() + 1
    h = bottom - top
    legs = ys >= top + 0.7 * h
    cx = xs[legs].mean() + 0.5 if legs.any() else xs.mean() + 0.5
    centre = np.nonzero(alpha[:, max(0, int(cx) - 2):int(cx) + 3].any(axis=1))[0]
    if centre_top and len(centre):
        top = centre.min()
    return top, bottom - top, cx


def draft_view(alpha, direction, body=None, kx=1.0):
    """Template joints scaled to the opaque figure: height from the mask, horizontal centre from the legs.
    kx widens the template's X (the character's left-right) for bulky or slim figures."""
    body = bodies.resolve(body)
    top, h, cx = _frame(alpha, body.centre_top)
    out = {}
    for j, (x, y, z) in body.rest.items():
        u, v = project((x * kx, y, z), YAW[direction])
        out[j] = (float(cx + u * h), float(top + v * h))
    return out


WAIST_HALF = bodies.BIPED.width[2]   # the template's half width at the waist, in figure heights


def body_width_factor(alpha, body=None):
    """From a front or back view: the opaque run through the figure's centre at the waist (54-62% down, below the
    arms, where held items rarely touch), median over those rows, against the template's waist."""
    body = bodies.resolve(body)
    if body.width is None:
        return 1.0
    lo, hi, half = body.width
    top, h, cx = _frame(alpha, body.centre_top)
    runs = []
    for f in np.linspace(lo, hi, 5):
        row = int(top + f * h); x0 = x1 = int(cx)
        if not alpha[row, x0]:
            continue
        while x0 - 1 >= 0 and alpha[row, x0 - 1]:
            x0 -= 1
        while x1 + 1 < alpha.shape[1] and alpha[row, x1 + 1]:
            x1 += 1
        runs.append(x1 + 1 - x0)
    if not runs:
        return 1.0
    return float(np.median(runs) / 2 / (half * h))


def draft_all(alphas, body=None):
    """Drafts every view with one widened template, measured on the front and back views."""
    ks = [body_width_factor(alphas[d], body) for d in ("S", "N") if d in alphas]
    kx = float(np.clip(min(ks), 0.8, 1.6)) if ks else 1.0   # the smaller: arms hanging against the body widen one
    return {d: draft_view(a, d, body, kx) for d, a in alphas.items()}


def solve(views, body=None, root=None, scale_from=None, template=None):
    body = bodies.resolve(body or template)
    root, scale_from = root or body.root, scale_from or body.scale_from
    parents = body.parents
    dirs = [d for d in views if root in views[d] and all(j in views[d] for j in scale_from)]
    spans = {d: abs(views[d][scale_from[1]][1] - views[d][scale_from[0]][1]) for d in dirs}
    ref = float(np.median(list(spans.values())))
    vinfo = {d: {"offset": list(views[d][root]), "scale": spans[d] / ref} for d in dirs}

    def local(d, j):
        a, b = vinfo[d]["offset"]; s = vinfo[d]["scale"]
        u, v = views[d][j]
        return (u - a) / s, (v - b) / s

    joints, depth_unknown = {}, []
    for j in parents:
        obs = [(d, *local(d, j)) for d in dirs if j in views[d]]
        if not obs:
            continue
        A = np.array([[math.cos(math.radians(YAW[d])), math.sin(math.radians(YAW[d]))] for d, _, _ in obs])
        uu = np.array([u for _, u, _ in obs])
        y = float(np.mean([v for _, _, v in obs]))
        if np.linalg.matrix_rank(A, tol=1e-6) < 2:
            depth_unknown.append(j)
            x = float(np.mean([u * A[i, 0] for i, (_, u, _) in enumerate(obs)])) if j != root else 0.0
            joints[j] = [x, y, 0.0]
        else:
            (x, z), *_ = np.linalg.lstsq(A, uu, rcond=None)
            joints[j] = [float(x), y, float(z)]

    errors, flagged = {}, []
    for d in dirs:
        errors[d] = {}
        for j in views[d]:
            if j not in joints:
                continue
            pu, pv = project(joints[j], YAW[d])
            u, v = local(d, j)
            px = float(math.hypot(u - pu, v - pv) * vinfo[d]["scale"])
            errors[d][j] = round(px, 2)
            if px > FLAG_PX:
                flagged.append([d, j, round(px, 2)])
    bones = {j: round(float(np.linalg.norm(np.subtract(joints[j], joints[p]))), 2)
             for j, p in parents.items() if p and j in joints and p in joints}
    return {"joints": joints, "views": vinfo, "errors": errors, "flagged": sorted(flagged, key=lambda r: -r[2]),
            "depth_unknown": [j for j in depth_unknown if j != root], "bones": bones}


def complete(joints, body):
    """A solved skeleton with every joint of the body: a joint no view has placed yet (an extra just added) sits at
    its template offset from its parent, scaled to the solved figure."""
    body = bodies.resolve(body)
    a, b = body.scale_from
    out = {j: list(p) for j, p in joints.items()}
    if a in out and b in out:
        k = abs(out[b][1] - out[a][1]) / max(1e-9, abs(body.rest[b][1] - body.rest[a][1]))
    else:
        k = 1.0
    order = []
    def visit(j):
        if j in order:
            return
        if body.parents[j]:
            visit(body.parents[j])
        order.append(j)
    for j in body.parents:
        visit(j)
    for j in order:
        p = body.parents[j]
        if j not in out and p in out:
            out[j] = [out[p][i] + k * (body.rest[j][i] - body.rest[p][i]) for i in range(3)]
    return out
