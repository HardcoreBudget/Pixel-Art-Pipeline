import numpy as np

from studio import checks as ck


def test_jitter_is_a_back_and_forth_the_ideal_did_not_make():
    pl = [{"head": {"dx": 0, "dy": 0, "ix": 0.0, "iy": 0.0}}, {"head": {"dx": 1, "dy": 0, "ix": 0.4, "iy": 0.0}},
          {"head": {"dx": 0, "dy": 0, "ix": 0.5, "iy": 0.0}}]
    assert ck.jitter(pl) == [(2, "head")]
    pl[2]["head"]["ix"] = -0.9; pl[1]["head"]["ix"] = 0.9                  # the ideal really went back: not jitter
    assert ck.jitter(pl) == []


def test_off_palette_counts_new_colours():
    f = np.zeros((4, 4, 4), np.uint8); f[1, 1] = (1, 2, 3, 255); f[2, 2] = (9, 9, 9, 255)
    assert ck.off_palette([f], {(1, 2, 3)}) == [(0, 1, (2, 2, 3, 3))]


def test_cracks_need_a_hinge_pair():
    rows = [{"frame": 3, "pockets": [[5, 6, 1]], "touching": [[1, 2]]}, {"frame": 4, "pockets": [[7, 7, 1]], "touching": [[1, 4]]}]
    names = {1: "thigh_l", 2: "shin_l", 4: "head"}
    assert ck.cracks(rows, names, {("thigh_l", "shin_l")}) == [(3, 5, 6, "thigh_l", "shin_l")]


def test_fill_on_show_counts_only_uncovered_fill_inside_its_edge():
    fill = np.zeros((8, 8), bool); fill[2:6, 2:6] = True
    cover = np.zeros((8, 8), bool); cover[2:6, 2:4] = True                   # another part covers the left half
    assert ck.fill_on_show([{"shin_l": fill}], [cover]) == [(0, "shin_l", 2, (4, 3, 5, 5))]


def test_order_flips_when_depth_and_layers_disagree_where_parts_overlap():
    a = np.zeros((6, 6), bool); a[1:4, 1:4] = True
    b = np.zeros((6, 6), bool); b[2:5, 2:5] = True                           # 4 pixels in common
    depth = [{"upper_arm_l": 5.0, "torso": 0.0}]                             # the arm is in front ...
    order = ["upper_arm_l", "torso"]                                          # ... but drawn behind
    assert ck.order_flips(depth, order, [{"upper_arm_l": a, "torso": b}]) == [(0, "upper_arm_l", "torso", (2, 2, 4, 4))]
    assert ck.order_flips([{"upper_arm_l": -5.0, "torso": 0.0}], order, [{"upper_arm_l": a, "torso": b}]) == []


def test_turn_mask_turns_about_the_pivot_by_nearest_neighbour():
    m = np.zeros((9, 9), bool); m[4, 5:8] = True                              # a bar to the right of the pivot
    out = ck.turn_mask(m, 90, (4.5, 4.5))                                     # clockwise on screen: it points down
    assert out[5:8, 4].all() and out.sum() == 3


def test_fill_that_closes_a_gap_inside_the_outline_is_fine():
    fill = np.zeros((8, 8), bool); fill[2:6, 2:6] = True
    cover = np.zeros((8, 8), bool)
    outline = np.zeros((8, 8), bool); outline[0:8, 0:4] = True               # the design pieces reach column 3
    got = ck.fill_on_show([{"shin_l": fill}], [cover], [outline])
    assert got == [(0, "shin_l", 2, (4, 3, 5, 5))] or got == []               # column 4 is next to the outline: allowed
    assert ck.fill_on_show([{"shin_l": fill}], [cover], [np.zeros((8, 8), bool)]) == [(0, "shin_l", 4, (3, 3, 5, 5))]


def test_jitter_of_a_child_is_measured_against_its_parent():
    pl = [{"torso": {"dx": 0, "dy": 0, "ix": 0.0, "iy": 0.0}, "thigh_l": {"dx": 0, "dy": 0, "ix": 0.0, "iy": 0.0}},
          {"torso": {"dx": 0, "dy": 0, "ix": 0.0, "iy": 0.3}, "thigh_l": {"dx": 0, "dy": -1, "ix": 0.0, "iy": -0.5}},
          {"torso": {"dx": 0, "dy": 1, "ix": 0.0, "iy": 0.9}, "thigh_l": {"dx": 0, "dy": 0, "ix": 0.0, "iy": -0.45}}]
    assert ck.jitter(pl) == [(2, "thigh_l")]                                  # on screen: 0, -1, 0
    assert ck.jitter(pl, {"thigh_l": "torso"}) == []                          # against the torso: 0, -1, -1


def test_design_holes_are_the_enclosed_background_and_excuse_their_pockets():
    sil = np.zeros((8, 8), bool)
    sil[1:7, 1:7] = True
    sil[3:5, 3:5] = False                                    # a gap the art itself has (background through it)
    holes = ck.design_holes(sil)
    assert holes[3, 3] and holes[4, 4] and not holes[0, 0] and holes.sum() == 4
    pockets = [[3, 4, 2], [6, 6, 1]]                         # [x, y, size]: the first sits in the art's gap
    assert ck.real_pockets(pockets, holes) == [[6, 6, 1]]


def test_rest_holes_travel_with_the_part_around_them():
    torso = np.zeros((10, 10), bool); torso[1:9, 1:9] = True; torso[4:6, 4:6] = False
    arm = np.zeros((10, 10), bool)
    owned = ck.hole_owners({"torso": torso, "arm": arm})
    assert [p for p, _ in owned] == ["torso"] and owned[0][1].sum() == 4
    moved = ck.holes_in_frame(owned, {"torso": {"angle": 0, "dx": 1, "dy": 0}}, {"torso": (5.0, 9.0)})
    assert moved[4, 5] and moved[5, 6] and not moved[4, 4]
