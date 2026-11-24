"""Frame checks over one assembled animation (the spec's list beyond the plugin's tears and strays): joint cracks,
anchored-part jitter, off-palette colours, depth-order disagreements, hidden fill on show. Frame numbers are 0-based
motion frames; boxes are (x0, y0, x1, y1) with x1, y1 one past the last pixel."""
import math

import numpy as np

IDEAL_TURN = 0.25         # the ideal position reversing by at least this on both steps is real motion, not jitter
FLIP_DEPTH = 1.0          # depth difference (reference pixels) that makes a drawing order wrong
FLIP_OVERLAP = 3          # pixels two parts must share before their order matters


def _box(mask):
    ys, xs = np.nonzero(mask)
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)


def _relative(frame, p, parents):
    q = (parents or {}).get(p)
    v = frame.get(p)
    if v is None or not q or q not in frame:
        return v
    u = frame[q]
    return {k: v[k] - u[k] for k in ("dx", "dy", "ix", "iy")}


def jitter(placements, parents=None):
    """A part's whole-pixel position stepping one way and straight back while its ideal position did not; a child is
    measured against its parent (parents: {part: parent}), as the assembly places it."""
    out = []
    for i in range(2, len(placements)):
        for p in placements[i]:
            a, b, c = (_relative(placements[k], p, parents) for k in (i - 2, i - 1, i))
            if not a or not b:
                continue
            for k, ik in (("dx", "ix"), ("dy", "iy")):
                s1, s2 = b[k] - a[k], c[k] - b[k]
                i1, i2 = b[ik] - a[ik], c[ik] - b[ik]
                ideal_turned = i1 * i2 < 0 and abs(i1) >= IDEAL_TURN and abs(i2) >= IDEAL_TURN
                if s1 and s2 and s1 == -s2 and not ideal_turned:
                    out.append((i, p)); break
    return out


def off_palette(frames, palette):
    out = []
    pal = np.array(sorted(palette), dtype=np.int64) if palette else np.zeros((0, 3), np.int64)
    for i, f in enumerate(frames):
        op = f[..., 3] > 0
        rgb = f[..., :3].astype(np.int64)
        code = (rgb[..., 0] << 16) | (rgb[..., 1] << 8) | rgb[..., 2]
        known = np.isin(code, (pal[:, 0] << 16) | (pal[:, 1] << 8) | pal[:, 2]) if len(pal) else np.zeros_like(op)
        bad = op & ~known
        if bad.any():
            out.append((i, int(bad.sum()), _box(bad)))
    return out


def cracks(tear_rows, layer_names, hinge_pairs):
    out = []
    for r in tear_rows:
        for pocket, touch in zip(r.get("pockets", []), r.get("touching", [])):
            names = {layer_names[t] for t in touch if t in layer_names}
            hit = next((pair for pair in sorted(hinge_pairs) if set(pair) <= names), None)
            if hit:
                out.append((r["frame"], pocket[0], pocket[1], *hit))
    return out


def _erode(m):
    p = np.pad(m, 1)
    h, w = m.shape
    out = m.copy()
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            out &= p[dy:dy + h, dx:dx + w]
    return out


def _dilate(m):
    p = np.pad(m, 1)
    h, w = m.shape
    out = np.zeros_like(m)
    for dy in (0, 1, 2):
        for dx in (0, 1, 2):
            out |= p[dy:dy + h, dx:dx + w]
    return out


def fill_on_show(fill_masks, covered, outlines=None):
    """fill_masks: per frame {part: bool mask of its hidden fill, turned and placed like its cel}; covered: per frame a
    mask, or {part: mask}, of what the parts above it cover; outlines: per frame the silhouette the design pieces
    alone draw (no fills). A fill that shows inside that silhouette (plus one pixel) closes a gap, which is its job;
    one that shows outside it grows the figure. One pixel in from the fill's edge counts."""
    out = []
    for i, (fm, cov) in enumerate(zip(fill_masks, covered)):
        allowed = _dilate(outlines[i]) if outlines is not None else None
        for p, m in fm.items():
            c = cov.get(p) if isinstance(cov, dict) else cov
            show = _erode(m) & ~(c if c is not None else np.zeros_like(m))
            if allowed is not None:
                show &= ~allowed
            if show.any():
                out.append((i, p, int(show.sum()), _box(show)))
    return out


