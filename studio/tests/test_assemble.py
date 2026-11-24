import numpy as np

from studio import assemble as asm


def test_projection_and_depth_follow_the_view_convention():
    assert asm.to_screen((10, 5, 0), 0, (64, 40), 1.0) == (74.0, 45.0)
    assert asm.depth((10, 0, 0), 90) < 0 < asm.depth((-10, 0, 0), 90)       # E view: the left side is the far side


def test_draw_order_puts_the_far_arm_behind_the_torso_in_a_side_view():
    rest = {"pelvis": (0, 36, 0), "chest": (0, 26, 0), "shoulder_l": (9, 22, 0), "elbow_l": (11, 29, 1),
            "shoulder_r": (-9, 22, 0), "elbow_r": (-11, 29, 1), "hand_l": (12, 36, 3), "hand_r": (-12, 36, 3)}
    order = asm.draw_order(rest, 90, ["torso", "upper_arm_l", "upper_arm_r", "forearm_r", "item_r"])
    assert order.index("upper_arm_l") < order.index("torso") < order.index("upper_arm_r")
    assert order.index("item_r") == order.index("forearm_r") - 1


def test_placer_whole_pixels_with_hysteresis():
    p = asm.Placer()
    assert p.place("shin_l", (3.4, 0.0)) == (3, 0)
    assert p.place("shin_l", (3.6, 0.6)) == (3, 0)                           # under 0.75 px from last: stays
    assert p.place("shin_l", (4.2, 0.9)) == (4, 1)


def test_place_frame_picks_the_nearest_cel_and_moves_by_the_pivot():
    rest = {"hip_l": (10, 10), "knee_l": (10, 20)}
    posed = {"hip_l": (12, 9), "knee_l": (2.0, 15.0)}                         # turned about 63 degrees clockwise
    out = asm.place_frame(rest, posed, ["thigh_l"], [0, 30, 60, 90], asm.Placer())
    assert {k: out["thigh_l"][k] for k in ("angle", "dx", "dy")} == {"angle": 60, "dx": 2, "dy": -1}


def test_compose_shifts_and_drops_off_canvas_pixels():
    img = np.zeros((4, 4, 4), np.uint8); img[0, 0] = (255, 0, 0, 255); img[3, 3] = (0, 255, 0, 255)
    out = asm.compose_part(img, 1, 1)
    assert tuple(out[1, 1]) == (255, 0, 0, 255) and out[..., 3].sum() == 255   # the corner pixel fell off


def test_reorder_and_assembly_ops():
    names = ["design", "a", "b", "c"]
    ops = asm.reorder_ops(names, ["c", "a", "b"])
    sim = names[:]
    for o in ops:
        n = sim.pop(o["args"]["layer"]); sim.insert(o["args"]["to"], n)
    assert sim == ["design", "c", "a", "b"]
    tags = [{"index": 0, "name": "walk", "from": 1, "to": 2}]
    a = asm.assembly_ops("K.pas", [{"head": "/f1_head.png"}, {"head": "/f2_head.png"}], {"head": 3}, tags, "walk", 10, frames=3)
    kinds = [o.get("do") for o in a[1:-1]]
    assert kinds[:3] == ["pas.tag.remove", "pas.frame.remove", "pas.frame.remove"]
    assert a[2]["args"] == {"frame": 2} and {"do": "pas.frame.add", "args": {"index": 1}} in a
    assert {"do": "pas.layer.importPng", "args": {"path": "/f2_head.png", "layer": 3, "frame": 2}} in a
    assert {"do": "pas.tag.add", "args": {"name": "walk", "from": 1, "to": 2, "direction": "Forward", "loops": True}} in a
    assert {"do": "pas.frame.duration", "args": {"frame": 1, "durationMs": 100}} in a


def test_a_part_keeps_its_cel_until_the_motion_is_well_past_it():
    rest = {"hip_l": (10, 10), "knee_l": (10, 20)}
    def at(deg):
        import math
        r = math.radians(deg)
        return {"hip_l": (10, 10), "knee_l": (10 - 10 * math.sin(r), 10 + 10 * math.cos(r))}
    p = asm.Placer()
    got = [asm.place_frame(rest, at(d), ["thigh_l"], [0, 15, 30], p)["thigh_l"]["angle"] for d in (0, 9, 6, 9, 12, 2)]
    assert got == [0, 0, 0, 0, 15, 0]                                         # 9 is under 0.75 of a step from 0; 12 is not


def test_a_child_is_placed_from_its_parent_so_joints_do_not_crack():
    rest = {"pelvis": (10, 30), "chest": (10, 20), "neck": (10, 10), "head": (10, 2)}
    posed = {"pelvis": (10, 28.6), "chest": (10, 18.6), "neck": (10, 8.4), "head": (10, 0.4)}   # 1.4 and 1.6 up
    out = asm.place_frame(rest, posed, ["head", "torso"], [0], asm.Placer())
    assert out["torso"]["dy"] == -1 and out["head"]["dy"] == -1                 # alone, the head would round to -2


