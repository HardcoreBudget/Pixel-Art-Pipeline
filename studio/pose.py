"""The pose-drawing path (16-24 px): too small for turned cels, so the worker redraws every frame. The studio lays
out the frames (the design picture on an "art" layer to redraw, the posed skeleton on a hidden "guide" layer) and a
zoomed guide image per frame, then checks what was drawn."""
import numpy as np
from PIL import Image, ImageDraw

BONE = [(255, 70, 90), (70, 150, 255), (60, 200, 110), (255, 190, 40), (190, 100, 255), (40, 210, 210)]
_N8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]


def _colour(j, parents):
    side = 0 if j.endswith("_l") else 1 if j.endswith("_r") else 2
    return BONE[side]


def guide_layer(size, posed2d, parents):
    """The posed skeleton at 1x, as RGBA (a hidden layer in the document)."""
    w, h = size
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0)); g = ImageDraw.Draw(img)
    for j, p in parents.items():
        if p and j in posed2d and p in posed2d:
            g.line([tuple(np.subtract(posed2d[p], 0.5)), tuple(np.subtract(posed2d[j], 0.5))], fill=_colour(j, parents) + (255,))
    return img


def guide_image(design, rest2d, posed2d, parents, zoom=8):
    """The design's outline in grey where the rest pose stands, the posed skeleton in colour over it, at zoom."""
    a = np.asarray(design.convert("RGBA"))
    w, h = design.size
    base = np.full((h, w, 4), (236, 236, 242, 255), np.uint8)
    m = a[..., 3] > 0
    edge = m & ~_erode(m)
    base[m] = (205, 205, 215, 255); base[edge] = (150, 150, 165, 255)
    big = Image.fromarray(base).resize((w * zoom, h * zoom), Image.NEAREST); g = ImageDraw.Draw(big)
    for x in range(0, w * zoom, zoom * 4):
        g.line([(x, 0), (x, h * zoom)], fill=(220, 220, 228))
    for y in range(0, h * zoom, zoom * 4):
        g.line([(0, y), (w * zoom, y)], fill=(220, 220, 228))
    for j, p in parents.items():
        if p and j in posed2d and p in posed2d:
            g.line([posed2d[p][0] * zoom, posed2d[p][1] * zoom, posed2d[j][0] * zoom, posed2d[j][1] * zoom],
                   fill=_colour(j, parents), width=max(2, zoom // 3))
    for j, (x, y) in posed2d.items():
        r = max(2, zoom // 3)
        g.ellipse([x * zoom - r, y * zoom - r, x * zoom + r, y * zoom + r], fill=(30, 30, 40))
    return big


def _erode(m):
    p = np.pad(m, 1)
    out = m.copy()
    for dy, dx in _N8:
        out &= p[1 + dy:1 + dy + m.shape[0], 1 + dx:1 + dx + m.shape[1]]
    return out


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


STRAY_PX = 2           # a separate clump this small is a stray, not a piece


def checks(frames, design, moved, pose_heights=None):
    """frames: the art layer per frame (HxWx4); design: the design picture; moved: per frame, whether the pose
    differs from rest by more than a pixel; pose_heights: the posed skeleton's height per frame (a crouch or a
    jump may change the figure's height; a still skeleton may not). Failures {check, frame, rect, text}."""
    pal = {tuple(int(v) for v in c[:3]) for c in design[design[..., 3] > 0]}
    out = []
    heights = []
    for i, f in enumerate(frames):
        m = f[..., 3] > 0
        rows = np.nonzero(m.any(1))[0]
        heights.append(int(rows.max() + 1 - rows.min()) if len(rows) else 0)
        if not m.any():
            out.append({"check": "undrawn", "frame": i, "rect": None, "text": f"frame {i} is empty"}); continue
        if moved[i] and np.array_equal(f, design):
            out.append({"check": "undrawn", "frame": i, "rect": None,
                        "text": f"frame {i} is still the design picture: redraw it in the pose of its guide"})
        for comp in _components(m):
            if len(comp) <= STRAY_PX and len(comp) < m.sum():
                ys, xs = zip(*comp)
                out.append({"check": "strays", "frame": i, "rect": [min(xs) - 1, min(ys) - 1, 3, 3],
                            "text": f"a stray pixel clump ({len(comp)} px) in frame {i}"})
        off = [(int(x), int(y)) for y, x in zip(*np.nonzero(m)) if tuple(int(v) for v in f[y, x, :3]) not in pal]
        if off:
            xs, ys = zip(*off)
            out.append({"check": "palette", "frame": i, "rect": [min(xs), min(ys), max(xs) + 1 - min(xs), max(ys) + 1 - min(ys)],
                        "text": f"{len(off)} pixel(s) in colours the design does not use, frame {i}"})
    for i in range(1, len(heights)):
        still = pose_heights is None or abs(pose_heights[i] - pose_heights[i - 1]) <= 1
        if still and heights[i] and heights[i - 1] and abs(heights[i] - heights[i - 1]) > 2:
            out.append({"check": "size", "frame": i, "rect": None,
                        "text": f"the figure is {heights[i - 1]} px tall in frame {i - 1} and {heights[i]} px in frame {i}"})
    return out
