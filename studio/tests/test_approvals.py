import pytest

from studio.approvals import ApprovalStore
from studio.tests.test_api_stages import knightish


def test_judge_needs_evidence(tmp_path):
    s = ApprovalStore(tmp_path / "a.json")
    with pytest.raises(ValueError, match="cannot approve its own work"):
        s.approve("segment", "S", "agent")
    with pytest.raises(ValueError, match="evidence"):
        s.approve("assembly", "S/walk", "judge")
    with pytest.raises(ValueError, match="evidence"):
        s.approve("assembly", "S/walk", "judge", str(tmp_path / "missing.png"))
    crop = tmp_path / "crop.png"; crop.write_bytes(b"x")
    s.approve("assembly", "S/walk", "judge", str(crop))
    assert ApprovalStore(tmp_path / "a.json").approved("assembly", "S/walk")
    s.unapprove("assembly", "S/walk")
    assert not s.approved("assembly", "S/walk")


def test_progress_walks_the_stages(tmp_path):
    api = knightish(tmp_path)
    api.set_brief({**api.brief(), "directions": ["S"]})
    assert api.progress()["stage"] == "skeleton"
    api.approve("skeleton", "S", "person")
    assert api.progress()["stage"] == "segment"
    api.segment("S"); api.flush(); api.approve("segment", "S", "person")
    assert api.progress()["stage"] == "cels"
    api.build_cels("S"); api.approve("cels", "S", "person")
    assert api.progress()["stage"] == "assembly"
    api.assemble("S")
    api.approve("assembly", "S/walk", "person")
    p = api.progress()
    assert p["stage"] == "polish" and p["stages"]["assembly"] == {"items": 1, "approved": 1, "mode": "person"}
    api.segment("S"); api.flush()                                            # a re-split needs a new look
    assert api.progress()["stage"] == "segment"
