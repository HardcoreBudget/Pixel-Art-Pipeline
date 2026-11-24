"""Hidden fills for RGBA parts (pas.pixels.extend needs an indexed document): each piece grows under the pieces above
it, by whole-pixel rings, each new pixel taking the colour of the piece's nearest own pixel, so a turned limb shows
more of itself instead of a hole while the rest picture stays exactly the same."""
import numpy as np

_N8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def composite(parts, order):
    first = next(iter(parts.values()))
    out = np.zeros_like(first)
    for p in order:
        if p in parts:
            m = parts[p][..., 3] > 0
            out[m] = parts[p][m]
    return out


MIN_PIXELS = 12             # a smaller part (a stray speck) gets no fill: it would only grow into a blob that shows


def extend_under(parts, order, by=6, covers=None, by_any=2):
    """parts: {name: HxWx4 uint8}; order: back to front. covers: {part: names it hinges with}: under those the piece
    grows by rings (deep fills for a turn); under any other piece above it only by_any rings (a rounding pixel's
    crack). covers omitted: every piece above counts fully. The top piece never changes."""
    out = {p: a.copy() for p, a in parts.items()}
    names = [p for p in order if p in parts]
    for i, p in enumerate(names):
        hinge = np.zeros(parts[p].shape[:2], bool)
        other = np.zeros_like(hinge)
        for q in names[i + 1:]:
            if covers is None or q in covers.get(p, ()):
                hinge |= parts[q][..., 3] == 255
            else:
                other |= parts[q][..., 3] == 255
        img = out[p]
        if (img[..., 3] > 0).sum() < MIN_PIXELS:
            continue
        h, w = hinge.shape
        for ring in range(by):
            above = hinge | other if ring < by_any else hinge
            own = img[..., 3] > 0
            grow = np.zeros_like(img)
            got = np.zeros((h, w), bool)
            for dy, dx in _N8:                           # a ring: copy a neighbour's colour (first found wins)
                src = np.zeros_like(img); m = np.zeros((h, w), bool)
                ys, ye = max(0, dy), min(h, h + dy); xs, xe = max(0, dx), min(w, w + dx)
                src[ys:ye, xs:xe] = img[ys - dy:ye - dy, xs - dx:xe - dx]
                m[ys:ye, xs:xe] = own[ys - dy:ye - dy, xs - dx:xe - dx]
                take = m & ~own & above & ~got
                grow[take] = src[take]; got |= take
            if not got.any():
                break
            img[got] = grow[got]
    return out
