import json
import threading
import urllib.request

from studio.server import make_server
from studio.tests.test_api import make


def call(base, path, body=None):
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="GET" if body is None else "POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.headers.get("Content-Type"), r.read()


def test_routes(tmp_path):
    api, _ = make(tmp_path)
    srv = make_server(api, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        assert json.loads(call(base, "/api/summary")[1])["name"] == "Hero"
        ctype, png = call(base, "/api/render?dir=S&frame=0&kind=composite")
        assert ctype == "image/png" and png.startswith(b"\x89PNG")
        ts = json.loads(call(base, "/api/comment", {"dir": "S", "frame": 0, "author": "person",
                                                     "areas": [{"rect": [0, 0, 2, 2], "text": "hi"}]})[1])
        assert ts[0]["name"] == "c001"
        json.loads(call(base, "/api/state", {"name": "c001", "state": "fixed", "author": "agent"})[1])
        assert json.loads(call(base, "/api/threads?state=fixed")[1])[0]["name"] == "c001"
        assert json.loads(call(base, "/api/version")[1])["review"] >= 2
        assert b"<title>" in call(base, "/")[1]
    finally:
        srv.shutdown()
