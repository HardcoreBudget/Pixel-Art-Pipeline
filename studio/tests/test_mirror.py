import json
import numpy as np
import pytest
from PIL import Image
from studio import brief as br, gate
from studio.api import StudioRefused
from studio.tests.test_api_stages import knightish


def _brief(api, **kw):
    b = api.brief()
    api.set_brief({**b, "directions": ["S", "E", "SW"], "mirror": {"SW": "E"}, **kw})


def _fake_frames(api, monkeypatch):
    """The fake bridge renders 1x1 pictures: give E's walk three asymmetric frames instead."""
    pics = []
    for k in range(3):
        a = np.zeros((8, 8, 4), np.uint8); a[2, k] = (200, 30, 30, 255); a[5, 6] = (20, 20, 200, 255)
        pics.append(Image.fromarray(a, "RGBA"))
    monkeypatch.setattr(api, "_anim_frames", lambda d, n: [0, 1, 2])
    monkeypatch.setattr(api, "_render_frames", lambda d, f, sub: pics)
    return pics


def test_the_mirror_field_is_validated():
    b = {**br.DEFAULT, "size": 48, "directions": ["S", "E", "W"], "animations": [{"name": "walk", "template": "walk"}]}
    br.validate({**b, "mirror": {"W": "E"}})
    for bad in ({"W": "W"}, {"Q": "E"}, {"N": "E"}, {"W": "E", "E": "S"}, {"W": "NE"}, ["W"]):
        with pytest.raises(ValueError, match="mirror"):
            br.validate({**b, "mirror": bad})


def test_a_mirror_flips_the_approved_source_frames_into_the_target(tmp_path, monkeypatch):
    api = knightish(tmp_path)
    _brief(api)
    pics = _fake_frames(api, monkeypatch)
    with pytest.raises(StudioRefused, match="not approved"):
        api.mirror("SW", "walk")
    with pytest.raises(StudioRefused, match="not a mirrored direction"):
        api.mirror("S", "walk")
    api.approvals.approve("assembly", "E/walk", "person")
    out = api.mirror("SW", "walk")
    assert out == {"frames": 3, "source": "E", "tag": "walk"}
    ops = api.bridge.calls[-1]
    assert ops[0] == {"open": "Assets/Characters/K/SW.pas"}
    imports = [o["args"]["path"] for o in ops if o.get("do") == "pas.layer.importPng"]
    assert len(imports) == 3 and any(o.get("do") == "pas.tag.add" and o["args"]["name"] == "walk" for o in ops)
    for p, src in zip(imports, pics):
        assert np.array_equal(np.asarray(Image.open(p)), np.asarray(src)[:, ::-1])


def test_the_gate_holds_a_mirror_until_it_follows_the_current_approval(tmp_path, monkeypatch):
    api = knightish(tmp_path)
    _brief(api)
    _fake_frames(api, monkeypatch)
    api.approvals.clock = iter(range(100, 200)).__next__
    api.approvals.approve("assembly", "E/walk", "person")
    assert "assembly SW/walk: mirror out of date (desk mirror SW walk)" in gate.open_items(api)
    api.mirror("SW", "walk")
    assert not [i for i in gate.open_items(api) if i.startswith("assembly SW")]
    assert not [i for i in gate.open_items(api) if i.startswith(("skeleton SW", "segment SW", "cels SW"))]
    api.approvals.unapprove("assembly", "E/walk")                # re-assembled and approved again: stale
    api.approvals.approve("assembly", "E/walk", "person")
    assert "assembly SW/walk: mirror out of date (desk mirror SW walk)" in gate.open_items(api)


def test_a_mirrored_view_does_not_shape_the_solve(tmp_path):
    api = knightish(tmp_path)
    _brief(api)
    a = api.solve()
    api.set_joint("SW", "head", 3.0, 60.0)                       # nonsense on the mirrored view
    b = api.solve()
    assert a["joints"] == b["joints"] and "SW" not in b["views"]
