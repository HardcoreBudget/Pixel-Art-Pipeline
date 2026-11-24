import numpy as np

from studio import fills as fl


def test_a_piece_grows_only_under_the_pieces_above_it_in_its_nearest_colour():
    thigh = np.zeros((12, 12, 4), np.uint8); thigh[6:12, 3:9] = (10, 20, 30, 255); thigh[6, 3:9] = (90, 90, 90, 255)
    torso = np.zeros((12, 12, 4), np.uint8); torso[0:8, 0:12] = (200, 0, 0, 255)       # covers the thigh's top
    out = fl.extend_under({"thigh": thigh, "torso": torso}, ["thigh", "torso"], by=3)
    t = out["thigh"]
    assert tuple(t[5, 5]) == (90, 90, 90, 255) and tuple(t[3, 5]) == (90, 90, 90, 255)  # up under the torso, top row's colour
    assert t[2, 5, 3] == 0                                                              # by=3 stops it
    assert t[8:12, 9:12, 3].sum() == 0                                                  # nothing grows where nothing covers
    assert (out["torso"] == torso).all()                                                # the top piece has nothing above it
    comp = fl.composite(out, ["thigh", "torso"]); base = fl.composite({"thigh": thigh, "torso": torso}, ["thigh", "torso"])
    assert (comp == base).all()                                                         # the picture does not change


def test_a_piece_grows_only_under_the_pieces_it_hinges_with():
    speck = np.zeros((12, 12, 4), np.uint8); speck[6, 6] = (5, 5, 5, 255)
    leg = np.zeros((12, 12, 4), np.uint8); leg[0:12, 0:12] = (90, 90, 90, 255); leg[6, 6] = 0
    out = fl.extend_under({"item_l": speck, "shin_r": leg}, ["item_l", "shin_r"], by=3, covers={"item_l": {"forearm_l"}})
    assert out["item_l"][..., 3].sum() == 255                                # the far item's speck stays a speck


def test_any_cover_gets_a_shallow_fill_and_hinges_the_full_depth():
    arm = np.zeros((20, 20, 4), np.uint8); arm[0:20, 0:6] = (9, 9, 9, 255)
    torso = np.zeros((20, 20, 4), np.uint8); torso[0:20, 6:20] = (200, 0, 0, 255)
    out = fl.extend_under({"forearm_l": arm, "torso": torso}, ["forearm_l", "torso"], by=6,
                          covers={"forearm_l": {"upper_arm_l"}}, by_any=2)
    row = out["forearm_l"][10, :, 3] > 0
    assert row[:8].all() and not row[8:].any()                               # two rings under a cover it does not hinge with
    out = fl.extend_under({"thigh_l": arm, "torso": torso}, ["thigh_l", "torso"], by=6, covers={"thigh_l": {"torso"}}, by_any=2)
    assert (out["thigh_l"][10, :, 3] > 0)[:12].all()                         # six under its hinge
