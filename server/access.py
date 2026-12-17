"""Single-instance guardrails for writes behind the shipped reverse proxy."""

import time
from collections import OrderedDict, deque

from starlette.responses import JSONResponse


class WriteLimits:
    def __init__(self, app):
        self.app = app
        self.windows = OrderedDict()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "DELETE"}:
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        path = scope["path"]
        auth = path.startswith("/api/auth/") or path == "/api/classes/join"
        # Only the private ingress can reach the app in the production stack.
        peer = headers.get(b"x-real-ip", b"unknown")[:64]
        now = time.monotonic()
        key = (peer, auth)
        window = self.windows.setdefault(key, deque())
        self.windows.move_to_end(key)
        if len(self.windows) > 8192:
            self.windows.popitem(last=False)
        while window and now - window[0] >= 60:
            window.popleft()
        if len(window) >= (60 if auth else 900):
            return await JSONResponse(
                {"detail": "Kurze Pause. Versuche es in einer Minute wieder."},
                429,
                headers={"Retry-After": "60"},
            )(scope, receive, send)
        window.append(now)
        limit = 512000 if path == "/api/play" else 8192
        data = bytearray()
        while True:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            data.extend(msg["body"])
            if len(data) > limit:
                return await JSONResponse({"detail": "Anfrage zu groß."}, 413)(
                    scope, receive, send
                )
            if not msg.get("more_body"):
                break

        async def replay():
            nonlocal data
            if data is None:
                return await receive()
            chunk = bytes(data)
            data = None
            return {"type": "http.request", "body": chunk, "more_body": False}

        return await self.app(scope, replay, send)
