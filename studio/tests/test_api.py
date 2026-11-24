import json

from studio.api import StudioApi
from studio.character import Character
from studio.locks import LockTable
from studio.review import ReviewStore
from studio.tests.fakes import FakeBridge


def make(tmp_path):
    folder = tmp_path / "Assets" / "Characters" / "Hero"
    folder.mkdir(parents=True)
    (folder / "character.json").write_text(json.dumps({"name": "Hero", "directions": {"S": "Assets/Characters/Hero/S.pas"}}))
    ch = Character(folder, tmp_path)
    bridge = FakeBridge()
    return StudioApi(ch, bridge, LockTable(), ReviewStore(ch.review_path)), bridge


def test_summary_and_render_cache(tmp_path):
    api, bridge = make(tmp_path)
    s = api.summary()
    assert s["stage"] == "polish"
    assert s["directions"]["S"]["layers"][1]["name"] == "arm" and s["directions"]["S"]["frames"] == 2
    p1 = api.render("S", 0, "composite")
    n = len(bridge.calls)
    p2 = api.render("S", 0, "composite")
    assert p1 == p2 and p1.exists() and len(bridge.calls) == n        # cached at the same revision
    assert api.render("S", 0, "layer", 1).name.endswith("_l1.png")


def test_bones_from_poses(tmp_path):
    api, _ = make(tmp_path)
    assert api.bones("S", 0) == [{"layer": 1, "name": "arm", "parent": -1, "x": 13.0, "y": 14.0}]


def test_comment_writes_marks_and_threads(tmp_path):
    api, bridge = make(tmp_path)
    ts = api.comment("S", 1, [{"rect": [1, 2, 3, 4], "text": "a"}, {"rect": [5, 6, 1, 1], "text": "b"}], "person")
    assert [t["name"] for t in ts] == ["c001", "c002"]
    api.flush()                                    # marks are written in the background, in order
    ops = bridge.calls[-1]
    assert ops[0] == {"open": "Assets/Characters/Hero/S.pas"} and ops[-1] == {"save": True}
    boxes = [o["args"] for o in ops if o.get("do") == "pas.marks.box"]
    assert boxes[0] == {"frame": 1, "name": "c001", "kind": "Custom", "x": 1, "y": 2, "width": 3, "height": 4}


def test_ops_respect_locks(tmp_path):
    api, bridge = make(tmp_path)
    assert api.ops([{"do": "pas.layer.properties", "args": {"layer": 1, "visible": False}}], "agent", ["S/layer:1"])["exit"] == 0
    assert bridge.calls[-1][0] == {"open": "Assets/Characters/Hero/S.pas"}
    res = api.ops([{"do": "pas.layer.properties", "args": {"layer": 1, "visible": True}}], "person", ["S/layer:1"])
    assert res == {"exit": 1, "busy": ["S/layer:1"], "ops": []}


def test_bone_parents_from_character_json(tmp_path):
    api, _ = make(tmp_path)
    api.ch.bones = {"arm": "body"}                 # character.json "bones": the arm hangs from the body
    assert api.bones("S", 0)[0]["parent"] == 0


def test_info_reports_studio_and_review_version(tmp_path):
    api, bridge = make(tmp_path)
    assert api.info() == {"name": "Hero", "stage": "polish", "studio": True, "review": 0, "writes": 0}
    def down(): raise OSError("gone")
    bridge.health = down
    assert api.info()["studio"] is False


def test_comment_answers_before_the_slow_save(tmp_path):
    import threading
    api, bridge = make(tmp_path)
    gate = threading.Event()
    real = bridge.ops
    def slow(ops):
        gate.wait(5); return real(ops)
    bridge.ops = slow
    ts = api.comment("S", 0, [{"rect": [0, 0, 1, 1], "text": "x"}], "person")
    assert ts[0]["name"] == "c001" and api.review.get("c001")["state"] == "open"   # answered while the save waits
    assert api.pending_writes() == 1
    gate.set(); api.flush()
    assert api.pending_writes() == 0 and bridge.calls[-1][-1] == {"save": True}


def test_message_is_a_thread_without_an_area(tmp_path):
    api, bridge = make(tmp_path)
    n = len(bridge.calls)
    t = api.message("Give her a cape.", "person")
    assert t["name"] == "c001" and t["kind"] == "message" and t["rect"] is None and t["direction"] is None
    api.flush()
    assert len(bridge.calls) == n                  # no mark: nothing written to the .pas
    api.set_state("c001", "fixed", "agent")
    assert api.review.get("c001")["state"] == "fixed"
