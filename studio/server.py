"""The studio platform's local server: the page, and the API for the page and the desk command.

  python3 -m studio.server --character ./PAS-Studio/Assets/Characters/Showcase_mech [--port 8780]
"""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from studio.api import StudioApi, StudioRefused
from studio.bridge_client import BridgeClient, BridgeError
from studio.character import Character
from studio.locks import LockTable
from studio.review import ReviewStore
from studio import runlog

STATIC = Path(__file__).resolve().parent / "static"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".ttf": "font/ttf", ".txt": "text/plain; charset=utf-8"}


def make_server(api, port=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def _send(self, code, body, ctype="application/json"):
            self._status, self._body = code, body
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(code); self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store")
            self.end_headers(); self.wfile.write(body)

        def _file(self, path):
            if not path.is_file():
                return self._send(404, {"error": "not found"})
            self._send(200, path.read_bytes(), TYPES.get(path.suffix, "application/octet-stream"))

        def do_GET(self):
            self._status, self._body = 500, None
            try:
                self._get()
            finally:
                route = urlparse(self.path).path
                note = ""
                if route == "/api/gate" and isinstance(self._body, dict):
                    note = "DONE" if not self._body.get("open") else f"{len(self._body['open'])} open"
                runlog.record(api.ch.folder, "GET", route, self.headers.get("X-Studio-Author"), self._status == 200, note)

        def do_POST(self):
            self._status, self._body, self._req = 500, None, {}
            try:
                self._post()
            finally:
                route, b = urlparse(self.path).path, self._req
                note = b.get("text", "") if route == "/api/message" else b.get("state", "") if route == "/api/state" else ""
                author = b.get("author") or self.headers.get("X-Studio-Author") or "page"
                runlog.record(api.ch.folder, "POST", route, author, self._status == 200, str(note))

        def _get(self):
            u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
            try:
                if u.path in ("/", "/index.html"):
                    return self._file(STATIC / "index.html")
                if u.path.startswith("/static/"):
                    return self._file(STATIC / Path(u.path).name)
                if u.path == "/api/info":
                    return self._send(200, api.info())
                if u.path == "/api/summary":
                    return self._send(200, api.summary())
                if u.path == "/api/render":
                    layer = int(q["layer"]) if q.get("layer") not in (None, "") else None
                    return self._file(api.render(q["dir"], int(q.get("frame", 0)), q.get("kind", "composite"), layer))
                if u.path == "/api/bones":
                    return self._send(200, api.bones(q["dir"], int(q.get("frame", 0))))
                if u.path == "/api/threads":
                    return self._send(200, api.threads(q.get("state")))
                if u.path == "/api/version":
                    return self._send(200, {"review": api.review.version()})
                if u.path == "/api/skeleton":
                    return self._send(200, api.skeleton())
                if u.path == "/api/segment/labels":
                    return self._file(api.labels(q["dir"]))
                if u.path == "/api/view":
                    return self._file(api.ch.views_dir / f"{q['dir']}.png")
                if u.path == "/api/motion":
                    return self._send(200, api.motion(q.get("name")))
                if u.path == "/api/brief":
                    return self._send(200, api.brief())
                if u.path == "/api/progress":
                    return self._send(200, api.progress())
                if u.path == "/api/gate":
                    return self._send(200, {"open": api.gate()})
                if u.path == "/api/cels":
                    return self._send(200, api.cels_entry(q["dir"]))
                if u.path == "/api/cels/img":
                    return self._file(api.cel_image(q["dir"], q["part"], q["angle"] if q["angle"].startswith("state:") else int(q["angle"])))
                self._send(404, {"error": "unknown route"})
            except BridgeError as e:
                self._send(503, {"error": str(e), "studio": "reconnecting"})
            except KeyError as e:
                self._send(400, {"error": f"missing {e}"})
            except ValueError as e:
                self._send(400, {"error": str(e)})

        def _post(self):
            u = urlparse(self.path)
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            self._req = body if isinstance(body, dict) else {}
            try:
                if u.path == "/api/comment":
                    return self._send(200, api.comment(body["dir"], body["frame"], body["areas"], body["author"]))
                if u.path == "/api/message":
                    return self._send(200, api.message(body["text"], body["author"]))
                if u.path == "/api/reply":
                    return self._send(200, api.reply(body["name"], body["text"], body["author"]))
                if u.path == "/api/state":
                    return self._send(200, api.set_state(body["name"], body["state"], body["author"]))
                if u.path == "/api/skeleton/joint":
                    return self._send(200, api.set_joint(body["dir"], body["joint"], float(body["x"]), float(body["y"])))
                if u.path == "/api/skeleton/solve":
                    return self._send(200, api.solve())
                if u.path == "/api/skeleton/approve":
                    (api.approve_view if body.get("approved", True) else api.unapprove_view)(body["dir"])
                    return self._send(200, api.skeleton())
                if u.path == "/api/segment":
                    return self._send(200, api.segment(body["dir"]))
                if u.path == "/api/segment/paint":
                    return self._send(200, api.paint(body["dir"], body["part"], body["pixels"]))
                if u.path == "/api/segment/check":
                    return self._send(200, api.fill_check(body["dir"]))
                if u.path == "/api/motion":
                    return self._send(200, api.set_motion(body))
                if u.path == "/api/cels/build":
                    return self._send(200, api.build_cels(body["dir"]))
                if u.path == "/api/cels/toggle":
                    a = body["angle"]
                    return self._send(200, {"approved": api.toggle_cel(body["dir"], body["part"], a if str(a).startswith("state:") else int(a))})
                if u.path == "/api/pose":
                    return self._send(200, api.pose(body["dir"], body["name"]))
                if u.path == "/api/mirror":
                    return self._send(200, api.mirror(body["dir"], body["name"]))
                if u.path == "/api/fx":
                    return self._send(200, api.add_fx(body["dir"], body["name"], bool(body.get("behind"))))
                if u.path == "/api/cels/state":
                    return self._send(200, api.add_cel_state(body["dir"], body["part"], body["name"]))
                if u.path == "/api/cels/approve":
                    api.approve_cels(body["dir"])
                    return self._send(200, api.cels_entry(body["dir"]))
                if u.path == "/api/assemble":
                    return self._send(200, api.assemble(body["dir"], body.get("name")))
                if u.path == "/api/brief":
                    return self._send(200, api.set_brief(body))
                if u.path == "/api/evidence":
                    return self._send(200, api.evidence(body["dir"], body["name"]))
                if u.path == "/api/gif":
                    return self._send(200, api.gif(body["dir"], body["name"]))
                if u.path == "/api/approve":
                    return self._send(200, api.approve(body["stage"], body["item"], body.get("author", "person"),
                                                       body.get("evidence"), body.get("approved", True)))
                if u.path == "/api/ops":
                    return self._send(200, api.ops(body["ops"], body["holder"], body.get("items", [])))
                self._send(404, {"error": "unknown route"})
            except BridgeError as e:
                self._send(503, {"error": str(e), "studio": "reconnecting"})
            except StudioRefused as e:
                self._send(409, {"error": str(e)})
            except KeyError as e:
                self._send(400, {"error": f"missing {e}"})
            except ValueError as e:
                self._send(400, {"error": str(e)})

    p = int(os.environ.get("STUDIO_PORT", "8780")) if port is None else port
    return ThreadingHTTPServer(("127.0.0.1", p), Handler)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--character", required=True)
    ap.add_argument("--project", default=os.environ.get("PAS_STUDIO_PROJECT"))
    ap.add_argument("--port", type=int, default=None)
    a = ap.parse_args()
    char_dir = Path(a.character).expanduser().resolve()
    proj_dir = Path(a.project).expanduser().resolve() if a.project else char_dir.parents[2]
    ch = Character(char_dir, proj_dir)
    api = StudioApi(ch, BridgeClient(), LockTable(), ReviewStore(ch.review_path))
    srv = make_server(api, a.port)
    print(f"STUDIO_SERVER http://127.0.0.1:{srv.server_address[1]} character {ch.name}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
