import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from studio.bridge_client import BridgeClient, BridgeError


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        self._send(200, {"ok": True, "unity": "2022.3.62f3", "project": "/x"})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        exit_code = 2 if req["ops"] and req["ops"][0].get("bad") else 0
        self._send(200, {"ops": [{"ok": exit_code == 0, "message": "m"}], "exit": exit_code})


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_health_and_ops(server):
    c = BridgeClient(server)
    assert c.health()["ok"] is True
    assert c.ops([{"open": "Assets/x.pas"}])["ops"][0]["ok"] is True


def test_malformed_raises(server):
    with pytest.raises(BridgeError):
        BridgeClient(server).ops([{"bad": True}])


def test_unreachable_raises():
    with pytest.raises(BridgeError):
        BridgeClient("http://127.0.0.1:9", timeout=1).health()
