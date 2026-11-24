from studio import cels as ce


def test_delta_angle_is_clockwise_positive_and_ignores_short_bones():
    rest = {"shoulder_l": (10, 10), "elbow_l": (10, 20)}                     # hanging straight down
    assert ce.delta_angle(rest, {"shoulder_l": (10, 10), "elbow_l": (0, 10)}, "upper_arm_l") == 90.0   # now pointing left: clockwise
    assert ce.delta_angle(rest, {"shoulder_l": (10, 10), "elbow_l": (11, 10)}, "upper_arm_l") == 0.0   # 1 px long: unreadable
    assert ce.delta_angle(rest, {"shoulder_l": (5, 5), "elbow_l": (5, 15)}, "upper_arm_l") == 0.0      # moved, not turned


def test_quantize_step_and_needed_angles():
    assert ce.quantize(22, 15) == 15 and ce.quantize(-23, 15) == -30 and ce.quantize(-1, 15) == 0
    assert ce.step_for(60) == 15 and ce.step_for(32) == 30
    rest = {"hip_l": (0, 0), "knee_l": (0, 10)}
    frames = [{"hip_l": (0, 0), "knee_l": (-3, 10)}, {"hip_l": (0, 0), "knee_l": (4, 10)}]
    assert ce.needed_angles(frames, rest, 15, ["thigh_l"]) == [-15, 0, 15]


def test_cel_ops_import_every_part_on_every_frame_and_turn_cleanly():
    ops = ce.cel_ops("A_cels.pas", {"torso": "/t.png", "head": "/h.png"}, [0, 15], {"torso": (5.5, 9.5), "head": (5.5, 4.5)}, 32, 32)
    assert ops[0]["create"]["path"] == "A_cels.pas"
    turns = [o["args"] for o in ops if o.get("do") == "pas.transform.free"]
    assert {(t["layer"], t["frame"], t["angle"]) for t in turns} == {(0, 1, 15), (1, 1, 15)}
    assert all(t["clean"] for t in turns) and turns[0]["pivotX"] == 5.5
    assert sum(1 for o in ops if o.get("do") == "pas.layer.importPng") == 4 and ops[-1] == {"save": True}


def test_cel_store(tmp_path):
    s = ce.CelStore(tmp_path / "cels.json")
    s.set_built("S", ["head"], [0, 15])
    assert s.toggle("S", "head", 15) is True and s.approved("S", "head", 15)
    s.approve_all("S")
    assert ce.CelStore(tmp_path / "cels.json").approved("S", "head", 0)


def test_hinges_are_parent_and_children():
    h = ce.hinges()
    assert h["thigh_l"] == {"torso", "shin_l"} and h["item_r"] == {"forearm_r"} and "head" in h["torso"]


def test_each_part_gets_only_the_angles_it_needs():
    from studio import bodies
    b = bodies.with_extras(bodies.get("biped"), [{"name": "gear", "parent": "torso", "kind": "spin"}])
    rest = {"hip_l": (0, 0), "knee_l": (0, 10), "gear_pivot": (5, 5), "gear_tip": (5, 9), "neck": (0, -5), "pelvis": (0, 0)}
    frames = [dict(rest, knee_l=(-3, 10)), dict(rest, knee_l=(4, 10))]
    pa = ce.needed_by_part(frames, rest, 45 // 3, ["thigh_l", "gear"], body=b)
    assert pa["thigh_l"] == [-15, 0, 15] and len(pa["gear"]) == 24          # only the gear goes all the way round
    assert ce.needed_angles(frames, rest, 15, ["thigh_l", "gear"], body=b) == sorted(set(pa["thigh_l"]) | set(pa["gear"]))
    moved = ce.needed_by_part(frames, rest, 15, ["thigh_l"], body=b, extra={"thigh_l": [92]})
    assert 90 in moved["thigh_l"]                                          # a loose part's move angle is drawn too


def test_an_item_shares_its_forearm_angles():
    rest = {"elbow_l": (0, 0), "hand_l": (0, 8), "shoulder_l": (0, -8)}
    frames = [dict(rest, hand_l=(8, 0))]
    pa = ce.needed_by_part(frames, rest, 15, ["forearm_l", "item_l"])
    assert set(pa["forearm_l"]) <= set(pa["item_l"])


def test_cel_ops_and_exports_skip_the_angles_a_part_does_not_need():
    pngs, piv = {"torso": "/t.png", "head": "/h.png"}, {"torso": (5.5, 9.5), "head": (5.5, 4.5)}
    ops = ce.cel_ops("A_cels.pas", pngs, [0, 15, 30], piv, 32, 32, part_angles={"torso": [0, 15, 30], "head": [0]})
    turns = {(o["args"]["layer"], o["args"]["frame"]) for o in ops if o.get("do") == "pas.transform.free"}
    assert turns == {(0, 1), (0, 2)}                                       # torso is layer 0 in biped order
    assert sum(1 for o in ops if o.get("do") == "pas.layer.importPng") == 4  # head on frame 0 only
    ex = ce.export_ops("A_cels.pas", ["torso", "head"], [0, 15, 30], "/o", part_angles={"torso": [0, 15, 30], "head": [0]})
    assert [o["args"]["out"] for o in ex[1:]] == ["/o/torso_0.png", "/o/torso_15.png", "/o/torso_30.png", "/o/head_0.png"]


def test_the_store_keys_follow_each_parts_angles(tmp_path):
    s = ce.CelStore(tmp_path / "cels.json")
    s.set_built("S", ["torso", "head"], [0, 15], part_angles={"torso": [0, 15], "head": [0]})
    assert s.keys("S") == [("torso", 0), ("torso", 15), ("head", 0)]
    s.set_built("E", ["head"], [0, 15])                                     # an older build: every part, every angle
    assert s.keys("E") == [("head", 0), ("head", 15)]
