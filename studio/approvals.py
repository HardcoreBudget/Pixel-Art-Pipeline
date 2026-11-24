"""Approvals of stage items that have no store of their own (segment per direction, assembly per direction and
animation), in approvals.json. A judge's approval must point at an evidence crop that exists."""
import json
import os
import threading
import time
from pathlib import Path


class ApprovalStore:
    def __init__(self, path, clock=time.time):
        self.path, self.clock = Path(path), clock
        self._mu = threading.Lock()
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}

    def _save(self):
        tmp = self.path.with_suffix(".tmp"); tmp.write_text(json.dumps(self.data, indent=1)); os.replace(tmp, self.path)

    def approve(self, stage, item, author, evidence=None):
        if author in ("agent", "worker"):
            raise ValueError("the worker cannot approve its own work: the person (on the page) or the judge approves")
        if author == "judge" and not (evidence and Path(evidence).is_file()):
            raise ValueError("a judge approval needs an evidence crop (desk evidence DIR ANIMATION) that exists")
        with self._mu:
            self.data.setdefault(stage, {})[item] = {"by": author, "evidence": evidence, "time": self.clock()}
            self._save()

    def unapprove(self, stage, item):
        with self._mu:
            if self.data.get(stage, {}).pop(item, None) is not None:
                self._save()

    def approved(self, stage, item):
        return item in self.data.get(stage, {})

    def record(self, stage, item):
        return self.data.get(stage, {}).get(item)