def test_a_shortened_bone_slides_its_cel_so_the_far_end_lands_right():
    rest = {"knee_l": (10, 10), "foot_l": (10, 25)}
    posed = {"knee_l": (10, 10), "foot_l": (10, 22)}                          # a front view of a bent knee: 3 px shorter
    out = asm.place_frame(rest, posed, ["shin_l"], [0], asm.Placer())
    assert out["shin_l"]["dy"] == -3 and out["shin_l"]["dx"] == 0
    longer = asm.place_frame(rest, {"knee_l": (10, 10), "foot_l": (10, 27)}, ["shin_l"], [0], asm.Placer())
    assert longer["shin_l"]["dy"] == 0                                         # a cel never stretches


def test_re_assembly_replaces_only_its_own_animation():
    tags = [{"index": 0, "name": "walk", "from": 1, "to": 3}, {"index": 1, "name": "idle", "from": 4, "to": 5}]
    ops = asm.assembly_ops("K.pas", [{"head": "/a.png"}, {"head": "/b.png"}], {"head": 2}, tags, "walk", 10, frames=6)
    body = ops[1:-1]
    assert body[0] == {"do": "pas.tag.remove", "args": {"tag": 0}}
    assert [o["args"]["frame"] for o in body if o["do"] == "pas.frame.remove"] == [3, 2, 1]
    assert {"do": "pas.frame.add", "args": {"index": 3}} in body                 # 6 - 3 removed = 3 frames left
    assert {"do": "pas.tag.add", "args": {"name": "walk", "from": 3, "to": 4, "direction": "Forward", "loops": True}} in body
    assert asm.first_frame(tags, "walk", 6) == 3 and asm.first_frame([], "walk", 1) == 1


def test_draw_order_breaks_depth_ties_by_the_part_order_not_the_input_order():
    rest = {"pelvis": (0, 36, 0), "chest": (0, 26, 0), "neck": (0, 20, 0), "head": (0, 10, 0)}
    assert asm.draw_order(rest, 0, ["head", "torso"]) == asm.draw_order(rest, 0, ["torso", "head"]) == ["torso", "head"]


def test_an_item_rides_the_hand_its_forearm_cel_draws():
    rest = {"shoulder_l": (10, 0), "elbow_l": (10, 10), "hand_l": (10, 20)}
    posed = {"shoulder_l": (10, 0), "elbow_l": (10, 10), "hand_l": (0, 10)}       # the forearm turns 90 degrees
    out = asm.place_frame(rest, posed, ["upper_arm_l", "forearm_l", "item_l"], [0, 60], asm.Placer())
    f, i = out["forearm_l"], out["item_l"]
    assert f["angle"] == i["angle"] == 60                                         # the cel turns 60, not 90
    assert (i["dx"] - f["dx"], i["dy"] - f["dy"]) == (-9, -5)                     # where the 60-degree cel puts the hand


def test_channels_draw_states_loosen_and_hide_parts():
    from studio import bodies
    b = bodies.with_extras(bodies.get("object"), [{"name": "lid", "parent": "body"}, {"name": "gem", "parent": "lid"}])
    rest = {"base": (10.0, 20.0), "top": (10.0, 0.0), "lid_pivot": (10.0, 5.0), "lid_tip": (14.0, 5.0),
            "gem_pivot": (12.0, 4.0), "gem_tip": (12.0, 2.0)}
    parts, angles = ["body", "lid", "gem"], [-90, 0, 90]
    plain = asm.place_frame(rest, rest, parts, angles, asm.Placer(), body=b)
    st = asm.place_frame(rest, rest, parts, angles, asm.Placer(), body=b, channels={"cels": {"lid": "open2"}})
    assert st["lid"]["state"] == "open2" and st["lid"]["angle"] == 0
    mv = asm.place_frame(rest, rest, parts, angles, asm.Placer(), body=b, channels={"move": {"lid": [3, -5, 90]}})
    assert (mv["lid"]["dx"], mv["lid"]["dy"]) == (plain["lid"]["dx"] + 3, plain["lid"]["dy"] - 5)
    assert (mv["gem"]["dx"], mv["gem"]["dy"]) == (plain["gem"]["dx"] + 3, plain["gem"]["dy"] - 5)   # it hangs from the lid
    assert mv["lid"]["angle"] == 90 and mv["lid"]["loose"] and not mv["gem"].get("loose")
    hd = asm.place_frame(rest, rest, parts, angles, asm.Placer(), body=b, channels={"hide": ["gem"]})
    assert "gem" not in hd and "lid" in hd


def test_place_frame_takes_each_parts_own_angles_and_the_shared_step():
    rest = {"hip_l": (10, 10), "knee_l": (10, 20)}
    def at(deg):
        import math
        t = math.radians(deg)
        return {"hip_l": (10, 10), "knee_l": (10 - 10 * math.sin(t), 10 + 10 * math.cos(t))}
    shared, own = [0, 15, 30, 45], {"thigh_l": [0, 15, 30]}
    for seq in ((0, 9, 6, 9, 12, 2), (0, 20, 29, 40)):
        p1, p2 = asm.Placer(), asm.Placer()
        a = [asm.place_frame(rest, at(d), ["thigh_l"], shared, p1)["thigh_l"]["angle"] for d in seq]
        b = [asm.place_frame(rest, at(d), ["thigh_l"], own, p2, all_angles=shared)["thigh_l"]["angle"] for d in seq]
        assert all(x in own["thigh_l"] for x in b)
        assert a == b or seq == (0, 20, 29, 40)                             # 40 is beyond the part's own set
