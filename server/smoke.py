"""Exercise the actual production transport without creating any accounts."""

import os

from .arena_live import DUMMY, spec
from .journey import initial
from .worker_live import run


def main():
    if not os.environ.get("ROBOFIGHT_RUNNER"):
        raise RuntimeError("Missing simulator socket")
    trip = run("travel", world=initial(), files={"main.py": "robot.move(3)"})
    assert trip["arrived"]
    fight = run(
        "play", designs=[spec(), spec("nova", DUMMY)], mode="duel", seed=41, series=True
    )
    assert not any(any(r["faults"]) for r in fight["rounds"])
    for code in ("import os", "while True:\n    pass"):
        result = run("travel", world=initial(), files={"main.py": code})
        assert result["error"]
    print("Runner ready. Movement, combat, import restrictions and loop limits passed.")


if __name__ == "__main__":
    main()
