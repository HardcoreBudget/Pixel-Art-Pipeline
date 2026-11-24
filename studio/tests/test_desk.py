import io
import json
import threading

from studio import desk
from studio.server import make_server
from studio.tests.test_api import make


def run(base, *argv, sleep=None):
    out = io.StringIO()
    code = desk.main(list(argv), out=out, sleep=sleep or (lambda s: None), url=base, tick=0)
    return code, out.getvalue()


def test_desk_flow(tmp_path):
    api, _ = make(tmp_path)
    srv = make_server(api, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        api.comment("S", 0, [{"rect": [1, 1, 2, 2], "text": "fix the hand"}], "person")
        code, out = run(base, "feedback")
        tasks = json.loads(out)
        assert code == 0 and tasks[0]["name"] == "c001" and tasks[0]["comments"][0]["text"] == "fix the hand"
        assert run(base, "fixed", "c001", "redrew the hand")[0] == 0
        assert "1 fixed" in run(base, "status")[1]
        assert json.loads(run(base, "feedback")[1]) == []
        api.set_state("c001", "reopened", "person")
        assert json.loads(run(base, "feedback")[1])[0]["name"] == "c001"
        # wait: a change arrives while waiting
        calls = []
        def sleep(s):
            calls.append(s)
            if len(calls) == 2:
                api.reply("c001", "still thin", "person")
        code, out = run(base, "wait", "--timeout", "100", sleep=sleep)
        assert code == 0 and "CHANGED" in out
    finally:
        srv.shutdown()


def test_desk_keeps_working_when_the_studio_is_down(tmp_path):
    from studio.bridge_client import BridgeError
    api, bridge = make(tmp_path)
    def down(*a, **k): raise BridgeError("studio bridge unreachable")
    bridge.ops = down; bridge.health = down
    srv = make_server(api, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        code, out = run(base, "status")
        assert code == 0 and out.startswith("Hero: 0 open") and "studio offline" in out
        code, out = run(base, "wait", "--timeout", "10")
        assert code == 0 and "WAITING" in out and "TIMEOUT" in out
    finally:
        srv.shutdown()


def test_desk_feedback_lists_messages(tmp_path):
    api, _ = make(tmp_path)
    srv = make_server(api, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        json.loads(call_post(base, "/api/message", {"text": "Make the jump higher.", "author": "person"}))
        tasks = json.loads(run(base, "feedback")[1])
        assert tasks[0]["kind"] == "message" and tasks[0]["comments"][0]["text"] == "Make the jump higher."
    finally:
        srv.shutdown()


def call_post(base, path, body):
    import urllib.request
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read()


def test_desk_drives_the_stages_and_the_judge_needs_evidence(tmp_path):
    from studio.tests.test_api_stages import knightish
    api = knightish(tmp_path)
    srv = make_server(api, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        assert run(base, "brief", json.dumps({**api.brief(), "directions": ["S"]}))[0] == 0
        assert json.loads(run(base, "progress")[1])["stage"] == "skeleton"
        assert run(base, "solve")[0] == 0
        assert run(base, "approve", "skeleton", "S")[1].startswith("REFUSED: the worker cannot approve")
        assert run(base, "approve", "skeleton", "S", "--as", "person")[1].strip() == "segment"
        assert run(base, "split", "S")[0] == 0; api.flush()
        assert run(base, "approve", "segment", "S", "--as", "judge")[1].startswith("REFUSED: a judge approval needs")
        crop = tmp_path / "crop.png"; crop.write_bytes(b"x")
        assert run(base, "approve", "segment", "S", "--as", "judge", "--evidence", str(crop))[1].strip() == "cels"
        assert run(base, "cels", "S")[0] == 0 and run(base, "approve", "cels", "S", "--as", "person")[0] == 0
        code, out = run(base, "assemble", "S")
        assert code == 0 and json.loads(out)["tag"] == "walk"
        code, out = run(base, "gate")
        assert code == 1 and "assembly S/walk: not approved" in out
        name = run(base, "note", "S", "1", "2", "3", "4", "5", "the", "shin", "cracks", "--as", "judge")[1].strip()
        t = api.review.get(name)
        assert t["comments"][0] == {**t["comments"][0], "author": "judge", "text": "the shin cracks"} and t["rect"] == [2, 3, 4, 5]
        assert run(base, "reopen", name, "still", "there", "--as", "judge")[1].strip() == "reopened"
    finally:
        srv.shutdown()
