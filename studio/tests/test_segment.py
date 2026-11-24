import numpy as np

from studio import segment as sg


def test_pixels_go_to_the_nearest_bone_and_snap_to_colour_edges():
    # A vertical torso (blue) with an arm (red) sticking out to the right; the shoulder joint sits 5 px inside
    # the red, so pure geometry puts 22 red pixels into the torso, and the boundary moves one pixel per pass.
    # Colour snapping, run until nothing changes, must hand them all back.
    rgba = np.zeros((40, 40, 4), np.uint8)
    rgba[5:35, 10:20] = (40, 60, 200, 255)               # torso
    rgba[14:18, 20:34] = (200, 40, 40, 255)               # arm
    joints = {"pelvis": (15, 33), "chest": (15, 15), "neck": (15, 6), "head": (15, 3),
              "shoulder_l": (24, 16), "elbow_l": (27, 16), "hand_l": (33, 16)}
    lab = sg.label_map(rgba, joints, height=40)
    names = list(sg.PARTS)
    torso, upper, fore = names.index("torso"), names.index("upper_arm_l"), names.index("forearm_l")
    arm = lab[14:18, 20:34]
    assert set(np.unique(arm)) <= {upper, fore}            # every red pixel is arm
    assert (lab[20:34, 10:20] == torso).all()               # the lower torso stays torso
    assert (lab[0:5] == -1).all()                           # transparent stays unlabelled


def test_fragments_join_the_part_they_touch():
    lab = np.full((10, 10), -1, np.int16)
    lab[2:8, 2:5] = 0
    lab[2:8, 5:8] = 1
    lab[3, 6] = 0                                            # a lone speck of part 0 inside part 1
    out = sg.adopt_fragments(lab)
    assert out[3, 6] == 1 and (out[2:8, 2:5] == 0).all()


def test_part_masks_cover_every_opaque_pixel_once():
    lab = np.array([[-1, 0, 1], [2, 2, -1]], np.int16)
    masks = sg.part_masks(lab)
    total = sum(m.astype(int) for m in masks.values())
    assert (total == (lab >= 0)).all()


def bulky(item=True):
    """A chibi knight: a big round helmet, a wide breastplate right under the neck, legs, and a sword standing
    apart beside the left hand (screen right in the S view)."""
    rgba = np.zeros((64, 64, 4), np.uint8)
    yy, xx = np.mgrid[0:64, 0:64]
    rgba[(xx - 32) ** 2 + (yy - 14) ** 2 <= 81] = (120, 120, 140, 255)       # helmet, radius 9, centre row 14
    rgba[23:40, 20:44] = (100, 100, 120, 255)                                 # breastplate from row 23
    rgba[40:60, 24:31] = (70, 70, 90, 255); rgba[40:60, 33:40] = (70, 70, 90, 255)   # legs
    if item:
        rgba[8:44, 48:51] = (220, 220, 230, 255)                              # sword blade, apart from the body
        rgba[40:42, 44:48] = (90, 70, 40, 255)                                # its grip, touching the chest edge
    joints = {"head": (32, 14), "neck": (32, 23), "chest": (32, 28), "pelvis": (32, 39),
              "shoulder_l": (40, 25), "elbow_l": (42, 33), "hand_l": (45, 41),
              "shoulder_r": (24, 25), "elbow_r": (22, 33), "hand_r": (19, 41),
              "hip_l": (36, 41), "knee_l": (36, 50), "foot_l": (36, 59),
              "hip_r": (28, 41), "knee_r": (28, 50), "foot_r": (28, 59)}
    return rgba, joints


def test_the_head_stops_at_the_neck():
    # A helmet so big it comes down past the neck joint (row 23) over the breastplate, as the knight's does:
    # by distance alone its lower rim and the chest beside it would be head.
    rgba, joints = bulky(item=False)
    yy, xx = np.mgrid[0:64, 0:64]
    rgba[(xx - 32) ** 2 + (yy - 13) ** 2 <= 196] = (120, 120, 140, 255)      # radius 14: down to row 27
    lab = sg.label_map(rgba, joints, height=52)
    names = list(sg.PARTS)
    assert not (lab[25:] == names.index("head")).any()                       # nothing more than 1 px under the neck
    assert lab[10, 32] == names.index("head")


def test_pixels_far_from_every_bone_are_the_held_item_of_the_nearer_hand():
    rgba, joints = bulky()
    lab = sg.label_map(rgba, joints, height=52)
    names = list(sg.PARTS)
    blade = lab[8:30, 48:51]
    assert (blade == names.index("item_l")).all()                            # the left hand's sword, whole
    assert not (lab == names.index("item_r")).any()


def test_side_views_give_ties_to_the_near_side_and_far_limbs_a_darkened_copy():
    assert sg.far_side(90) == "l" and sg.far_side(-90) == "r" and sg.far_side(0) is None and sg.far_side(180) is None
    rgba = np.zeros((40, 20, 4), np.uint8)
    rgba[4:36, 8:12] = (100, 200, 50, 255)                                   # one leg: both legs stacked in a side view
    j = {"hip_l": (10, 4), "knee_l": (10, 20), "foot_l": (10, 36), "hip_r": (10, 4), "knee_r": (10, 20), "foot_r": (10, 36)}
    names = list(sg.PARTS)
    lab = sg.label_map(rgba, j, height=40, bias=sg.side_bias(90))
    got = {names[k] for k in np.unique(lab) if k >= 0}
    assert got <= {"thigh_r", "shin_r"} and got                              # E view: the character's right is near
    out = sg.standins(rgba, lab, 90)
    assert set(out) == {"thigh_l", "shin_l"}
    a = out["shin_l"]
    shin_r = lab == names.index("shin_r")
    assert (a[..., 3] > 0).sum() == shin_r.sum() and tuple(a[shin_r][0][:3]) == (72, 144, 36)
