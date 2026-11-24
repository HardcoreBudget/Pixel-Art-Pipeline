"""The finish gate: "done" only when every item of every stage is approved, no quest waits, and the last checks of
every animation are clean.

  python3 -m studio.gate CHARACTER_DIR     prints DONE (exit 0) or one open item per line (exit 1)
"""
import sys
from pathlib import Path


def open_items(api):
    b = api.brief()
    mirrored = b.get("mirror", {})
    alldirs, anims, mode = b["directions"], [a["name"] for a in b["animations"]], b["review"]
    dirs = [d for d in alldirs if d not in mirrored]          # a mirrored direction only flips its source
    out = []
    for d in dirs:
        if d not in api.skel.data.get("approved", []):
            out.append(f"skeleton {d}: not approved")
    from studio.brief import path_for
    cel_dirs = [] if path_for(b["size"]) == "pose-drawing" else dirs      # drawn frame by frame: no split, no cels
    for d in cel_dirs:
        if not api.approvals.approved("segment", d):
            out.append(f"segment {d}: not approved")
    for d in cel_dirs:
        e = api.cels.data.get(d)
        if not e:
            out.append(f"cels {d}: not built")
            continue
        waiting = [f"{p} {a}" if isinstance(a, str) else f"{p} {a:+d}" for p, a in api.cels.keys(d) if not api.cels.approved(d, p, a)]
        if waiting:
            out.append(f"cels {d}: {len(waiting)} not approved ({', '.join(waiting[:6])}{' …' if len(waiting) > 6 else ''})")
    for d in [d for d in alldirs if d in mirrored]:
        for a in anims:
            if not api.mirror_current(d, a):
                out.append(f"assembly {d}/{a}: mirror out of date (desk mirror {d} {a})")
    for d in dirs:
        for a in anims:
            c = api.last_checks(d, a)
            if c is None:
                out.append(f"assembly {d}/{a}: not assembled")
                continue
            approved = api.approvals.approved("assembly", f"{d}/{a}")
            if c.get("failures") and not approved:              # an approval is made over the failures it saw
                kinds = sorted({f["check"] for f in c["failures"]})
                out.append(f"assembly {d}/{a}: {len(c['failures'])} check failure(s) ({', '.join(kinds)})")
            if not approved and not (mode["assembly"] == "auto" and not c.get("failures")):
                out.append(f"assembly {d}/{a}: not approved")
    for t in api.review.threads():
        if _own_ask(t) or _waived(api, t):
            continue
        if t["state"] in ("open", "reopened"):
            out.append(f"quest {t['name']} {t['state']}: {t['comments'][0]['text'][:60]}")
        elif t["state"] == "fixed":
            out.append(f"quest {t['name']} fixed, waiting for review")
    return out


WORKERS = ("agent", "worker")


def _own_ask(t):
    """A worker's own message ("ready for review: ...") that nobody answered asks for review; it is not a quest."""
    return (t.get("kind") == "message" and t["state"] == "open"
            and all(c["author"] in WORKERS for c in t["comments"]))


def _waived(api, t):
    """A check's quest on an animation the reviewer approved: the approval was made over it."""
    if t["comments"][0]["author"] != "check" or not t.get("key"):
        return False
    d, anim = t["key"].split("/")[:2]
    return api.approvals.approved("assembly", f"{d}/{anim}")


def main(argv):
    from studio.api import StudioApi
    from studio.bridge_client import BridgeClient
    from studio.character import Character
    from studio.locks import LockTable
    from studio.review import ReviewStore
    folder = Path(argv[0]).expanduser()
    project = folder.parents[2]
    ch = Character(folder, project)
    items = open_items(StudioApi(ch, BridgeClient(), LockTable(), ReviewStore(ch.review_path)))
    print("DONE" if not items else "\n".join(items))
    return 0 if not items else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
