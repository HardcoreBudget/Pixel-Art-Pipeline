import json

import numpy as np
import pytest
from PIL import Image

from studio import pose
from studio.tests.test_api_stages import knightish


def test_the_guide_draws_the_posed_bones_over_the_rest_outline():
    design = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    design.paste((90, 90, 110, 255), (10, 2, 14, 22))
    posed = {"a": (12.0, 4.0), "b": (20.0, 4.0)}
    big = np.asarray(pose.guide_image(design, posed, posed, {"a": None, "b": "a"}, zoom=8))
    assert tuple(big[4 * 8, 17 * 8][:3]) == pose.BONE[2]               # on the bone a->b, outside the figure
    assert tuple(big[20 * 8 + 3, 12 * 8 + 3][:3]) == (205, 205, 215)    # the rest figure, grey (off the grid lines)
    lay = np.asarray(pose.guide_layer((24, 24), posed, {"a": None, "b": "a"}))
    assert lay[..., 3].any() and lay.shape == (24, 24, 4)


def test_pose_checks_find_undrawn_strays_palette_and_size():
    design = np.zeros((20, 20, 4), np.uint8); design[2:18, 8:12] = (90, 90, 110, 255)
    drawn = design.copy(); drawn[2:18, 8:12] = 0; drawn[4:18, 9:13] = (90, 90, 110, 255)
    stray = drawn.copy(); stray[1, 1] = (90, 90, 110, 255)
    odd = drawn.copy(); odd[10, 10] = (255, 0, 0, 255)
    short = np.zeros_like(design); short[10:18, 9:13] = (90, 90, 110, 255)
    f = pose.checks([design, drawn, stray, odd, short], design, [True, True, True, True, True], [10, 10, 10, 10, 10])
    kinds = {(x["check"], x["frame"]) for x in f}
    assert ("undrawn", 0) in kinds and ("undrawn", 1) not in kinds
    assert ("strays", 2) in kinds and ("palette", 3) in kinds and ("size", 4) in kinds
    f = pose.checks([drawn, short], design, [True, True], [10, 4])        # the skeleton crouched: the height may change
    assert not any(x["check"] == "size" for x in f)


def test_the_pose_path_lays_out_frames_checks_them_and_skips_split_and_cels(tmp_path):
    api = knightish(tmp_path)
    b = api.brief(); b["size"] = 24; b["directions"] = ["S"]
    b["animations"] = [{"name": "walk", "template": "walk", "settings": {"frames": 4}, "fps": 8}]
    api.set_brief(b); api.solve()
    with pytest.raises(Exception, match="no animation 'hop'"):
        api.pose("S", "hop")
    res = api.pose("S", "walk")
    assert len(res["guides"]) == 4 and all(p.endswith(".png") for p in res["guides"])
    lay = next(c for c in api.bridge.calls if any(o.get("do") == "pas.tag.add" for o in c))
    assert sum(o.get("do") == "pas.frame.add" for o in lay) == 4
    assert {"do": "pas.layer.properties", "args": {"layer": res["art_layer"] + 1, "visible": False}} in lay
    assert {"stage", "stages"} <= set(api.progress()) and api.progress()["stages"]["segment"]["items"] == 0
    from studio import gate
    items = gate.open_items(api)
    assert not any(i.startswith(("segment", "cels")) for i in items)
    out = api.assemble("S", "walk")
    assert "lay the frames out first" in out["error"]                  # the fake document has no walk tag
