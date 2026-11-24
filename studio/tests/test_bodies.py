import pytest

from studio import bodies, cels, motion, segment, skeleton

BODIES = ["biped", "quadruped", "winged", "object"]


def test_biped_is_the_old_constants():
    b = bodies.get("biped")
    assert list(b.parts) == ["head", "torso", "upper_arm_l", "forearm_l", "upper_arm_r", "forearm_r",
                             "thigh_l", "shin_l", "thigh_r", "shin_r", "item_l", "item_r"]
    assert segment.PARTS is b.parts and cels.PART_RIG is b.rig and cels.PART_PARENT is b.part_parent
    assert segment.PART_ORDER == list(b.order) and motion.FEET == b.feet
    assert skeleton.TEMPLATES["biped"]["rest"] is b.rest
    assert bodies.get(None) is b and bodies.resolve("biped") is b and bodies.resolve(b) is b


@pytest.mark.parametrize("name", BODIES)
def test_every_body_is_consistent(name):
    b = bodies.get(name)
    assert set(b.parents) == set(b.rest) and b.parents[b.root] is None
    assert all(p is None or p in b.rest for p in b.parents.values())
    assert set(b.rig) == set(b.parts) == set(b.part_parent) == set(b.order)
    for part, (pivot, (a, c)) in b.rig.items():
        assert pivot in b.rest and a in b.rest and c in b.rest, part
    for part, spec in b.parts.items():
        assert all(j in b.rest for bone in spec["bones"] for j in bone), part
    assert all(f in b.rest for f in b.feet) and all(j in b.rest for j in b.scale_from)
    assert len([p for p, q in b.part_parent.items() if q is None]) == 1
    assert all(p in b.parts and j in b.rest for p, j in b.caps.items())


def test_unknown_body_names_the_known_ones():
    with pytest.raises(KeyError, match="biped"):
        bodies.get("snake")


import numpy as np

from studio import assemble
from studio import brief as br

TOY = bodies.Body(
    name="toy", rest={"base": (0.0, 1.0, 0.0), "top": (0.0, 0.5, 0.0), "tip": (0.0, 0.0, 0.0)},
    parents={"base": None, "top": "base", "tip": "top"}, root="base", scale_from=("base", "tip"),
    parts={"stem": {"bones": [("base", "top")], "radius": 0.1}, "flag": {"bones": [("top", "tip")], "radius": 0.1}},
    rig={"stem": ("base", ("base", "top")), "flag": ("top", ("top", "tip"))},
    part_parent={"stem": None, "flag": "stem"}, order=("stem", "flag"), feet=("base",), motions=("idle",))


def test_a_toy_body_segments_and_places_by_its_own_rig():
    rgba = np.zeros((20, 8, 4), np.uint8); rgba[0:20, 3:5] = (200, 50, 50, 255)
    joints = {"base": (4.0, 20.0), "top": (4.0, 10.0), "tip": (4.0, 0.0)}
    lab = segment.label_map(rgba, joints, 20, body=TOY)
    names = list(TOY.parts)
    assert (lab[2:8, 3] == names.index("flag")).all() and (lab[12:18, 3] == names.index("stem")).all()
    posed = dict(joints, tip=(14.0, 10.0))                 # the flag turns 90 degrees clockwise about "top"
    assert cels.delta_angle(joints, posed, "flag", body=TOY) == 90.0
    out = assemble.place_frame(joints, posed, ["stem", "flag"], [0, 90], assemble.Placer(), body=TOY)
    assert out["flag"]["angle"] == 90 and (out["stem"]["dx"], out["stem"]["dy"]) == (0, 0)
    rest3d = {j: list(p) for j, p in TOY.rest.items()}
    assert assemble.draw_order(rest3d, 0.0, ["flag", "stem"], body=TOY) == ["stem", "flag"]
    assert cels.hinges(TOY) == {"stem": {"flag"}, "flag": {"stem"}}


def test_a_body_without_the_motion_says_which_it_has():
    with pytest.raises(ValueError, match="toy body has no 'walk' motion; it has: idle"):
        motion.motion_frames({"name": "w", "template": "walk"}, TOY.rest, TOY.parents, body=TOY)


def test_the_brief_refuses_an_unknown_body():
    b = dict(br.DEFAULT, body="snake")
    with pytest.raises(ValueError, match="body must be one of"):
        br.validate(b)


def _draw_body(body, direction, h=40, w=80):
    """A synthetic view: each part's bones drawn as thick strokes, a colour per part, from the rest pose."""
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (w, h + 4), (0, 0, 0, 0)); g = ImageDraw.Draw(img)
    pts = {j: (w / 2 + skeleton.project(p, skeleton.YAW[direction])[0] * h, 2 + p[1] * h) for j, p in body.rest.items()}
    for k, (name, spec) in enumerate(body.parts.items()):
        col = (40 + 15 * k, 200 - 12 * k, 90 + 9 * k, 255)
        for a, b in spec["bones"]:
            g.line([pts[a], pts[b]], fill=col, width=max(2, int(spec["radius"] * h)))
    return np.asarray(img), pts


