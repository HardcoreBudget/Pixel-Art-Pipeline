"""Per-item edit locks shared by the person (page) and the agent (desk), with expiry."""
import threading
import time


class LockTable:
    def __init__(self, ttl=300, clock=time.monotonic):
        self.ttl, self.clock = ttl, clock
        self._held = {}            # item -> (holder, since)
        self._mu = threading.Lock()

    def _live(self, item):
        h = self._held.get(item)
        if h and self.clock() - h[1] > self.ttl:
            del self._held[item]
            return None
        return h

    def acquire(self, item, holder):
        with self._mu:
            h = self._live(item)
            if h and h[0] != holder:
                return False
            self._held[item] = (holder, self.clock())
            return True

    def release(self, item, holder):
        with self._mu:
            h = self._live(item)
            if h and h[0] == holder:
                del self._held[item]

    def holder_of(self, item):
        with self._mu:
            h = self._live(item)
            return h[0] if h else None

    def busy(self, items, holder):
        return [i for i in items if (h := self.holder_of(i)) is not None and h != holder]
