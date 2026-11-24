"""Runs only when the PAS-Studio editor is open with the bridge (STUDIO_LIVE=1)."""
import os

import pytest

from studio.bridge_client import BridgeClient

pytestmark = pytest.mark.skipif(os.environ.get("STUDIO_LIVE") != "1", reason="needs the PAS-Studio editor")
PAS = "Assets/Characters/Mira/Mira.pas"


def test_live_read_and_refusal():
    c = BridgeClient()
    assert c.health()["ok"] is True
    res = c.ops([{"open": PAS}, {"query": "pas.read.document"}])
    assert res["exit"] == 0 and res["ops"][1]["data"]["layers"]
    refused = c.ops([{"open": PAS}, {"do": "pas.marks.box", "args": {"frame": 999, "name": "x", "kind": "Custom",
                                                                     "x": 0, "y": 0, "width": 1, "height": 1}}])
    assert refused["exit"] == 1 and refused["ops"][1]["ok"] is False
