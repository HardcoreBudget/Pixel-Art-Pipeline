import json

import pytest

from studio.review import ReviewStore


def test_threads_lifecycle(tmp_path):
    p = tmp_path / "review.json"
    s = ReviewStore(p, clock=lambda: 100.0)
    a = s.new_thread("S", 0, [1, 2, 3, 4], "arm too thin", "person")
    b = s.new_thread("S", 2, [5, 5, 2, 2], "stray pixel", "person")
    assert (a["name"], b["name"]) == ("c001", "c002")
    s.reply("c001", "thickened by 1 px", "agent")
    s.set_state("c001", "fixed", "agent")
    assert [t["name"] for t in s.threads("open")] == ["c002"]
    assert s.get("c001")["comments"][-1]["author"] == "agent"
    v = s.version()
    s.set_state("c001", "accepted", "person")
    assert s.version() == v + 1
    again = ReviewStore(p)
    assert again.get("c001")["state"] == "accepted" and again.threads()[1]["rect"] == [5, 5, 2, 2]
    assert json.loads(p.read_text())["next"] == 3


def test_rejects_bad_state_and_unknown(tmp_path):
    s = ReviewStore(tmp_path / "r.json")
    s.new_thread("S", 0, [0, 0, 1, 1], "x", "person")
    with pytest.raises(ValueError):
        s.set_state("c001", "maybe", "person")
    with pytest.raises(KeyError):
        s.reply("c999", "x", "agent")
