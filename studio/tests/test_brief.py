import json

import pytest

from studio import brief as br


def test_defaults_merge_and_old_motion_json_is_one_animation(tmp_path):
    (tmp_path / "motion.json").write_text(json.dumps({"name": "sneak", "template": "walk", "settings": {"stride": 10}, "fps": 8}))
    b = br.load(tmp_path)
    assert b["size"] == 64 and b["animations"] == [{"name": "sneak", "template": "walk", "settings": {"stride": 10}, "fps": 8}]
    assert br.path_for(24) == "pose-drawing" and br.path_for(48) == "cels"


def test_validate_names_the_field(tmp_path):
    b = br.load(tmp_path)
    with pytest.raises(ValueError, match="review.skeleton"):
        br.save(tmp_path, {**b, "review": {**b["review"], "skeleton": "robot"}})
    with pytest.raises(ValueError, match="animations"):
        br.save(tmp_path, {**b, "animations": b["animations"] * 2})
    with pytest.raises(ValueError, match="directions"):
        br.save(tmp_path, {**b, "directions": ["S", "UP"]})
    with pytest.raises(ValueError, match="size"):
        br.save(tmp_path, {**b, "size": 8})
    br.save(tmp_path, {**b, "size": 48})
    assert br.load(tmp_path)["size"] == 48
