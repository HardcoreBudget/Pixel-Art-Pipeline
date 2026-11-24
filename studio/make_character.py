"""Turn eight view PNGs into a studio character: one .pas per direction, character.json, a drafted skeleton.

  python3 -m studio.make_character Showcase_mech examples/showcase_mech/views [--brief examples/showcase_mech/brief.json]

Views missing from VIEWS_DIR are skipped (a brief can ask for some directions only).
"""
import argparse
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from studio import bodies
from studio import skeleton as sk
from studio import stages as st
from studio.bridge_client import BridgeClient


import os

MIRROR_PAIRS = (("W", "E"), ("NW", "NE"), ("SW", "SE"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name"); ap.add_argument("views")
    ap.add_argument("--project", default=os.environ.get("PAS_STUDIO_PROJECT", str(Path("PAS-Studio"))))
    ap.add_argument("--brief", help="a brief.json to start from (validated)")
    ap.add_argument("--body", help="biped (default), quadruped, winged or object; else the brief's body")
    ap.add_argument("--mirror", action="store_true", help="W, NW and SW are flips of E, NE and SE (made here)")
    a = ap.parse_args()
    given = json.loads(Path(a.brief).expanduser().read_text()) if a.brief else {}
    body = bodies.with_extras(bodies.get(a.body or given.get("body")), given.get("extras", []))
    project, views = Path(a.project).expanduser(), Path(a.views).expanduser().resolve()   # the editor resolves paths from its own project
    folder = project / "Assets" / "Characters" / a.name
    bridge = BridgeClient(timeout=600)
    mirror = {}
    if a.mirror:                                                 # flipped copies beside the project, never in VIEWS_DIR
        flips = project / "StudioRenders" / "_mirrored_views" / a.name
        flips.mkdir(parents=True, exist_ok=True)
        for d in sk.DIRECTIONS:
            if (views / f"{d}.png").exists():
                shutil.copy(views / f"{d}.png", flips / f"{d}.png")
        for t, s in MIRROR_PAIRS:
            if (views / f"{s}.png").exists():
                ImageOps.mirror(Image.open(views / f"{s}.png")).save(flips / f"{t}.png")
                mirror[t] = s
        views = flips
    dirs = {}
    # The plugin creates the folder with the first document: a folder made on disk first is unknown to the editor's
    # asset database, and the editor would make "<name> 1" beside it. So the views are imported from where they are
    # and copied in afterwards.
    for d in sk.DIRECTIONS:
        src = views / f"{d}.png"
        if not src.exists():
            continue
        w, h = Image.open(src).size
        asset = f"Assets/Characters/{a.name}/{d}.pas"
        if not (folder / f"{d}.pas").exists():
            res = bridge.ops(st.create_ops(asset, str(src), w, h))
            print(d, "create", res["exit"], [o.get("message", "")[:60] for o in res["ops"]])
            bad = [o.get("message", "") for o in res["ops"] if o.get("ok") is False]
            if res["exit"] or bad:
                raise SystemExit(f"{d}: the plugin refused: {bad or res}")
        dirs[d] = asset
    (folder / "views").mkdir(parents=True, exist_ok=True)
    for d in dirs:
        shutil.copy(views / f"{d}.png", folder / "views" / f"{d}.png")
    store = st.SkeletonStore(folder / "skeleton.json")
    alphas = {d: np.asarray(Image.open(folder / "views" / f"{d}.png").convert("RGBA"))[..., 3] > 0 for d in dirs}
    alphas = {d: m for d, m in alphas.items() if d not in mirror}  # a mirrored view gets no joints: it is only flipped
    for d, joints in sk.draft_all(alphas, body).items():         # one template, widened to the figure, for every view
        store.set_view(d, joints)
        bridge.ops(st.joint_mark_ops(dirs[d], joints))
    (folder / "character.json").write_text(json.dumps(
        {"name": a.name, "directions": dirs, "stage": "skeleton", "template": body.name}, indent=1))
    if a.brief or mirror:
        from studio import brief as br
        b = {**br.load(folder), **given, "body": body.name}
        b["directions"] = [d for d in b["directions"] if d in dirs]
        b["mirror"] = {t: s for t, s in {**b.get("mirror", {}), **mirror}.items() if t in dirs and s in dirs}
        br.save(folder, b)
    print(f"CHARACTER_READY {folder} ({len(dirs)} directions)")


if __name__ == "__main__":
    main()
