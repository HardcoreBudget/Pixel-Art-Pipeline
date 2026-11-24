import math

import numpy as np

from studio import motion as mo
from studio.skeleton import TEMPLATES

REST = {j: tuple(np.multiply(p, 60)) for j, p in TEMPLATES["biped"]["rest"].items()}
PAR = TEMPLATES["biped"]["parents"]


def test_fk_rest_is_rest_and_bones_keep_their_length():
    out = mo.fk(REST, PAR, {})
    assert np.allclose(out["foot_l"], REST["foot_l"])
    out = mo.fk(REST, PAR, {"hip_l": (30, 0), "knee_l": (-40, 0)})
    for j, p in PAR.items():
        if p:
            assert math.isclose(np.linalg.norm(np.subtract(out[j], out[p])), np.linalg.norm(np.subtract(REST[j], REST[p])), rel_tol=1e-9)


def test_positive_pitch_swings_the_leg_forward_and_roll_to_the_left():
    fwd = mo.fk(REST, PAR, {"hip_l": (30, 0)})
    assert fwd["foot_l"][2] > REST["foot_l"][2] + 5 and math.isclose(fwd["foot_r"][2], REST["foot_r"][2])
    side = mo.fk(REST, PAR, {"shoulder_l": (0, 30)})
    assert side["hand_l"][0] > REST["hand_l"][0] + 3


def test_walk_alternates_legs_and_bobs():
    spec = {"name": "walk", "template": "walk", "settings": {"frames": 8}, "fps": 10}
    fr = mo.motion_frames(spec, REST, PAR)
    assert len(fr) == 8
    zl = [f["foot_l"][2] for f in fr]; zr = [f["foot_r"][2] for f in fr]
    assert max(zl) > REST["foot_l"][2] + 5 and min(zl) < REST["foot_l"][2] - 5
    assert np.argmax(zl) != np.argmax(zr)                                   # opposite legs lead
    ys = [f["pelvis"][1] for f in fr]
    assert max(ys) - min(ys) > 0.5                                           # the body bobs


def test_keyframes_and_prompt():
    spec = {"name": "wave", "keyframes": [{"rots": {"shoulder_r": (0, -90)}, "root": [0, 0, 0]}], "fps": 8}
    assert mo.motion_frames(spec, REST, PAR)[0]["hand_r"][1] < REST["hand_r"][1] - 10   # the arm goes up
    assert mo.parse_prompt("a slow walk cycle")["template"] == "walk"
    assert mo.parse_prompt("jump spin kick") is None                         # not a template: the agent writes keyframes


def test_a_walk_keeps_the_lowest_foot_on_the_ground_and_drops_the_body_when_the_legs_spread():
    spec = {"name": "walk", "template": "walk", "settings": {"frames": 8}, "fps": 10}
    fr = mo.motion_frames(spec, REST, PAR)
    ground = max(REST["foot_l"][1], REST["foot_r"][1])
    for f in fr:
        assert math.isclose(max(f["foot_l"][1], f["foot_r"][1]), ground, abs_tol=1e-9)
    assert fr[2]["pelvis"][1] > fr[0]["pelvis"][1] + 0.5                     # legs spread (frame 2): the body is lower
    run = mo.motion_frames({"name": "run", "template": "run", "settings": {"frames": 6}, "fps": 12}, REST, PAR)
    assert any(max(f["foot_l"][1], f["foot_r"][1]) < ground - 0.5 for f in run)   # a run leaves the ground


def test_an_idle_breath_lifts_the_upper_body_and_never_the_feet():
    fr = mo.motion_frames({"name": "idle", "template": "idle", "settings": {"frames": 8, "breath": 2}, "fps": 8}, REST, PAR)
    assert all(math.isclose(f["foot_l"][1], REST["foot_l"][1], abs_tol=1e-9) for f in fr)
    assert min(f["head"][1] for f in fr) < REST["head"][1] - 1.5


def test_quadruped_walk_keeps_a_paw_down_and_steps_each_leg_a_quarter_apart():
    from studio import bodies
    q = bodies.get("quadruped")
    frames = mo.motion_frames({"name": "walk", "template": "walk"}, q.rest, q.parents, body=q)
    assert len(frames) == 8
    ground = max(q.rest[f][1] for f in q.feet)
    for f in frames:
        assert abs(max(f[p][1] for p in q.feet) - ground) < 1e-9
    reach = {p: max(range(8), key=lambda i: frames[i][p][2] - q.rest[p][2]) for p in ("hpaw_l", "fpaw_l", "hpaw_r", "fpaw_r")}
    first = reach["hpaw_l"]
    assert [reach[p] for p in ("fpaw_l", "hpaw_r", "fpaw_r")] == [(first + 2) % 8, (first + 4) % 8, (first + 6) % 8]


def test_a_body_offers_only_its_own_motions():
    import pytest
    from studio import bodies
    q = bodies.get("quadruped")
    with pytest.raises(ValueError, match="has: walk, run, idle"):
        mo.motion_frames({"name": "x", "template": "wave"}, q.rest, q.parents, body=q)
    run = mo.motion_frames({"name": "run", "template": "run"}, q.rest, q.parents, body=q)
    assert len(run) == 6 and abs(run[0]["hpaw_l"][2] - run[0]["hpaw_r"][2]) < 1e-9     # hind legs together


def test_wings_beat_together_mirrored_and_the_flyer_leaves_the_ground():
    from studio import bodies
    w = bodies.get("winged")
    frames = mo.motion_frames({"name": "fly", "template": "fly"}, w.rest, w.parents, body=w)
    lt = [f["wtip_l"][1] for f in frames]; rt = [f["wtip_r"][1] for f in frames]
    assert max(lt) - min(lt) > 0.2
    assert all(abs(a - b) < 1e-9 for a, b in zip(lt, rt))
    assert all(abs(f["wtip_l"][0] + f["wtip_r"][0]) < 1e-9 for f in frames)
    up = frames[2]["wtip_l"][1] < w.rest["wtip_l"][1]          # a quarter cycle in: wings raised
    assert up
    assert all(f["foot_l"][2] < w.rest["foot_l"][2] for f in frames)   # legs tucked back
    walk = mo.motion_frames({"name": "walk", "template": "walk"}, w.rest, w.parents, body=w)
    assert abs(max(max(f[p][1] for p in w.feet) for f in walk) - max(w.rest[p][1] for p in w.feet)) < 1e-9
