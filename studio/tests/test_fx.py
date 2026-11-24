from studio import fx
from studio.tests.test_api_stages import knightish


def test_the_fx_layer_is_added_once_on_top_or_behind():
    ops, i = fx.ensure_ops("A.pas", ["design", "torso", "head"])
    assert i == 3 and {"do": "pas.layer.add", "args": {"name": "fx", "index": 3}} in ops
    assert fx.ensure_ops("A.pas", ["design", "torso", "fx"]) == ([], 2)
    ops, i = fx.ensure_ops("A.pas", ["design", "torso"], behind=True)
    assert i == 0 and ops[1]["args"] == {"name": "fx_back", "index": 0}


def test_kept_drops_offsets_a_shorter_animation_no_longer_has_and_empty_frames(tmp_path):
    from PIL import Image
    for k in range(4):
        Image.new("RGBA", (4, 4), (255, 0, 0, 255 if k != 1 else 0)).save(tmp_path / f"fx_{k}.png")
    keep, dropped = fx.kept(tmp_path, "fx", 3)
    assert sorted(keep) == [0, 2] and dropped == [3]                    # frame 1 was never drawn on


def test_reassembly_keeps_what_was_drawn_on_the_fx_layer_and_checks_without_it(tmp_path):
    api = knightish(tmp_path)
    api.solve(); api.set_motion({"name": "walk", "template": "walk", "settings": {"frames": 4}, "fps": 8})
    api.segment("S"); api.flush(); api.build_cels("S"); api.approve_cels("S")
    parts = api.cels.data["S"]["parts"]
    layers = ["design"] + parts + ["fx"]
    doc = {"width": 64, "height": 64, "revision": 9, "frames": [{"index": i} for i in range(5)],
           "layers": [{"index": i, "name": n, "parent": -1, "group": False, "visible": True} for i, n in enumerate(layers)],
           "tags": [{"name": "walk", "from": 1, "to": 4, "index": 0}]}
    api._doc = lambda d: doc
    res = api.assemble("S", "walk")
    assert res["frames"] == 4 and res["fx_dropped"] == {}
    calls = api.bridge.calls
    exp = next(c for c in calls if any(o.get("query") == "pas.layer.exportPng" and o["args"]["layer"] == len(layers) - 1
                                       and "fx_" in o["args"]["out"] for o in c))
    assert [o["args"]["frame"] for o in exp[1:]] == [1, 2, 3, 4]
    asm_ops = next(c for c in calls if any(o.get("do") == "pas.tag.add" for o in c))
    fx_index = len(layers) - 1                                         # fx stays on top after the reorder
    back = [o for o in asm_ops if o.get("do") == "pas.layer.importPng" and o["args"].get("layer") == fx_index]
    assert [o["args"]["frame"] for o in back] == [1, 2, 3, 4] and asm_ops[-1] == {"save": True}
    check = next(c for c in reversed(calls) if any(o.get("query") == "pas.check.tears" for o in c))   # marks are queued after
    assert {"do": "pas.layer.properties", "args": {"layer": fx_index, "visible": False}} in check
    assert check.index({"do": "pas.layer.properties", "args": {"layer": fx_index, "visible": False}}) < \
        next(i for i, o in enumerate(check) if o.get("query") == "pas.check.tears")


def test_add_fx_needs_the_animation_and_says_when_it_has_no_frames_yet(tmp_path):
    import pytest
    from studio.api import StudioRefused
    api = knightish(tmp_path)
    api.solve()
    with pytest.raises(StudioRefused, match="no animation 'dance'"):
        api.add_fx("S", "dance")
    out = api.add_fx("S", "walk")
    assert out["name"] == "fx" and out["frames"] is None and "assemble S walk first" in out["note"]
    assert any({"do": "pas.layer.add", "args": {"name": "fx", "index": 2}} in c for c in api.bridge.calls)
