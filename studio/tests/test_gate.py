from studio import gate
from studio.tests.test_api_stages import knightish


def _all_the_way(api):
    api.set_brief({**api.brief(), "directions": ["S"]})
    api.solve(); api.approve("skeleton", "S", "person")
    api.segment("S"); api.flush(); api.approve("segment", "S", "person")
    api.build_cels("S"); api.approve("cels", "S", "person")
    api.assemble("S")


def test_the_gate_lists_every_open_item_until_all_is_approved(tmp_path):
    api = knightish(tmp_path)
    api.set_brief({**api.brief(), "directions": ["S"]})
    items = gate.open_items(api)
    assert "skeleton S: not approved" in items and "cels S: not built" in items and "assembly S/walk: not assembled" in items
    _all_the_way(api)
    assert gate.open_items(api) == ["assembly S/walk: not approved"]
    api.approve("assembly", "S/walk", "person")
    assert gate.open_items(api) == []
    t = api.message("make the jump higher", "person")
    assert gate.open_items(api) == [f"quest {t['name']} open: make the jump higher"]
    api.set_state(t["name"], "fixed", "agent")
    assert gate.open_items(api) == [f"quest {t['name']} fixed, waiting for review"]


def test_auto_assembly_needs_only_clean_checks(tmp_path):
    api = knightish(tmp_path)
    api.set_brief({**api.brief(), "review": {**api.brief()["review"], "assembly": "auto"}})
    _all_the_way(api)
    assert gate.open_items(api) == []


def test_the_workers_own_asks_do_not_hold_the_gate(tmp_path):
    api = knightish(tmp_path)
    _all_the_way(api)
    api.approve("assembly", "S/walk", "person")
    api.message("ready for review: assembly S/walk", "agent")
    api.message("ready for review: cels S", "worker")
    assert gate.open_items(api) == []
    t = api.message("raise the arm", "judge")
    assert gate.open_items(api) == [f"quest {t['name']} open: raise the arm"]


def test_an_approval_waives_the_check_failures_it_was_made_over(tmp_path):
    api = knightish(tmp_path)
    _all_the_way(api)
    checks = api.ch.render_dir / "checks" / "S_walk.json"
    import json
    checks.write_text(json.dumps({"failures": [{"check": "order", "frame": 1, "rect": None, "text": "torso should be in front of shin_r in frame 1"}]}))
    assert "assembly S/walk: 1 check failure(s) (order)" in gate.open_items(api)
    api.approve("assembly", "S/walk", "person")
    assert gate.open_items(api) == []


def test_check_quests_of_an_approved_animation_do_not_hold_the_gate(tmp_path):
    api = knightish(tmp_path)
    _all_the_way(api)
    t = api.review.new_thread("S", 1, [0, 0, 1, 1], "a hole of 1 px in frame 1", "check", key="S/walk/pinholes/0")
    assert f"quest {t['name']} open: a hole of 1 px in frame 1" in gate.open_items(api)
    api.approve("assembly", "S/walk", "person")
    assert gate.open_items(api) == []


def test_an_approval_of_an_item_the_brief_does_not_have_is_refused(tmp_path):
    import pytest
    from studio.api import StudioRefused
    api = knightish(tmp_path)
    api.set_brief({**api.brief(), "directions": ["S"]})
    for stage, item in (("assembly", "S|walk"), ("assembly", "S/jump"), ("assembly", "N/walk"),
                        ("skeleton", "N"), ("segment", "s"), ("cels", "W")):
        with pytest.raises(StudioRefused, match="no such item"):
            api.approve(stage, item, "person")
    api.approve("skeleton", "S", "person")                      # the real ones still go through
