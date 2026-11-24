"""Comment threads and their states for one character, in review.json (areas live as marks in the .pas)."""
import json
import os
import threading
import time
from pathlib import Path

STATES = {"open", "fixed", "accepted", "reopened"}


class ReviewStore:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = Path(path), clock
        self._mu = threading.Lock()
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {"version": 0, "next": 1, "threads": {}}

    def _save(self):
        self.data["version"] += 1
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1))
        os.replace(tmp, self.path)

    def new_thread(self, direction, frame, rect, text, author, kind="area", key=None):
        """kind "area": a note on a marked area; kind "message": an instruction with no area (direction, frame, rect None).
        key: a check's identity (dir/animation/check/frame), so a re-run finds its own quest."""
        with self._mu:
            name = f"c{self.data['next']:03d}"
            self.data["next"] += 1
            t = {"name": name, "kind": kind, "direction": direction, "frame": None if frame is None else int(frame),
                 "rect": None if rect is None else [int(v) for v in rect],
                 "state": "open", "comments": [{"author": author, "text": text, "time": self.clock()}],
                 "history": [{"author": author, "state": "open", "time": self.clock()}]}
            if key:
                t["key"] = key
            self.data["threads"][name] = t
            self._save()
            return t

    def reply(self, name, text, author):
        with self._mu:
            t = self.data["threads"][name]
            t["comments"].append({"author": author, "text": text, "time": self.clock()})
            self._save()
            return t

    def set_state(self, name, state, author):
        if state not in STATES:
            raise ValueError(f"state must be one of {sorted(STATES)}, not {state!r}")
        with self._mu:
            t = self.data["threads"][name]
            t["state"] = state
            t["history"].append({"author": author, "state": state, "time": self.clock()})
            self._save()
            return t

    def by_key(self, prefix):
        return [t for t in self.threads() if t.get("key", "").startswith(prefix)]

    def get(self, name):
        return self.data["threads"][name]

    def threads(self, state=None):
        ts = sorted(self.data["threads"].values(), key=lambda t: t["name"])
        return [t for t in ts if state is None or t["state"] == state]

    def version(self):
        return self.data["version"]
