import numpy as np

from studio.joints import find_joints, pose_ops


def mask(h, w, rects):
    m = np.zeros((h, w), bool)
    for x, y, rw, rh in rects:
        m[y:y + rh, x:x + rw] = True
    return m


def test_joint_is_where_child_touches_parent():
    # joints are in the plugin's pixel-edge coordinates: the middle of column 11 is 11.5
    body = mask(20, 20, [(5, 5, 6, 6)])            # x 5..10, y 5..10
    arm = mask(20, 20, [(11, 6, 4, 2)])            # touches the body's right edge on rows 6..7
    head = mask(20, 20, [(6, 1, 4, 4)])            # sits on top: rows 1..4, touching row 5
    j = find_joints({"Body": body, "Arm": arm, "Head": head}, {"Arm": "Body", "Head": "Body"})
    assert j["Arm"] == (11.5, 7.0)                 # the arm's column next to the body, rows 6-7
    assert j["Head"] == (8.0, 4.5)                 # the head's bottom row, columns 6-9
    assert j["Body"] == (8.0, 8.0)                 # a root bone sits at the centre of its own pixels


def test_overlapping_parts_and_missing_contact():
    body = mask(10, 10, [(2, 2, 4, 4)])
    pencil = mask(10, 10, [(4, 4, 3, 3)])          # overlaps the body
    far = mask(10, 10, [(9, 9, 1, 1)])             # touches nothing
    j = find_joints({"Body": body, "Pencil": pencil, "Far": far}, {"Pencil": "Body", "Far": "Body"})
    assert j["Pencil"] == (5.0, 5.0)               # the overlap's centre
    assert "Far" not in j                          # no contact, no joint (left for the agent or person)


def test_pose_ops_set_only_the_pivot():
    ops = pose_ops({0: {"Arm": (11.0, 6.5)}}, {"Arm": 4})
    assert ops == [{"do": "pas.pose.set", "args": {"layer": 4, "frame": 0, "pivotX": 11.0, "pivotY": 6.5}}]
