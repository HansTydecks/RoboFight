"""Short-lived simulation process. The wire format in both directions is JSON."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

SLOTS = threading.BoundedSemaphore(2)


def simulate(job):
    from server.arena_live import DUMMY, play, spec
    from server.journey import travel
    from server.program import Project

    kind = job["kind"]
    args = job["args"]
    if kind == "travel":
        return travel(**args)
    if kind == "test":
        project = Project({**args["files"], "main.py": "import tests"}, 0, True)
        project.call(None, required=False)
        return dict(error=project.error, trace=project.trace, output=project.output)
    if kind == "exam":
        checks = []
        for mode, key, threshold in (
            ("race", "collected", 2),
            ("crystals", "collected", 3),
            ("duel", "damage", 50),
        ):
            r = play([args["design"], spec("nova", DUMMY)], mode, 34, limit=20)[
                "rounds"
            ][0]
            checks.append(
                dict(
                    mode=mode,
                    score=r["stats"][key],
                    goal=threshold,
                    error=r["error"],
                    ok=not r["error"] and r["stats"][key] >= threshold,
                )
            )
        return dict(checks=checks)
    return play(**args)


def run(kind, **args):
    job = dict(kind=kind, args=args)
    address = os.getenv("ROBOFIGHT_RUNNER")
    if not address and os.getenv("ROBOFIGHT_INPROCESS") == "1":
        return simulate(job)
    if not SLOTS.acquire(timeout=3):
        raise ValueError("Alle Arenen sind belegt. Versuche es gleich noch einmal.")
    try:
        if not address:
            return isolated(job)
        if not hasattr(socket, "AF_UNIX"):
            raise ValueError("Der isolierte Server benötigt Linux.")
        with socket.socket(socket.AF_UNIX) as conn:
            conn.settimeout(9)
            conn.connect(address)
            conn.sendall(json.dumps(job).encode() + b"\n")
            with conn.makefile("rb") as stream:
                raw = stream.readline(12_000_001)
            if raw.endswith(b"\n"):
                result = json.loads(raw)
                if isinstance(result, dict):
                    return result
            raise ValueError(
                "Simulation gestoppt. Prüfe Speicherverbrauch und Schleifen."
            )
    except OSError as exc:
        raise ValueError("Simulation derzeit nicht erreichbar.") from exc
    finally:
        SLOTS.release()


def isolated(job, restricted=False):
    try:
        env = {
            k: os.environ[k]
            for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP")
            if k in os.environ
        }
        with tempfile.TemporaryDirectory() as folder:
            proc = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(Path(__file__).resolve()),
                    *(["--restricted"] if restricted else []),
                ],
                input=json.dumps(job).encode(),
                capture_output=True,
                timeout=6,
                env=env,
                cwd=folder,
            )
            if proc.returncode:
                raise ValueError(
                    "Simulation gestoppt. Prüfe Speicherverbrauch und Schleifen."
                )
            return json.loads(proc.stdout)
    except subprocess.TimeoutExpired:
        raise ValueError(
            "Zeitlimit erreicht. Prüfe Schleifen und große Berechnungen."
        ) from None


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
        resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    if "--restricted" in sys.argv:
        from server import arena_live, journey  # noqa: F401
        from server.restrict import restrict

        restrict()
    data = simulate(json.load(sys.stdin.buffer))
    sys.stdout.buffer.write(json.dumps(data, allow_nan=False).encode())
