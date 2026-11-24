import pytest
from studio import brief as br, gate
from studio.api import StudioRefused
from studio.tests.test_api_stages import knightish


def _auto(api):
    b = api.brief()
    api.set_brief({**b, "directions": ["S"], "review": {s: "auto" for s in b["review"]}})


def test_every_stage_may_be_auto(tmp_path):
    api = knightish(tmp_path)
    _auto(api)
    assert all(m == "auto" for m in api.brief()["review"].values())
    with pytest.raises(ValueError, match="review.cels"):
        br.validate({**api.brief(), "review": {**api.brief()["review"], "cels": "robot"}})


def test_auto_approves_each_stage_once_its_rule_holds(tmp_path):
    api = knightish(tmp_path)
    _auto(api)
    r = api.solve()
    assert not [f for f in r["flagged"] if f[0] == "S"]
    assert api.progress()["stages"]["skeleton"]["approved"] == 1
    api.segment("S"); api.flush()
    assert api.progress()["stages"]["segment"]["approved"] == 1
    api.build_cels("S")
    st = api.progress()["stages"]["cels"]
    assert st["items"] and st["approved"] == st["items"]
    api.assemble("S")
    assert all(i.startswith("assembly") or i.startswith("check") for i in gate.open_items(api))


def test_a_moved_joint_reopens_and_the_next_clean_solve_reapproves(tmp_path):
    api = knightish(tmp_path)
    _auto(api)
    api.solve()
    x, y = api.skel.data["views"]["S"]["head"]
    api.set_joint("S", "head", x + 0.5, y)
    assert api.progress()["stages"]["skeleton"]["approved"] == 0
    api.solve()
    assert api.progress()["stages"]["skeleton"]["approved"] == 1


def test_auto_approvals_need_the_auto_mode(tmp_path):
    api = knightish(tmp_path)
    api.set_brief({**api.brief(), "directions": ["S"]})          # person review: nothing approves by itself
    api.solve(); api.segment("S"); api.flush()
    st = api.progress()["stages"]
    assert st["skeleton"]["approved"] == 0 and st["segment"]["approved"] == 0


def test_a_prompt_only_animation_must_get_its_motion_first(tmp_path):
    api = knightish(tmp_path)
    b = api.brief()
    api.set_brief({**b, "directions": ["S"], "animations": b["animations"] + [{"name": "pocket", "prompt": "grab from back pocket", "fps": 8}]})
    with pytest.raises(StudioRefused, match="write its motion first"):
        api.assemble("S", "pocket")


def test_a_clean_auto_assembly_leaves_an_approval_a_mirror_can_flip(tmp_path, monkeypatch):
    api = knightish(tmp_path)
    b = api.brief()
    api.set_brief({**b, "directions": ["S", "E", "SW"], "mirror": {"SW": "E"}, "review": {s: "auto" for s in b["review"]}})
    api._auto_assembly("E", "walk", [{"check": "strays"}])
    assert api.approvals.record("assembly", "E/walk") is None
    api._auto_assembly("E", "walk", [])
    assert api.approvals.record("assembly", "E/walk")["by"] == "auto"
    api._auto_assembly("E", "walk", [{"check": "strays"}])          # a later failing assembly takes it back
    assert api.approvals.record("assembly", "E/walk") is None
    api.set_brief({**api.brief(), "review": {**api.brief()["review"], "assembly": "judge"}})
    api._auto_assembly("E", "walk", [])                              # only in auto mode
    assert api.approvals.record("assembly", "E/walk") is None