def test_a_side_view_quadruped_splits_into_its_legs_head_and_tail():
    q = bodies.get("quadruped")
    rgba, pts = _draw_body(q, "E")
    alpha = rgba[..., 3] > 0
    joints = skeleton.draft_view(alpha, "E", body=q)
    assert abs(joints["head"][0] - pts["head"][0]) < 3 and abs(joints["head"][1] - pts["head"][1]) < 3
    lab = segment.label_map(rgba, joints, float(alpha.any(1).sum()), body=q, bias=segment.side_bias(90.0, q))
    names = list(q.parts)
    at = lambda j: names[lab[int(pts[j][1]), int(pts[j][0])]]
    assert at("head") == "head"
    assert at("tail_tip") in ("tail", "tail_tip")
    assert at("hpaw_r") == "hleg_lower_r" and at("fpaw_r") == "fleg_lower_r"      # E: the near side is r
    extra = segment.standins(rgba, lab, 90.0, body=q)
    assert {"fleg_lower_l", "hleg_lower_l"} <= set(extra)                          # the far legs get stand-ins


def test_a_front_view_wyvern_splits_wings_from_the_body():
    w = bodies.get("winged")
    rgba, pts = _draw_body(w, "S", h=48, w=96)
    alpha = rgba[..., 3] > 0
    joints = skeleton.draft_view(alpha, "S", body=w)
    lab = segment.label_map(rgba, joints, float(alpha.any(1).sum()), body=w)
    names = list(w.parts)
    at = lambda j: names[lab[int(pts[j][1]), min(int(pts[j][0]), rgba.shape[1] - 1)]]
    assert at("wtip_l") == "wingtip_l" and at("wtip_r") == "wingtip_r"     # S view: the character's left is screen right
    assert at("head") == "head" and at("foot_l") == "shin_l"


def test_extras_add_a_part_with_its_own_joints_after_its_parent():
    b = bodies.with_extras(bodies.get("object"), [{"name": "lid", "parent": "body", "kind": "rigid"},
                                                  {"name": "coin", "parent": "body"}])
    assert b.part_parent["lid"] == "body" and b.parents["lid_pivot"] == "base" and b.parents["lid_tip"] == "lid_pivot"
    assert b.rig["lid"] == ("lid_pivot", ("lid_pivot", "lid_tip"))
    assert b.order == ("body", "lid", "coin") and not b.spin
    assert bodies.with_extras(b, []) is b


def test_a_spinning_extra_has_a_full_circle_and_turns_by_its_channel_on_top_of_its_parent():
    b = bodies.with_extras(bodies.get("biped"), [{"name": "gear", "parent": "torso", "kind": "spin"}])
    assert "gear" in b.spin
    rest = {"gear_pivot": (10.0, 10.0), "gear_tip": (10.0, 14.0)}
    angles = cels.needed_angles([rest], rest, 45, ["gear"], body=b)
    assert angles == [-135, -90, -45, 0, 45, 90, 135, 180]
    pl = assemble.place_frame(rest, rest, ["gear"], angles, assemble.Placer(), body=b, channels={"spin": {"gear": 100}})
    assert pl["gear"]["angle"] == 90
    leaned = {"gear_pivot": (10.0, 10.0), "gear_tip": (6.0, 10.0)}        # the parent leaned 90 clockwise
    pl = assemble.place_frame(rest, leaned, ["gear"], angles, assemble.Placer(), body=b, channels={"spin": {"gear": 40}})
    assert pl["gear"]["angle"] == 135                                    # the lean (90) plus the spin (40)
    pl = assemble.place_frame(rest, rest, ["gear"], angles, assemble.Placer(), body=b, channels={"spin": {"gear": -179}})
    assert pl["gear"]["angle"] == 180                                    # the circle wraps: -179 is next to 180


def test_brief_extras_are_checked():
    ok = dict(br.DEFAULT, body="object", extras=[{"name": "lid", "parent": "body"}, {"name": "gem", "parent": "lid"}])
    br.validate(ok)
    for extras, msg in (([{"name": "body", "parent": "body"}], "not used by the body"),
                        ([{"name": "lid", "parent": "hat"}], "parent 'hat'"),
                        ([{"name": "lid", "parent": "body", "kind": "wobbly"}], "kind must be")):
        with pytest.raises(ValueError, match=msg):
            br.validate(dict(br.DEFAULT, body="object", extras=extras))


def test_keyframe_channels_are_checked_and_spin_rates_add_up():
    b = bodies.with_extras(bodies.get("biped"), [{"name": "gear", "parent": "torso", "kind": "spin"}])
    rest = skeleton.complete({j: list(p) for j, p in bodies.BIPED.rest.items()}, b)
    with pytest.raises(ValueError, match="not spinning parts"):
        motion.motion_frames({"name": "x", "keyframes": [{"spin": {"head": 10}}]}, rest, b.parents, body=b)
    with pytest.raises(ValueError, match="not parts of the biped body"):
        motion.motion_frames({"name": "x", "keyframes": [{"hide": ["hat"]}]}, rest, b.parents, body=b)
    spec = {"name": "idle", "template": "idle", "spin": {"gear": 30}}
    assert len(motion.motion_frames(spec, rest, b.parents, body=b)) == 8
    ch = motion.frame_channels(spec, 8)
    assert [c["spin"]["gear"] for c in ch] == [0, 30, 60, 90, 120, 150, 180, 210]


def test_complete_places_an_unplaced_extra_joint_from_its_parent():
    b = bodies.with_extras(bodies.get("object"), [{"name": "lid", "parent": "body"}])
    solved = {"base": [0.0, 0.0, 0.0], "top": [0.0, -40.0, 0.0]}            # 40 px tall in solve units
    out = skeleton.complete(solved, b)
    assert out["lid_pivot"] == [0.0, 0.0, 0.0] and np.allclose(out["lid_tip"], [0.0, 4.0, 0.0])
