import json

import numpy as np
from PIL import Image

from studio import skeleton as sk
from studio.api import StudioApi
from studio.character import Character
from studio.locks import LockTable
from studio.review import ReviewStore
from studio.tests.fakes import FakeBridge


def knightish(tmp_path):
    folder = tmp_path / "Assets" / "Characters" / "K"
    (folder / "views").mkdir(parents=True)
    dirs = {}
    for d in ("S", "E", "SW"):
        img = np.zeros((64, 64, 4), np.uint8)
        img[10:58, 24:40] = (90, 90, 110, 255)                 # body
        img[10:22, 26:38] = (200, 180, 150, 255)               # head
        Image.fromarray(img, "RGBA").save(folder / "views" / f"{d}.png")
        dirs[d] = f"Assets/Characters/K/{d}.pas"
    (folder / "character.json").write_text(json.dumps({"name": "K", "directions": dirs, "stage": "skeleton", "template": "biped"}))
    ch = Character(folder, tmp_path)
    api = StudioApi(ch, FakeBridge(), LockTable(), ReviewStore(ch.review_path))
    for d in dirs:
        alpha = np.asarray(Image.open(folder / "views" / f"{d}.png"))[..., 3] > 0
        api.skel.set_view(d, sk.draft_view(alpha, d))
    return api


def test_skeleton_joint_solve_approve(tmp_path):
    api = knightish(tmp_path)
    api.set_joint("S", "hand_l", 50.5, 40.5)
    api.flush()
    assert api.bridge.calls[-1][-1] == {"save": True}
    assert any(o.get("args", {}).get("name") == "j.hand_l" for o in api.bridge.calls[-1])
    res = api.solve()
    assert any(j == "hand_l" and d == "S" for d, j, _ in res["flagged"])  # moved off the draft: S disagrees now
    api.approve_view("E")
    assert api.skeleton()["approved"] == ["E"]


def test_segment_paint_and_labels(tmp_path):
    api = knightish(tmp_path)
    res = api.segment("S")
    assert "head" in res["parts"] and res["pixels"]["head"] > 0
    api.flush()
    assert any(o.get("do") == "pas.layer.importPng" and o["args"]["name"] == "head" for o in api.bridge.calls[-1])
    n = api.paint("S", "head", [[30, 30], [31, 30]])["changed"]
    assert n == 2
    assert api.labels("S").exists()


def test_once_two_views_are_approved_only_they_shape_the_solve(tmp_path):
    api = knightish(tmp_path)
    api.set_joint("SW", "hand_l", 1.0, 1.0); api.flush()                    # a wild draft in a view nobody approved
    assert any(d == "SW" for d, _, _ in api.solve()["flagged"])
    api.approve_view("S"); api.approve_view("E")
    res = api.solve()
    assert set(res["views"]) == {"S", "E"} and not res["flagged"]


def test_paint_none_erases_pixels_from_every_part(tmp_path):
    api = knightish(tmp_path)
    api.segment("S"); api.flush()
    api.approve("segment", "S", "person")
    assert api.paint("S", "none", [[30, 30], [31, 30]])["changed"] == 2
    from studio import stages as st
    labels = st.load_labels(st.labels_path(api.ch, "S"))
    assert labels[30, 30] == -1 and labels[30, 31] == -1
    assert not api.approvals.approved("segment", "S")
    pngs = list((api.ch.render_dir / "parts").glob("S_*.png"))
    assert pngs and all(np.asarray(Image.open(p).convert("RGBA"))[30, 30, 3] == 0 for p in pngs)
    assert api.paint("S", "head", [[30, 30]])["changed"] == 1             # an erased pixel can be given back
