import numpy as np

from studio.tests.test_api_stages import knightish


def test_motion_cels_and_assembly_flow(tmp_path):
    api = knightish(tmp_path)
    api.solve()
    assert api.motion()["template"] == "walk"
    api.set_motion({"name": "walk", "template": "walk", "settings": {"frames": 4}, "fps": 8})
    api.segment("S"); api.flush()
    built = api.build_cels("S")
    assert 0 in built["angles"] and "torso" in built["parts"]
    assert any(o.get("do") == "pas.transform.free" for call in api.bridge.calls for o in call) or built["angles"] == [0]
    res = api.assemble("S")
    assert res["error"] == "unapproved" and res["missing"]
    api.approve_cels("S")
    res = api.assemble("S")
    assert res["frames"] == 4 and res["tag"] == "walk"
    last = api.bridge.calls[-2]                                              # the assembly op list (then the check)
    assert sum(1 for o in last if o.get("do") == "pas.frame.add") == 4


def test_motion_frames_are_compared_with_the_projected_rest(tmp_path):
    api = knightish(tmp_path)
    api.set_joint("S", "knee_l", 1.0, 1.0); api.flush()                     # one art joint far off: the solve disagrees
    api.set_motion({"name": "still", "keyframes": [{"rots": {}, "root": [0, 0, 0]}], "fps": 8})
    rest, posed = api._rest_projected("S"), api._posed2d("S", "still")[0]
    assert all(abs(rest[j][k] - posed[j][k]) < 1e-9 for j in rest for k in (0, 1))   # a still pose moves nothing


