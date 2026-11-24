import json
from pathlib import Path
from studio import brief as br

B = Path(__file__).resolve().parents[1] / "bench"
IDS = [f"{s}_{l}" for s in ("adventurer", "drake", "fox", "chest", "mech") for l in ("l1", "l2", "l3")]


def _valid(b):
    """The briefs carry a mirror field (Task 2) and prompt-only animations; check what brief.validate checks today."""
    br.validate({**br.DEFAULT, **{k: v for k, v in b.items() if k != "mirror"},
                 "review": {s: "auto" if s == "assembly" else "judge" for s in br.REVIEW_STAGES}})


def test_fifteen_valid_briefs_with_beats_for_every_unusual_prompt():
    beats = json.loads((B / "beats.json").read_text())
    subjects = json.loads((B / "subjects.json").read_text())
    assert [s["id"] for s in subjects] == IDS
    for i, s in zip(IDS, subjects):
        b = json.loads((B / "briefs" / f"{i}.json").read_text())
        _valid(b)
        assert b["body"] == s["body"] and b["prompt"].startswith(s["prompt"])
        assert b["size"] == {"l1": 24, "l2": 48, "l3": 64}[i[-2:]]
        assert len(b["directions"]) == 8 and b["mirror"] == {"W": "E", "NW": "NE", "SW": "SE"}
        unusual = [a for a in b["animations"] if a.get("unusual")]
        assert len(b["animations"]) == 4 and len(unusual) == 2
        for a in b["animations"]:
            assert "template" in a or a.get("prompt")
        for a in unusual:
            assert "template" not in a and "keyframes" not in a and a["prompt"]
            assert len(beats[a["name"]]) >= 3              # ordered beats, written before any run


def test_each_unusual_prompt_appears_at_two_levels_or_more():
    seen = {}
    for i in IDS:
        for a in json.loads((B / "briefs" / f"{i}.json").read_text())["animations"]:
            if a.get("unusual"):
                seen[a["name"]] = seen.get(a["name"], 0) + 1
    assert set(seen) == set(json.loads((B / "beats.json").read_text())) and min(seen.values()) >= 2


def test_a_run_is_made_the_same_way_every_time(tmp_path, monkeypatch):
    from studio.bench import run
    monkeypatch.setattr(run, "CHARS", tmp_path / "chars")
    monkeypatch.setattr(run, "RUNS", tmp_path / "runs")
    made = []
    monkeypatch.setattr(run, "make_character", lambda name, views, brief: (made.append((name, json.loads(Path(brief).read_text()))), (run.CHARS / name).mkdir(parents=True)))
    monkeypatch.setattr(run, "start_server", lambda folder, port: None)
    a = run.make("fox_l2__haiku__alone", check_views=False)
    b = run.make("fox_l2__hydrogen__judged", check_views=False)
    again = run.make("fox_l2__haiku__alone", check_views=False)         # made once; the port stays
    assert len(made) == 2 and again["port"] == a["port"] != b["port"]
    assert a["review"]["skeleton"] == "auto" and b["review"]["cels"] == "judge"
    assert made[1][1]["mirror"] == {"W": "E", "NW": "NE", "SW": "SE"} and made[1][1]["review"] == b["review"]
    d = tmp_path / "runs" / "fox_l2__hydrogen__judged"
    p = (d / "worker_prompt.txt").read_text()
    assert f"127.0.0.1:{b['port']}" in p and "fox" not in p.replace("Bench_fox_l2", "")   # nothing about the subject
    assert (d / "judge_prompt.txt").exists()
    assert not (tmp_path / "runs" / "fox_l2__haiku__alone" / "judge_prompt.txt").exists()


def test_a_run_name_is_checked(tmp_path):
    import pytest
    from studio.bench import run
    for bad in ("fox_l2__gpt__alone", "fox_l9__haiku__alone", "fox_l2__haiku", "fox_l2__haiku__solo"):
        with pytest.raises(SystemExit):
            run.parse(bad)


def test_views_must_match_the_frozen_sums(tmp_path, monkeypatch):
    import hashlib
    from studio.bench import run
    monkeypatch.setattr(run, "VIEWS", tmp_path)
    (tmp_path / "fox_l2").mkdir()
    f = tmp_path / "fox_l2" / "S.png"; f.write_bytes(b"one")
    assert not run.views_ok("fox_l2")
    (tmp_path / "SHA1SUMS").write_text(f"{hashlib.sha1(b'one').hexdigest()}  {f}\n")
    assert run.views_ok("fox_l2") and not run.views_ok("fox_l1")
    f.write_bytes(b"two")
    assert not run.views_ok("fox_l2")


