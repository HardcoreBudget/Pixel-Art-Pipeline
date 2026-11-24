"""Talks to the studio bridge inside the PAS-Studio Unity editor (see studio/unity/StudioBridge)."""
import json
import os
import urllib.error
import urllib.request


class BridgeError(Exception):
    """The bridge is unreachable, or the op list was malformed (BatchRunner exit 2)."""


class BridgeClient:
    def __init__(self, url=None, timeout=180):
        self.url = (url or f"http://127.0.0.1:{os.environ.get('PAS_STUDIO_PORT', '8765')}").rstrip("/")
        self.timeout = timeout

    def _call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.url + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read())
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
            raise BridgeError(f"studio bridge at {self.url} unreachable: {e}") from e

    def health(self):
        return self._call("GET", "/health")

    def ops(self, ops):
        res = self._call("POST", "/ops", {"ops": ops})
        if res.get("exit") == 2:
            msgs = [o.get("message") for o in res.get("ops", []) if o.get("ok") is False]
            raise BridgeError(f"malformed op list: {res.get('error') or msgs}")
        return res