def test_server_routes_for_motion(tmp_path):
    import json as _j
    import threading
    import urllib.request
    from studio.server import make_server
    api = knightish(tmp_path)
    srv = make_server(api, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        assert _j.loads(urllib.request.urlopen(base + "/api/motion").read())["template"] == "walk"
        req = urllib.request.Request(base + "/api/motion", data=_j.dumps({"name": "idle", "template": "idle", "settings": {}, "fps": 6}).encode(), method="POST")
        assert _j.loads(urllib.request.urlopen(req).read())["name"] == "idle"
        assert _j.loads(urllib.request.urlopen(base + "/api/cels?dir=S").read())["angles"] == []
    finally:
        srv.shutdown()


def test_a_refused_op_stops_the_build_with_its_message(tmp_path):
    import pytest
    from studio.api import StudioRefused
    api = knightish(tmp_path)
    api.solve(); api.segment("S"); api.flush()
    real = api.bridge.ops
    def refusing(ops):
        res = real(ops)
        if any("create" in o for o in ops):
            res["ops"][-2] = {"ok": False, "message": "the layer is locked"}
        return res
    api.bridge.ops = refusing
    api.set_motion({"name": "walk", "template": "walk", "settings": {"frames": 4, "stride": 40}, "fps": 8})
    with pytest.raises(StudioRefused, match="locked"):
        api.build_cels("S")


def test_two_animations_live_side_by_side(tmp_path):
    api = knightish(tmp_path)
    api.solve(); api.segment("S"); api.flush()
    api.set_motion({"name": "idle", "template": "idle", "settings": {"frames": 4}, "fps": 6})
    assert [a["name"] for a in api.brief()["animations"]] == ["walk", "idle"]
    api.build_cels("S"); api.approve_cels("S")
    res = api.assemble("S", "idle")
    assert res["tag"] == "idle" and res["frames"] == 4
    assert any(o.get("args", {}).get("name") == "idle" for o in api.bridge.calls[-2] if o.get("do") == "pas.tag.add")
    assert api.assemble("S", "jump")["error"] == "no such animation"


def test_a_failing_check_becomes_a_quest_that_closes_when_it_passes(tmp_path):
    api = knightish(tmp_path)
    api.solve(); api.segment("S"); api.flush()
    api.set_motion({"name": "walk", "template": "walk", "settings": {"frames": 2}, "fps": 8})
    api.build_cels("S"); api.approve_cels("S")
    real = api.bridge.ops
    hole = {"on": True}
    def tears(ops):
        res = real(ops)
        for k, o in enumerate(ops):
            if o.get("query") == "pas.check.tears":
                rows = [{"frame": 2, "pinholes": 1 if hole["on"] else 0, "islands": 0,
                         "pockets": [[30, 40, 1]] if hole["on"] else [], "touching": [[]] if hole["on"] else []}]
                res["ops"][k] = {"ok": True, "message": "", "data": {"frames": rows}}
        return res
    api.bridge.ops = tears
    r = api.assemble("S")
    assert any(f["check"] == "pinholes" for f in r["failures"])
    q = [t for t in api.review.threads() if t.get("key") == "S/walk/pinholes/0"]
    assert len(q) == 1 and q[0]["state"] == "open" and q[0]["comments"][0]["author"] == "check"
    hole["on"] = False
    api.assemble("S")
    q = api.review.get(q[0]["name"])
    assert q["state"] == "accepted" and q["comments"][-1]["text"] == "passes now"      # a passing check closes itself
    assert len(api.review.by_key("S/walk/pinholes/")) == 1


def test_a_brief_extra_that_spins_gets_its_circle_and_its_channel(tmp_path):
    api = knightish(tmp_path)
    api.solve()
    b = api.brief()
    b["extras"] = [{"name": "gear", "parent": "torso", "kind": "spin"}]
    b["animations"] = [{"name": "idle", "template": "idle", "settings": {"frames": 4}, "fps": 6, "spin": {"gear": 90}}]
    api.set_brief(b)
    assert "gear" in api.body.spin and "gear_pivot" in api._rig()[0]
    piv = api.skel.data["views"]["S"]["chest"]
    api.set_joint("S", "gear_pivot", piv[0], piv[1]); api.set_joint("S", "gear_tip", piv[0], piv[1] + 3)
    api.segment("S"); api.flush()
    built = api.build_cels("S")
    assert "gear" in built["parts"]
    assert set(range(-90, 181, 90)) <= set(built["angles"])
    import pytest
    with pytest.raises(ValueError, match="not spinning parts"):
        api.set_motion({"name": "bad", "keyframes": [{"spin": {"head": 5}}], "fps": 6})


def test_a_drawn_state_cel_is_made_kept_through_a_rebuild_and_used_by_a_keyframe(tmp_path):
    import pytest
    from studio.api import StudioRefused
    api = knightish(tmp_path)
    api.solve(); api.segment("S"); api.flush()
    with pytest.raises(StudioRefused, match="build them first"):
        api.add_cel_state("E", "head", "blink")
    built = api.build_cels("S")
    n = len(built["angles"])
    res = api.add_cel_state("S", "head", "blink")
    assert res["frame"] == n and res["layer"] == built["parts"].index("head")
    made = api.bridge.calls[-2]                                         # the state ops, then the export
    assert {"do": "pas.frame.add", "args": {"index": n}} in made
    assert any(o.get("args", {}).get("out", "").endswith("head_state_blink.png") for o in api.bridge.calls[-1])
    assert ("head", "state:blink") in api.cels.keys("S") and not api.cels.approved("S", "head", "state:blink")
    rebuilt = api.build_cels("S")
    assert rebuilt["states"] == {"head": ["blink"]} and api.cels.data["S"]["states"]["head"]["blink"] == len(rebuilt["angles"])
    kept = [o for c in api.bridge.calls for o in c if "states_kept" in str(o.get("args", {}).get("out", o.get("args", {}).get("path", "")))]
    assert kept                                                         # exported before the wipe, imported after
    api.set_motion({"name": "blink", "keyframes": [{"rots": {}}, {"cels": {"head": "blink"}}, {"cels": {"head": "wink"}}], "fps": 6})
    api.approve_cels("S")
    assert api.assemble("S", "blink")["missing"] == ["head|state:wink"]
    api.set_motion({"name": "blink", "keyframes": [{"rots": {}}, {"cels": {"head": "blink"}}], "fps": 6})
    res = api.assemble("S", "blink")
    assert res["frames"] == 2
    p = api.ch.render_dir / "frames" / "S_blink_placements.json"
    import json as _j
    assert _j.loads(p.read_text())[1]["head"]["state"] == "blink"
    assert len(api.cels.keys("S")) == len(rebuilt["parts"]) * len(rebuilt["angles"]) + 1          # the state is an item


def test_settings_a_template_does_not_take_are_refused_by_name(tmp_path):
    import pytest
    from studio.api import StudioRefused
    from studio.tests.test_api_stages import knightish
    api = knightish(tmp_path)
    with pytest.raises(ValueError, match="walk takes frames, stride"):
        api.set_motion({"name": "walk", "template": "walk", "settings": {"bend": 30}})


def test_ops_on_a_cels_document_refresh_its_exported_cels(tmp_path):
    from studio.tests.test_api_stages import knightish
    api = knightish(tmp_path)
    api.cels.set_built("S", ["head"], [0, 15], states={"head": {"open": 2}})
    api.ops([{"open": "Assets/Characters/K/S_cels.pas"}, {"do": "pas.pixels.set", "args": {}}, {"save": True}], "agent", [])
    outs = [o["args"]["out"] for o in api.bridge.calls[-1] if o.get("query") == "pas.layer.exportPng"]
    assert any(x.endswith("head_0.png") for x in outs) and any("state" in x for x in outs)
    n = len(api.bridge.calls)
    api.ops([{"open": "Assets/Characters/K/S.pas"}, {"save": True}], "agent", [])
    assert len(api.bridge.calls) == n + 1                              # a plain document: no export


def test_a_check_quest_points_at_its_animations_frames_where_they_are_now(tmp_path):
    from studio.tests.test_api_stages import knightish
    api = knightish(tmp_path)
    api._check_quests("S", "walk", 9, [{"check": "strays", "frame": 2, "rect": [1, 1, 3, 3], "text": "a stray"}])
    assert api.threads()[0]["frame"] == 11
    doc = {"tags": [{"name": "idle", "from": 1, "to": 6}, {"name": "walk", "from": 20, "to": 27}]}   # walk moved
    api._docs["S"] = doc
    assert api.threads()[0]["frame"] == 22
    m = api.message("raise the arm", "judge")                          # not a check quest: untouched
    assert [t["frame"] for t in api.threads() if t["name"] == m["name"]] == [m.get("frame")]
