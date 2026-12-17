from pathlib import Path

import pytest

from robofight.lab import build, compete

BOTS = Path(__file__).parents[1] / "web/bots"
BOLT = (BOTS / "bolt.py").read_text(encoding="utf8")
NOVA = (BOTS / "nova.py").read_text(encoding="utf8")
WAIT = "def update(robot): robot.wait()"


def test_no_python_no_match():
    assert "error" in compete("")
    assert "error" in compete(BOLT, "custom", "")
    assert compete("def update(robot):\n    robot.xyz()")["line"] == 2


def test_build_budget():
    with pytest.raises(ValueError):
        build('BUILD = {"chassis":"scout","weapons":["laser","railgun"]}')
    assert build(NOVA)["loadout"]["chassis"] == "scout"


def test_series_mirrors_spawns_and_is_repeatable():
    result = compete(BOLT, "custom", NOVA, mode="series")
    assert result == compete(BOLT, "custom", NOVA, mode="series")
    assert len(result["rounds"]) == 6
    for a, b in zip(result["rounds"][::2], result["rounds"][1::2]):
        assert a["arena"] == b["arena"]
        assert a["frames"][0]["bots"][0]["x"] == b["frames"][0]["bots"][1]["x"]
        assert a["frames"][0]["bots"][0]["y"] == b["frames"][0]["bots"][1]["y"]


def test_decisions_are_exclusively_code_driven():
    idle = compete(WAIT, "custom", WAIT, arena="trainingsplatz")
    assert idle["draws"] == 1
    assert all(f["actions"] == ["wait", "wait"] for f in idle["rounds"][0]["frames"][1:])
    assert compete(BOLT, "custom", WAIT, arena="trainingsplatz")["wins"] == 1


def test_cup():
    r = compete(BOLT, mode="cup")
    assert r["wins"] + r["draws"] + r["losses"] == 10
    assert r["points"] == r["wins"]*3 + r["draws"]
    assert 0 < r["points"] < 30
