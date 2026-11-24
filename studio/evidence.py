"""Evidence crops for the stages before assembly, made from the character's files (no server needed):

  python3 -m studio.evidence CHARACTER_DIR DIR skeleton|segment|cels
prints the PNG path: skeleton = the view at 6x with every joint and bone drawn; segment = the view with each part
tinted; cels = every cel of the direction in a part x angle grid at 3x.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from studio import stages as st
from studio.character import Character

COLOURS = [(255, 84, 112), (62, 224, 143), (255, 207, 63), (79, 180, 255), (255, 156, 43), (180, 108, 255),
           (70, 240, 240), (255, 106, 213), (188, 246, 12), (255, 179, 179), (22, 197, 176), (230, 190, 255),
           (192, 138, 74), (255, 138, 92), (170, 255, 195), (154, 168, 58)]   # the page's 16, so no two parts share
BG = (186, 190, 204, 255)


def _view(ch, d):
    v = Image.open(ch.views_dir / f"{d}.png").convert("RGBA")
    bg = Image.new("RGBA", v.size, BG); bg.alpha_composite(v)
    return bg, np.asarray(v)


def skeleton(ch, d, z=6):
    bg, _ = _view(ch, d)
    big = bg.resize((bg.width * z, bg.height * z), Image.NEAREST); g = ImageDraw.Draw(big)
    J = json.loads(ch.skeleton_path.read_text())["views"][d]
    for c, p in ch.body.parents.items():
        if p and c in J and p in J:
            col = (255, 60, 60) if c.endswith("_l") else (60, 120, 255) if c.endswith("_r") else (0, 160, 0)
            g.line([J[p][0] * z, J[p][1] * z, J[c][0] * z, J[c][1] * z], fill=col, width=3)
    for j, (x, y) in J.items():
        g.rectangle([x * z - 4, y * z - 4, x * z + 4, y * z + 4], outline=(0, 0, 0), width=2)
        g.text((x * z + 6, y * z - 6), j, fill=(0, 0, 0))
    return big


def segment(ch, d, z=6):
    bg, v = _view(ch, d)
    lab = st.load_labels(st.labels_path(ch, d))
    img = np.asarray(bg).copy()
    for i in range(len(ch.body.parts)):
        m = lab == i
        img[m, :3] = (0.45 * v[m, :3] + 0.55 * np.array(COLOURS[i % len(COLOURS)])).astype(np.uint8)
    big = Image.fromarray(img).resize((bg.width * z, bg.height * z), Image.NEAREST); g = ImageDraw.Draw(big)
    for k, n in enumerate(ch.body.parts):
        g.rectangle([4, 4 + 14 * k, 14, 14 + 14 * k], fill=COLOURS[k % len(COLOURS)]); g.text((18, 4 + 14 * k), n, fill=(0, 0, 0))
    return big


def cels(ch, d, z=3):
    """Every part x every angle, then the part's drawn states (columns named by state)."""
    from studio.cels import cel_png, state_key
    e = json.loads(ch.cels_path.read_text())[d]
    src = ch.render_dir / "cels" / d
    cols = list(e["angles"]) + sorted({state_key(n) for ns in (e.get("states") or {}).values() for n in ns})
    tiles = {}
    for p in e["parts"]:
        ims = {a: Image.open(src / cel_png(p, a)).convert("RGBA") for a in cols if (src / cel_png(p, a)).exists()}
        m = np.any([np.asarray(i)[..., 3] > 0 for i in ims.values()], axis=0)
        ys, xs = np.nonzero(m)
        box = (xs.min() - 1, ys.min() - 1, xs.max() + 2, ys.max() + 2) if len(xs) else (0, 0, 2, 2)
        tiles[p] = {a: i.crop(box) for a, i in ims.items()}
    cw = max(t.width for r in tiles.values() for t in r.values()) * z + 6
    rh = [max(t.height for t in r.values()) * z + 6 for r in tiles.values()]
    sheet = Image.new("RGBA", (90 + cw * len(cols), 16 + sum(rh)), (40, 40, 60, 255)); g = ImageDraw.Draw(sheet)
    for k, a in enumerate(cols):
        g.text((90 + k * cw + 4, 2), a[6:] if isinstance(a, str) else f"{a:+d}", fill=(230, 230, 230))
    y = 16
    for (p, row), h in zip(tiles.items(), rh):
        g.text((4, y + 4), p, fill=(230, 230, 230))
        for k, a in enumerate(cols):
            if a not in row:
                continue
            t = Image.new("RGBA", row[a].size, BG); t.alpha_composite(row[a])
            sheet.paste(t.resize((t.width * z, t.height * z), Image.NEAREST), (90 + k * cw, y))
        y += h
    return sheet


def main(argv):
    folder, d, stage = Path(argv[0]).expanduser(), argv[1], argv[2]
    ch = Character(folder, folder.parents[2])
    img = {"skeleton": skeleton, "segment": segment, "cels": cels}[stage](ch, d)
    out = ch.render_dir / "evidence" / f"{d}_{stage}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1:])