def order_flips(depths, order, masks, ignore=()):
    """depths: per frame {part: depth toward the camera}; order: layer order back to front; masks: per frame
    {part: drawn mask}."""
    rank = {p: k for k, p in enumerate(order)}
    skip = {frozenset(p) for p in ignore}                          # a part and its parent overlap at the joint by design
    out = []
    for i, (dep, ms) in enumerate(zip(depths, masks)):
        parts = [p for p in order if p in ms and p in dep]
        for x, back in enumerate(parts):
            for front in parts[x + 1:]:                              # back is drawn under front
                if frozenset((back, front)) in skip:
                    continue
                both = ms[back] & ms[front]
                if both.sum() >= FLIP_OVERLAP and dep[back] > dep[front] + FLIP_DEPTH and rank[back] < rank[front]:
                    out.append((i, back, front, _box(both)))
    return out


def turn_mask(mask, angle, pivot):
    """The mask turned clockwise on screen by angle degrees about pivot (pixel-edge), nearest neighbour."""
    h, w = mask.shape
    t = math.radians(angle)
    ys, xs = np.mgrid[0:h, 0:w]
    cx, cy = xs + 0.5 - pivot[0], ys + 0.5 - pivot[1]
    sx = cx * math.cos(t) + cy * math.sin(t) + pivot[0]               # inverse of a clockwise turn (y down)
    sy = -cx * math.sin(t) + cy * math.cos(t) + pivot[1]
    ix, iy = np.floor(sx).astype(int), np.floor(sy).astype(int)
    ok = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
    out = np.zeros_like(mask)
    out[ok] = mask[iy[ok], ix[ok]]
    return out


def shift_mask(mask, dx, dy):
    h, w = mask.shape
    out = np.zeros_like(mask)
    ys, ye, xs, xe = max(0, dy), min(h, h + dy), max(0, dx), min(w, w + dx)
    if ys < ye and xs < xe:
        out[ys:ye, xs:xe] = mask[ys - dy:ye - dy, xs - dx:xe - dx]
    return out


def design_holes(silhouette):
    """Background the figure encloses: the transparent pixels no path from the border reaches (a gap the art has,
    between a staff and the robe or between the legs)."""
    bg = ~silhouette
    outside = np.zeros_like(bg)
    outside[0, :], outside[-1, :], outside[:, 0], outside[:, -1] = bg[0, :], bg[-1, :], bg[:, 0], bg[:, -1]
    while True:
        grown = outside.copy()
        grown[1:] |= outside[:-1]; grown[:-1] |= outside[1:]; grown[:, 1:] |= outside[:, :-1]; grown[:, :-1] |= outside[:, 1:]
        grown &= bg
        if (grown == outside).all():
            return bg & ~outside
        outside = grown


def real_pockets(pockets, holes):
    """pockets [[x, y, size]] that are not one of the design's own holes (within a pixel of it)."""
    if holes is None:
        return pockets
    near = _dilate(holes)
    h, w = near.shape
    return [p for p in pockets if not (0 <= p[1] < h and 0 <= p[0] < w and near[int(p[1]), int(p[0])])]


def hole_owners(rest_masks):
    """The design's own holes at rest, each with the part most of its rim belongs to: [(part, mask)]."""
    sil = np.zeros(next(iter(rest_masks.values())).shape, bool)
    for m in rest_masks.values():
        sil |= m
    holes = design_holes(sil)
    out, left = [], holes.copy()
    while left.any():
        ys, xs = np.nonzero(left)
        comp = np.zeros_like(left); comp[ys[0], xs[0]] = True
        while True:                                          # grow one 4-connected component
            g = comp.copy()
            g[1:] |= comp[:-1]; g[:-1] |= comp[1:]; g[:, 1:] |= comp[:, :-1]; g[:, :-1] |= comp[:, 1:]
            g &= left
            if (g == comp).all():
                break
            comp = g
        left &= ~comp
        rim = _dilate(comp) & ~comp
        owner = max(rest_masks, key=lambda p: int((rest_masks[p] & rim).sum()))
        out.append((owner, comp))
    return out


def holes_in_frame(owned, placement, pivots):
    """Where the rest holes are in one frame: each moved as its owner part was placed (turned about its pivot)."""
    out = None
    for part, comp in owned:
        out = np.zeros_like(comp) if out is None else out
        if part in placement:
            pl = placement[part]
            out |= shift_mask(turn_mask(comp, pl["angle"], pivots[part]), pl["dx"], pl["dy"])
    return out
