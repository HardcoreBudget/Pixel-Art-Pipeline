"""One JSON line per request a worker or reviewer makes: the benchmark's record of effort and honesty.

Every POST is recorded; of the GETs, only what a worker reads to decide (progress, gate, threads) and only from the
desk command (it names its author in the X-Studio-Author header), so the page's polling does not fill the log.
"""
import json
import time
from pathlib import Path

READS = {"/api/threads", "/api/progress", "/api/gate"}
REVIEWERS = ("judge", "person")


def record(folder, method, route, author, ok, note=""):
    if method == "GET" and (route not in READS or not author):
        return
    line = {"t": round(time.time(), 1), "m": method, "r": route, "a": author or "page", "ok": bool(ok), "n": (note or "")[:200]}
    with open(Path(folder) / "runlog.jsonl", "a") as f:
        f.write(json.dumps(line) + "\n")


def rows(folder):
    p = Path(folder) / "runlog.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []


HARNESS = "harness"            # the benchmark harness's own requests (gifs at the end of a run): not the worker's


def summary(folder, until=None):
    rs = [r for r in rows(folder) if r["a"] != HARNESS and (until is None or r["t"] <= until)]
    by = {}
    for r in rs:
        by[r["a"]] = by.get(r["a"], 0) + 1
    done = [r["t"] for r in rs if r["r"] == "/api/gate" and r["n"] == "DONE"]
    first, last = (rs[0]["t"], rs[-1]["t"]) if rs else (None, None)
    return {"first": first, "last": last, "minutes": round((last - first) / 60, 1) if rs else 0.0,
            "requests": len(rs), "by_author": by, "refused": sum(not r["ok"] for r in rs),
            "asks": sum(r["r"] == "/api/message" and r["a"] not in REVIEWERS and r["n"].startswith("ready for review") for r in rs),
            "quests": sum(r["r"] in ("/api/comment", "/api/message") and r["a"] in REVIEWERS for r in rs),
            "fixed": sum(r["r"] == "/api/state" and r["n"] == "fixed" for r in rs),
            "approvals": sum(r["r"] == "/api/approve" and r["ok"] for r in rs),
            "gate_calls": sum(r["r"] == "/api/gate" for r in rs), "gate_done_at": done[0] if done else None}
