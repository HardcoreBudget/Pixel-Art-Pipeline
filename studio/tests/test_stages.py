import json

import numpy as np
from PIL import Image

from studio import stages as st
from studio.segment import PARTS


def test_skeleton_store_round_trip(tmp_path):
    s = st.SkeletonStore(tmp_path / "skeleton.json")
    s.set_view("S", {"pelvis": (10, 20), "neck": (10, 8)})
    s.set_joint("S", "pelvis", 11.5, 20.5)
    s.approve("S")
    again = st.SkeletonStore(tmp_path / "skeleton.json")
    assert again.data["views"]["S"]["pelvis"] == [11.5, 20.5] and again.data["approved"] == ["S"]


def test_create_and_mark_ops():
    ops = st.create_ops("Assets/Characters/K/S.pas", "/x/S.png", 128, 128)
    assert ops[0] == {"create": {"path": "Assets/Characters/K/S.pas", "width": 128, "height": 128, "mode": "Rgba32"}}
    # a new document already has an empty layer 0: the design goes into it, so the design is layer 0
    assert ops[1] == {"do": "pas.layer.importPng", "args": {"path": "/x/S.png", "layer": 0}}
    assert ops[2] == {"do": "pas.layer.properties", "args": {"layer": 0, "name": "design"}} and ops[-1] == {"save": True}
    marks = st.joint_mark_ops("Assets/Characters/K/S.pas", {"head": (63.9, 20.5)})
    assert marks[1] == {"do": "pas.marks.point", "args": {"frame": 0, "name": "j.head", "x": 63, "y": 20}}


def test_part_pngs_and_layer_ops(tmp_path):
    rgba = np.zeros((4, 4, 4), np.uint8); rgba[..., 3] = 255
    labels = np.full((4, 4), list(PARTS).index("torso"), np.int16); labels[0, 0] = list(PARTS).index("head")
    pngs = st.write_part_pngs(rgba, labels, tmp_path, "S")
    assert set(pngs) == {"head", "torso"}
    assert np.asarray(Image.open(pngs["head"]))[0, 0, 3] == 255 and np.asarray(Image.open(pngs["head"]))[1, 1, 3] == 0
    ops = st.part_layer_ops("A.pas", pngs)
    names = [o["args"]["name"] for o in ops if o.get("do") == "pas.layer.importPng"]
    assert names == ["torso", "head"]                       # PART_ORDER: torso under head
    assert ops[1] == {"do": "pas.layer.properties", "args": {"layer": 0, "visible": False, "locked": True}}


def test_fill_check_turns_each_limb_both_ways(tmp_path):
    ops = st.fill_check_ops("A.pas", {"upper_arm_l": 3, "torso": 1}, {"upper_arm_l": (20.5, 30.5)}, tmp_path)
    checks = [o for o in ops if o.get("query") == "pas.check.pose"]
    assert len(checks) == 2 and checks[0]["args"]["turns"] == [3, 40, 20.5, 30.5, 20.5, 30.5, 1]
    assert checks[1]["args"]["turns"][1] == -40 and checks[0]["args"]["out"].endswith(".json")


def test_a_second_split_reuses_part_layers_and_drops_parts_that_are_gone():
    existing = {"design": 0, "torso": 1, "head": 2, "thigh_l": 3}
    ops = st.part_layer_ops("A.pas", {"torso": "/t.png", "head": "/h.png", "shin_r": "/s.png"}, existing=existing)
    body = ops[2:-1]
    assert {"do": "pas.pixels.clear", "args": {"layer": 1, "frame": 0}} in body
    assert {"do": "pas.layer.importPng", "args": {"path": "/t.png", "layer": 1, "frame": 0}} in body
    removes = [o for o in body if o.get("do") == "pas.layer.remove"]
    assert removes == [{"do": "pas.layer.remove", "args": {"layer": 3}}]
    assert body[-1] == {"do": "pas.layer.importPng", "args": {"path": "/s.png", "name": "shin_r"}}   # new parts last
    assert body.index(removes[0]) < len(body) - 1


def test_duplicate_part_layers_are_removed_and_parts_land_in_the_first():
    names = ["design", "torso", "head", "torso", "shin_l", "torso"]       # a list in index order may repeat a name
    ops = st.part_layer_ops("A.pas", {"torso": "/t.png", "head": "/h.png"}, existing=names)
    body = ops[2:-1]
    removes = [o["args"]["layer"] for o in body if o.get("do") == "pas.layer.remove"]
    assert removes == [5, 4, 3]                                             # highest first: the others hold
    assert {"do": "pas.layer.importPng", "args": {"path": "/t.png", "layer": 1, "frame": 0}} in body
    assert {"do": "pas.layer.importPng", "args": {"path": "/h.png", "layer": 2, "frame": 0}} in body
    assert max(body.index({"do": "pas.layer.remove", "args": {"layer": i}}) for i in removes) < \
        body.index({"do": "pas.pixels.clear", "args": {"layer": 1, "frame": 0}})
