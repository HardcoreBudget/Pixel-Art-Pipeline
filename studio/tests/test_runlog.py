import json
import threading
import urllib.request
from studio import runlog
from studio.server import make_server
from studio.tests.test_api_stages import knightish


def test_the_log_sums_up_a_run(tmp_path):
    rec = lambda *a, **k: runlog.record(tmp_path, *a, **k)
    rec("POST", "/api/skeleton/joint", "agent", True)
    rec("POST", "/api/message", "agent", True, note="ready for review: skeleton S")
    rec("POST", "/api/comment", "judge", True)
    rec("POST", "/api/state", "agent", True, note="fixed")
    rec("POST", "/api/approve", "judge", True)
    rec("POST", "/api/segment", "agent", False)
    rec("GET", "/api/gate", "agent", True, note="2 open")
    rec("GET", "/api/gate", "agent", True, note="DONE")
    rec("GET", "/api/version", "agent", True)                  # polling is not recorded
    rec("GET", "/api/progress", None, True)                    # nor the page's reads
    s = runlog.summary(tmp_path)
    assert s["requests"] == 8 and s["refused"] == 1 and s["asks"] == 1 and s["quests"] == 1
    assert s["fixed"] == 1 and s["approvals"] == 1 and s["gate_calls"] == 2 and s["gate_done_at"] is not None
    assert s["by_author"] == {"agent": 6, "judge": 2}


def test_an_empty_log_is_an_empty_summary(tmp_path):
    assert runlog.summary(tmp_path)["requests"] == 0


def test_the_server_logs_desk_requests_with_their_author(tmp_path):
    api = knightish(tmp_path)
    srv = make_server(api, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        def call(path, body=None, who="agent"):
            req = urllib.request.Request(url + path, data=None if body is None else json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "X-Studio-Author": who},
                                         method="GET" if body is None else "POST")
            try:
                urllib.request.urlopen(req, timeout=30).read()
            except urllib.error.HTTPError:
                pass
        call("/api/gate")
        call("/api/message", {"text": "ready for review: skeleton S", "author": "agent"})
        call("/api/approve", {"stage": "skeleton", "item": "Q", "author": "person"}, who="person")    # refused
    finally:
        srv.shutdown()
    rs = runlog.rows(api.ch.folder)
    assert [(r["m"], r["r"], r["a"], r["ok"]) for r in rs] == [
        ("GET", "/api/gate", "agent", True), ("POST", "/api/message", "agent", True),
        ("POST", "/api/approve", "person", False)]
    assert rs[0]["n"].endswith("open") and rs[1]["n"].startswith("ready for review")
