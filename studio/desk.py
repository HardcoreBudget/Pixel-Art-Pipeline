"""The agent's side of the studio platform (worker and judge alike).

  python3 -m studio.desk COMMAND [ARGS] [--as AUTHOR]          (AUTHOR: agent, the default, or judge)

  quests:    status | feedback | reply NAME TEXT | fixed NAME [TEXT] | accept NAME | reopen NAME TEXT
             ask TEXT            (a message to the person or judge, e.g. "ready for review: skeleton S, E")
             note DIR FRAME X Y W H TEXT | wait [--timeout S]
  stages:    brief [JSON] | progress | joint DIR JOINT X Y | solve | split DIR | paint DIR PART|none X,Y [X,Y ...]
             cels DIR | celstate DIR PART NAME | fx DIR ANIM [--behind] | pose DIR ANIM | mirror DIR ANIM | motion JSON | assemble DIR [ANIMATION]
  review:    approve STAGE ITEM [--evidence PATH] | unapprove STAGE ITEM | evidence DIR ANIMATION | gif DIR ANIMATION
  plugin:    ops JSON [ITEM ...]  (plugin op list through the bridge, holding a lock on each ITEM, e.g. E_cels/layer:3)
  finish:    gate                (prints DONE, or every open item and exits 1)

Stages to approve: skeleton DIR, segment DIR, cels DIR (or DIR/PART/ANGLE), assembly DIR/ANIMATION. A judge's
approval needs --evidence (the path `evidence` prints). Talks to the studio server ($STUDIO_URL, default
http://127.0.0.1:8780). `wait` prints a status line at least every 60 s, so agent watchdogs never see a silent wait.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request


class Refused(Exception):
    pass


AUTHOR = "agent"


def _call(url, path, body=None):
    req = urllib.request.Request(url + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "X-Studio-Author": AUTHOR},
                                 method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=600) as r:        # a cel build or an assembly takes tens of seconds
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read()).get("error", str(e))
        except Exception:
            msg = str(e)
        raise Refused(msg)


def _flag(argv, name, default=None):
    if name in argv:
        i = argv.index(name)
        v = argv[i + 1]
        del argv[i:i + 2]
        return v
    return default


def _json_arg(text):
    return json.loads(open(text[1:]).read()) if text.startswith("@") else json.loads(text)


def _status(url):
    info = _call(url, "/api/info")
    ts = _call(url, "/api/threads")
    n = {s: sum(t["state"] == s for t in ts) for s in ("open", "reopened", "fixed", "accepted")}
    return (f"{info['name']}: {n['open']} open, {n['reopened']} reopened, {n['fixed']} fixed (waiting for review), "
            f"{n['accepted']} accepted" + ("" if info["studio"] else " · studio offline (reconnecting)"))


def main(argv, out=sys.stdout, sleep=time.sleep, url=None, tick=60):
    url = (url or os.environ.get("STUDIO_URL", "http://127.0.0.1:8780")).rstrip("/")
    if not argv:
        print(__doc__, file=out); return 2
    argv = list(argv)
    who = _flag(argv, "--as", "agent")
    global AUTHOR
    AUTHOR = who                                                  # named on every request, for the run log
    evidence = _flag(argv, "--evidence")
    cmd, rest = argv[0], argv[1:]
    try:
        r = _stage_command(url, cmd, rest, who, evidence, out)
    except Refused as e:
        print(f"REFUSED: {e}", file=out); return 1
    if r is not None:
        return r
    if cmd == "status":
        print(_status(url), file=out); return 0
    if cmd == "feedback":
        ts = [t for t in _call(url, "/api/threads") if t["state"] in ("open", "reopened")]
        for t in ts:
            t.setdefault("kind", "area")
        print(json.dumps([{k: t[k] for k in ("name", "kind", "direction", "frame", "rect", "comments")} for t in ts], indent=1), file=out)
        return 0
    if cmd == "reply":
        t = _call(url, "/api/reply", {"name": rest[0], "text": " ".join(rest[1:]), "author": who})
        print(t["state"], file=out); return 0
    if cmd == "fixed":
        if len(rest) > 1:
            _call(url, "/api/reply", {"name": rest[0], "text": " ".join(rest[1:]), "author": who})
        t = _call(url, "/api/state", {"name": rest[0], "state": "fixed", "author": who})
        print(t["state"], file=out); return 0
    if cmd == "wait":
        timeout = float(rest[rest.index("--timeout") + 1]) if "--timeout" in rest else 3600.0
        start_v = _call(url, "/api/version")["review"]
        waited, last_line = 0.0, -1e9
        step = 5.0
        while waited < timeout:
            if waited - last_line >= tick:
                print(f"WAITING {_status(url)}", file=out, flush=True); last_line = waited
            sleep(step); waited += step
            v = _call(url, "/api/version")["review"]
            if v != start_v:
                print(f"CHANGED {v}", file=out); return 0
        print("TIMEOUT", file=out); return 0
    print(f"unknown command {cmd!r}\n{__doc__}", file=out)
    return 2


def _stage_command(url, cmd, rest, who, evidence, out):
    """The stage, review and finish commands; None when cmd is one of the quest commands handled by main."""
    say = lambda v: print(v if isinstance(v, str) else json.dumps(v, indent=1), file=out)
    if cmd == "brief":
        say(_call(url, "/api/brief", _json_arg(rest[0])) if rest else _call(url, "/api/brief")); return 0
    if cmd == "progress":
        say(_call(url, "/api/progress")); return 0
    if cmd == "joint":
        d, j, x, y = rest
        say(_call(url, "/api/skeleton/joint", {"dir": d, "joint": j, "x": float(x), "y": float(y)})[j]); return 0
    if cmd == "solve":
        r = _call(url, "/api/skeleton/solve", {})
        say({"flagged": r["flagged"], "depth_unknown": r["depth_unknown"], "views": sorted(r["views"])}); return 0
    if cmd == "split":
        say(_call(url, "/api/segment", {"dir": rest[0]})); return 0
    if cmd == "paint":
        px = [[int(v) for v in c.split(",")] for c in rest[2:]]
        say(_call(url, "/api/segment/paint", {"dir": rest[0], "part": rest[1], "pixels": px})); return 0
    if cmd == "cels":
        say(_call(url, "/api/cels/build", {"dir": rest[0]})); return 0
    if cmd == "pose":
        say(_call(url, "/api/pose", {"dir": rest[0], "name": rest[1]})); return 0
    if cmd == "mirror":
        say(_call(url, "/api/mirror", {"dir": rest[0], "name": rest[1]})); return 0
    if cmd == "fx":
        say(_call(url, "/api/fx", {"dir": rest[0], "name": rest[1], "behind": "--behind" in rest[2:]})); return 0
    if cmd == "celstate":
        say(_call(url, "/api/cels/state", {"dir": rest[0], "part": rest[1], "name": rest[2]})); return 0
    if cmd == "motion":
        say(_call(url, "/api/motion", _json_arg(rest[0]))); return 0
    if cmd == "assemble":
        r = _call(url, "/api/assemble", {"dir": rest[0], "name": rest[1] if len(rest) > 1 else None})
        if r.get("error"):
            say(f"REFUSED: {r['error']} {r.get('missing', [])[:8]}"); return 1
        say({"frames": r["frames"], "tag": r["tag"], "first": r["first"], "failures": [f["text"] for f in r["failures"]]}); return 0
    if cmd == "ask":
        say(_call(url, "/api/message", {"text": " ".join(rest), "author": who})["name"]); return 0
    if cmd == "note":
        d, f, x, y, w, h = rest[:6]
        t = _call(url, "/api/comment", {"dir": d, "frame": int(f), "author": who,
                                        "areas": [{"rect": [int(x), int(y), int(w), int(h)], "text": " ".join(rest[6:])}]})
        say(t[0]["name"]); return 0
    if cmd == "approve":
        say(_call(url, "/api/approve", {"stage": rest[0], "item": rest[1], "author": who, "evidence": evidence})["stage"]); return 0
    if cmd == "unapprove":
        say(_call(url, "/api/approve", {"stage": rest[0], "item": rest[1], "author": who, "approved": False})["stage"]); return 0
    if cmd == "accept":
        say(_call(url, "/api/state", {"name": rest[0], "state": "accepted", "author": who})["state"]); return 0
    if cmd == "reopen":
        _call(url, "/api/reply", {"name": rest[0], "text": " ".join(rest[1:]), "author": who})
        say(_call(url, "/api/state", {"name": rest[0], "state": "reopened", "author": who})["state"]); return 0
    if cmd in ("evidence", "gif"):
        r = _call(url, f"/api/{cmd}", {"dir": rest[0], "name": rest[1]})
        say(r["path"] + (f"  (worst frame {r['frame']}, {r['failures']} failure(s); shown {r['shown']})" if cmd == "evidence" else "")); return 0
    if cmd == "ops":
        r = _call(url, "/api/ops", {"holder": who, "items": rest[1:], "ops": _json_arg(rest[0])})
        if r.get("busy"):
            say(f"REFUSED: busy {r['busy']}"); return 1
        say(r); return 0 if r.get("exit", 0) == 0 else 1
    if cmd == "gate":
        items = _call(url, "/api/gate")["open"]
        say("DONE" if not items else "\n".join(items)); return 0 if not items else 1
    return None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
