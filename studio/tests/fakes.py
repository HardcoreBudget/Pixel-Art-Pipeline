"""A stand-in for the studio bridge: answers the queries the platform uses, records every op list."""
import struct
import zlib
from pathlib import Path

DOC = {"width": 32, "height": 32, "revision": 7, "frames": [{"index": 0}, {"index": 1}],
       "layers": [{"index": 0, "name": "body", "parent": -1, "group": False, "visible": True},
                  {"index": 1, "name": "arm", "parent": -1, "group": False, "visible": True}]}
POSES = {"poses": [{"layer": 1, "frame": 0, "x": 0, "y": 0, "angle": 10, "pivot": [12, 14],
                    "effective": {"x": 1, "y": 0, "angle": 10}}], "revision": 7}


def png1x1(path):
    raw = b"\x00\xff\x00\x00\xff"
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class FakeBridge:
    def __init__(self):
        self.calls = []

    def health(self):
        return {"ok": True}

    def ops(self, ops):
        self.calls.append(ops)
        out = []
        for op in ops:
            if "query" in op:
                q, a = op["query"], op.get("args", {})
                if q == "pas.read.document":
                    out.append({"ok": True, "message": "", "data": DOC})
                elif q == "pas.read.poses":
                    out.append({"ok": True, "message": "", "data": POSES})
                elif q in ("pas.render.frame", "pas.layer.exportPng"):
                    png1x1(a["out"]); out.append({"ok": True, "message": "", "path": a["out"], "data": {}})
                else:
                    out.append({"ok": True, "message": "", "data": {}})
            else:
                out.append({"ok": True, "message": "done"})
        return {"ops": out, "exit": 0}
