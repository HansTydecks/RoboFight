"""Networkless simulation service. Only a filesystem Unix socket is shared."""

import json
import os
import socketserver
from pathlib import Path

from .worker_live import isolated

SOCKET = Path("/ipc/runner.sock")


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(8)
        line = self.rfile.readline(2_000_001)
        if not line.endswith(b"\n"):
            return
        try:
            result = isolated(json.loads(line), restricted=True)
        except (ValueError, KeyError, TypeError, OSError):
            result = None
        self.wfile.write(json.dumps(result, allow_nan=False).encode() + b"\n")


def main():
    os.umask(0o077)
    if SOCKET.is_socket():
        SOCKET.unlink()
    # Check real simulation, imports, syscall policy and resource limits before readiness.
    result = isolated(
        {"kind": "test", "args": {"files": {"tests.py": "assert 1 + 1 == 2"}}},
        restricted=True,
    )
    if result["error"]:
        raise RuntimeError("Runner self-test failed")
    with socketserver.ThreadingUnixStreamServer(str(SOCKET), Handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
