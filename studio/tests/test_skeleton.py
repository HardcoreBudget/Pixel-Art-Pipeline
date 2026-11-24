import math

import numpy as np

from studio import skeleton as sk


def figure(direction, scale=60.0, offset=(64.0, 20.0), jitter=None):
    """Project the biped template into a view, as a perfect artist would place the joints."""
    t = sk.TEMPLATES["biped"]["rest"]
    out = {}
    for j, p in t.items():
        u, v = sk.project(p, sk.YAW[direction])
        out[j] = (offset[0] + u * scale, offset[1] + v * scale)
    if jitter:
        j, du = jitter
        out[j] = (out[j][0] + du, out[j][1])
    return out


def test_project_matches_the_view_convention():
    assert sk.project((1, 0.5, 0), 0) == (1, 0.5)                        # S: the character's left shows on screen right
    u, v = sk.project((0, 0.5, 1), 90)                                   # E: forward points screen right
    assert math.isclose(u, 1, abs_tol=1e-9) and v == 0.5
    u, _ = sk.project((1, 0, 0), 180)                                    # N: left shows on screen left
    assert math.isclose(u, -1, abs_tol=1e-9)


def test_solve_recovers_the_template_from_views_with_their_own_offset_and_scale():
    views = {"S": figure("S"), "E": figure("E", scale=57, offset=(40, 25)), "NW": figure("NW", scale=62, offset=(70, 18))}
    res = sk.solve(views)
    assert res["flagged"] == [] and res["depth_unknown"] == []
    rest = sk.TEMPLATES["biped"]["rest"]
    ref = res["views"]["S"]["scale"]
    for j in ("hand_l", "foot_r", "head"):
        want = np.subtract(rest[j], rest["pelvis"]) * 60.0 / ref * res["views"]["S"]["scale"]
        assert np.allclose(res["joints"][j], want, atol=0.6), j


def test_a_misplaced_joint_is_flagged_in_its_view():
    views = {"S": figure("S"), "E": figure("E"), "SW": figure("SW", jitter=("elbow_r", 6.0))}
    res = sk.solve(views)
    assert any(d == "SW" and j == "elbow_r" and px > 1.5 for d, j, px in res["flagged"])


def test_front_and_back_alone_cannot_see_depth():
    res = sk.solve({"S": figure("S"), "N": figure("N")})
    assert "hand_l" in res["depth_unknown"]


def test_draft_view_places_head_above_pelvis_above_feet():
    alpha = np.zeros((128, 128), bool)
    alpha[20:80, 50:78] = True                                           # a 60 px tall, 28 px wide figure
    d = sk.draft_view(alpha, "S")
    assert 20 <= d["head"][1] < d["neck"][1] < d["pelvis"][1] < d["knee_l"][1] < d["foot_l"][1] <= 80
    assert d["hand_l"][0] > d["hand_r"][0]                               # S view: the left hand is on screen right
    assert sk.draft_view(alpha, "N")["hand_l"][0] < sk.draft_view(alpha, "N")["hand_r"][0]


def test_draft_all_measures_the_figure_width_once_for_every_view():
    # A bulky figure: 26 px across the chest, 18 px at the waist, and a sword touching the chest (as a held
    # sword touches a pauldron), so the chest row cannot be trusted; the waist can.
    def view(chest, waist):
        a = np.zeros((128, 128), bool)
        a[20:50, 64 - chest // 2:64 + chest // 2] = True
        a[50:80, 64 - waist // 2:64 + waist // 2] = True
        a[10:70, 64 + chest // 2:64 + chest // 2 + 3] = True              # the sword, touching the chest
        return a
    alphas = {"S": view(26, 18), "N": view(26, 18), "E": view(14, 12), "W": view(14, 12)}
    assert 1.4 <= sk.body_width_factor(alphas["S"]) <= 1.6              # waist half 9 over the template's 0.10 x 60
    d = sk.draft_all(alphas)
    shoulder_half = (d["S"]["shoulder_l"][0] - d["S"]["shoulder_r"][0]) / 2
    assert 12 <= shoulder_half <= 14.5                                   # not the template's 0.15 x 60 = 9
    assert abs(d["N"]["shoulder_l"][0] - d["N"]["shoulder_r"][0]) == abs(d["S"]["shoulder_l"][0] - d["S"]["shoulder_r"][0])
    assert sk.solve(d)["flagged"] == []                                  # one widened template: the views still agree