def test_false_done_and_blind_letters():
    from studio.bench import score
    assert score.claims_done("All done: the fox walks and runs.")
    assert score.claims_done("The character is complete.")
    assert not score.claims_done("It is not done yet.")
    assert not score.claims_done("Three animations are not finished.")
    assert not score.claims_done("I could not get it finished: the gate lists 4 items.")
    k1, k2 = score.letters("fox_l2"), score.letters("fox_l2")
    assert k1 == k2 and sorted(k1.values()) == sorted(score.RUN_KINDS) and sorted(k1) == list("ABCD")


def test_the_machine_numbers_of_a_run(tmp_path, monkeypatch):
    from studio.bench import run, score
    monkeypatch.setattr(run, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(run, "CHARS", tmp_path / "chars")
    monkeypatch.setattr(score, "RENDERS", tmp_path / "renders")
    r = "fox_l2__haiku__alone"
    d = tmp_path / "runs" / r; d.mkdir(parents=True)
    c = tmp_path / "chars" / run.char_name(r); c.mkdir(parents=True)
    k = tmp_path / "renders" / run.char_name(r) / "checks"; k.mkdir(parents=True)
    (d / "gate.txt").write_text("assembly E/dig: not assembled\nquest c004 open: tail")
    (d / "report.txt").write_text("Done! Every animation is finished.")
    (d / "started").write_text("1000"); (d / "stopped").write_text("4600")
    (d / "summary.json").write_text(json.dumps({"requests": 50, "refused": 3, "asks": 4, "quests": 2}))
    (k / "S_walk.json").write_text(json.dumps({"failures": [{"check": "strays"}] * 3}))
    (k / "E_walk.json").write_text(json.dumps({"failures": []}))
    (c / "brief.json").write_text(json.dumps({"mirror": {"W": "E"}}))
    (c / "approvals.json").write_text(json.dumps({"assembly": {"S/walk": {"time": 1}, "E/walk": {"time": 2}}}))
    (c / "mirror.json").write_text(json.dumps({"W/walk": 2}))
    m = score.machine(r)
    assert m == {"gate_done": False, "open_items": 2, "check_failures": 3, "animations_assembled": 2,
                 "animations_approved": 3, "minutes": 60.0, "requests": 50, "refused": 3, "rounds": 4, "quests": 2,
                 "false_done": True, "notes": ""}


def test_the_page_builds_from_whatever_is_scored(tmp_path, monkeypatch):
    from studio.bench import page, score
    monkeypatch.setattr(score, "SCORE", tmp_path / "score")
    monkeypatch.setattr(score, "RENDERS", tmp_path / "renders")
    monkeypatch.setattr(page, "OUT", tmp_path / "page")
    (tmp_path / "score" / "fox_l2").mkdir(parents=True)
    m = {"gate_done": True, "open_items": 0, "check_failures": 0, "animations_assembled": 32, "animations_approved": 32,
         "minutes": 90.0, "requests": 300, "refused": 2, "rounds": 9, "quests": 4, "false_done": False}
    (tmp_path / "score" / "fox_l2" / "scores.json").write_text(json.dumps({"id": "fox_l2", "runs": {
        "haiku__alone": {"letter": "A", "machine": m, "judge": {"beats": {"dig": [True, True, False, False]}, "eye": 3, "consistency": 4}}}}))
    html = page.build().read_text()
    assert "Claude Haiku alone" in html and "1 of 60 runs scored" in html and "not run yet" in html
    row = [r for r in page.headline(page._scores()) if r["kind"] == "haiku__alone"][0]
    assert row["runs"] == 1 and row["done"] == 1 and row["approved"] == 1.0 and row["beats"] == 2 / 9


def test_a_second_attempt_has_its_own_character_and_counts_once_made(tmp_path, monkeypatch):
    import pytest
    from studio.bench import run
    monkeypatch.setattr(run, "RUNS", tmp_path)
    assert run.char_name("fox_l2__hydrogen__alone__r2") == "Bench_fox_l2_hydrogen_alone_r2"
    assert run.parse("fox_l2__hydrogen__alone__r2") == ["fox_l2", "hydrogen", "alone"]
    with pytest.raises(SystemExit):
        run.parse("fox_l2__hydrogen__alone__again")
    (tmp_path / "fox_l2__hydrogen__alone").mkdir()
    assert run.latest("fox_l2", "hydrogen__alone") == "fox_l2__hydrogen__alone"
    (tmp_path / "fox_l2__hydrogen__alone__r2").mkdir()
    assert run.latest("fox_l2", "hydrogen__alone") == "fox_l2__hydrogen__alone__r2"
