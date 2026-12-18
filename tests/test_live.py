import os

os.environ["ROBOFIGHT_INPROCESS"] = "1"
os.environ["ROBOFIGHT_NO_STATIC"] = "1"
os.environ["ROBOFIGHT_PBKDF2_ROUNDS"] = "1000"
import pytest
from fastapi.testclient import TestClient

from server import arena_live as a
from server import game, journey
from server.app import create_app
from server.worker_live import run


@pytest.fixture
def client():
    with TestClient(create_app(":memory:")) as c:
        yield c


def auth(c, name, **extra):
    resp = c.post(
        "/api/auth/register", json=dict(username=name, password="testpass", **extra)
    )
    return {"Authorization": "Bearer " + resp.json()["token"]}


def act(c, h, op, source=a.START, status=200, **opts):
    rev = c.get("/api/game", headers=h).json()["player"]["rev"]
    data = dict(rev=rev, action=op, project="bolt.duel", files={"main.py": source})
    r = c.post("/api/play", headers=h, json={**data, **opts})
    assert r.status_code == status, r.text[:300]
    return r.json()


def test_world():
    w = journey.initial()

    def move(code):
        return run("travel", world=w, files={"main.py": code})

    assert move("robot.move(2)\n1/0")["error"]["at"] == ["main.py", 2]
    assert w["pos"] == [2, 0, 0]
    retry = move("robot.move()")
    assert not retry["arrived"]
    assert retry["frames"][0]["bots"][0][:3] == [0, 0, 0]
    assert w["pos"] == [1, 0, 0] and w["steps"] == 1
    assert move("robot.move(3)")["arrived"]
    for i in range(1, len(journey.STORY)):
        if w["pending"]:
            journey.advance(w)
        x, y, d = w["pos"]
        steps = []
        while (x, y) != journey.STORY[i][-2:]:
            for delta in (0, -1, 1):
                u, v = journey.DIR[(d + delta) % 4]
                if (x + u, y + v) in journey.layout(i):
                    d = (d + delta) % 4
                    if delta:
                        steps.append(
                            "robot.turn_right()" if delta > 0 else "robot.turn_left()"
                        )
                    x += u
                    y += v
                    steps.append("robot.move()")
                    break
            assert len(steps) < 50
        assert move("\n".join(steps))["arrived"]
    journey.advance(w)
    assert w["complete"]


@pytest.mark.parametrize("mode", a.MODES)
def test_modes(mode):
    series = a.play([a.spec(), a.spec("nova", a.RIVAL)], mode, 26, series=True)
    rounds = series["rounds"]
    assert len(rounds) in (2, 3)
    assert len({r["arena"] for r in rounds}) == len(rounds)
    assert all(r["mode"] == mode and not any(r["faults"]) for r in rounds)
    assert all("files" not in d for r in rounds for d in r["designs"])


def test_overtime():
    idle = a.spec(code="def update(robot): robot.stop()")
    frames = a.play([idle, idle], "duel", 3, limit=1)["rounds"][0]["frames"]
    assert frames[-1]["radius"] < 7


def test_account(client):
    c = client
    assert c.get("/api/game").status_code == 401
    h = auth(c, "Pixel")
    r = act(c, h, "travel", "robot.move(3)")
    assert r["player"]["world"]["pending"]
    assert r["player"]["skills"]["Navigation"] == 1
    r = act(c, h, "boss", a.INTRO.replace("pass", "robot.shoot()"))
    assert r["player"]["world"]["stage"] == 1
    assert r["reward"]["xp"] > 1
    act(c, h, "save", status=409, rev=0)
    act(c, h, "submit", status=400)
    act(c, h, "ranked", status=400, league="open")
    act(c, h, "exam", status=400)


def test_leagues(client, monkeypatch):
    c = client
    h = auth(c, "Orion")
    h2 = auth(c, "Pluto")
    files = {
        "main.py": "import util\ndef update(robot):\n    util.fahre(robot)",
        "util.py": a.START.replace("update", "fahre"),
    }
    for who in (h, h2):
        test = act(c, who, "exam", files=files, shared=["util.py"])
        assert test["player"]["qualified"], test["checks"]
        r = act(c, who, "submit", files=files, shared=["util.py"])
    vid = r["version"]
    act(c, h2, "save", files={**files, "util.py": "assert False"}, shared=["util.py"])
    assert c.get("/api/history/" + str(vid), headers=h2).json() == files
    assert c.get("/api/history/" + str(vid), headers=h).status_code == 404
    r = act(c, h, "ranked")
    assert all(not any(rd["faults"]) for rd in r["match"]["rounds"])
    board = c.get("/api/board", headers=h).json()
    assert len(board["rows"]) == 2 and sorted(r["games"] for r in board["rows"]) == [
        0,
        1,
    ]
    assert next(r for r in board["rows"] if not r["mine"])["rating"] == 1000
    assert "Orion" not in str(board)
    week = game.week()
    monkeypatch.setattr(game, "week", lambda: week + 1)
    act(c, h, "ranked", status=400, week=week)
    assert act(c, h, "weekly", week=week)["version"]
    assert c.get(f"/api/board?week={week}", headers=h).json() == board


def test_class(client):
    c = client
    t = auth(c, "Prof", role="teacher")
    cl = c.post("/api/classes", headers=t, json={"name": "7a"}).json()
    path = f"/api/classroom/{cl['id']}"
    data = {"username": "Pip", "password": "geheim"}
    assert c.post(path + "/students", headers=t, json=data).status_code == 200
    assert len(c.get(path, headers=t).json()["students"]) == 1
    other = auth(c, "Else")
    assert c.get(path, headers=other).status_code == 403
    today = str(game.today())
    assert (
        c.post(
            path, headers=t, json=dict(start=today, end=today, mode="race", model="io")
        ).status_code
        == 200
    )
    assert c.get("/api/board?scope=class", headers=other).status_code == 400
    c.post("/api/classes/join", headers=other, json={"code": cl["code"]})
    assert (
        c.get("/api/board?scope=class", headers=other).json()["task"]["model"] == "io"
    )


def test_rewards_and_mastery():
    s = game.fresh()
    files = {"main.py": "robot.move()"}
    bonus = game.reward(s, "bolt", "story", files, False)
    assert bonus["bolts"] > game.reward(s, "bolt", "story", files, False)["bolts"]
    assert s["daily"]["unique"] == 1
    for i in [2, 3]:
        game.reward(
            s, "bolt", "story", {"main.py": f"robot.move({i})"}, True, arrival=True
        )
    assert s["concepts"]["Befehle"] == 2
    game.reward(s, "bolt", "story", {"main.py": "robot.move(10)"}, False)
    assert s["concepts"]["Befehle"] == 1
    assert s["skills"]["Zuverlässigkeit"] == 2
    s["bolts"] = 200
    with pytest.raises(ValueError):
        game.equip(s, "bolt", "repair")
    game.equip(s, "bolt", "armor")
    game.equip(s, "bolt", "repair")
    assert game.build(s, "bolt", files)["upgrades"] == ["armor", "repair"]
    assert game.build(s, "bolt", files, [])["upgrades"] == []


def test_private_teamwork(client):
    c = client
    h = auth(c, "TeamA")
    h2 = auth(c, "TeamB")
    act(c, h, "train", mode="boss", partner=True, status=400)
    act(c, h2, "partner", mode="boss")
    r = act(c, h, "train", mode="boss", partner=True)["match"]["rounds"][0]
    assert len(r["designs"]) == 3
    assert "files" not in r["designs"][2]
    assert "TeamB" not in str(r["designs"])
    act(c, h2, "withdraw")
    act(c, h, "train", mode="boss", partner=True, status=400)


def test_libraries_and_debug(client):
    c = client
    h = auth(c, "Script")
    files = {
        "main.py": "import weg\nrobot.move(weg.hin())",
        "weg.py": "def hin():\n    return 2",
        "tests.py": "import weg\nassert weg.hin()==2",
    }
    r = act(c, h, "test", files=files, shared=["weg.py"])
    assert r["test"]["trace"] and not r["test"]["error"]
    result = act(c, h, "travel", files=files, shared=["weg.py"], debug=True)
    assert result["travel"]["world"]["pos"] == [2, 0, 0]
    assert result["player"]["libs"] == {"weg.py": files["weg.py"]}
    for code in ["import os", "while True:\n    pass", "robot.__class__"]:
        r = act(c, h, "travel", source=code)
        assert r["travel"]["error"] and r["travel"]["world"]["pos"] == [0, 0, 0]


def test_ranked_class_and_open(client):
    c = client
    t = auth(c, "Direktion", role="teacher")
    cl = c.post("/api/classes", headers=t, json={"name": "Testklasse"}).json()
    day = str(game.today())
    c.post(
        f"/api/classroom/{cl['id']}",
        headers=t,
        json=dict(start=day, end=day, mode="zone", model="io", upgrades=["armor"]),
    )
    for name in ("Keks", "Maus"):
        h = auth(c, name, class_code=cl["code"])
        act(c, h, "submit", scope="class", status=400)
        act(c, h, "exam", source=a.START.replace("ziel", "target"))
        act(c, h, "submit", scope="class")
        act(c, h, "submit", scope="class", league="open")
    for league, model in [("code", "io"), ("open", "bolt")]:
        r = act(c, h, "ranked", scope="class", league=league)["match"]
        assert all(
            rnd["mode"] == "zone" and all(d["model"] == model for d in rnd["designs"])
            for rnd in r["rounds"]
        )
    assert c.get("/api/board", headers=h).json()["rows"] == []


def test_migration_calendar_and_thresholds(monkeypatch):
    s = game.fresh()
    s.update(xp=175, bolts=12, drafts={"bolt.duel": {"main.py": a.START}})
    game.upgrade(s)
    assert s["passedIntro"] and s["legacy"]
    assert game.login_bonus(s) == 8
    game.upgrade(s)
    assert game.login_bonus(s) == 0
    assert s["days"] == 1 and s["bolts"] == 20
    s["trophies"] = 90
    monkeypatch.setattr(game, "today", lambda: game.EPOCH + game.timedelta(days=5001))
    assert game.login_bonus(s) == 12 and s["trophies"] == 90
    assert s["drafts"]["bolt.duel"]["main.py"] == a.START
    stats = dict(damage=100, spent=60, travel=15, points=2, hp=78)
    r = game.reward(
        s, "bolt", "duel", s["drafts"]["bolt.duel"], True, True, stats=stats
    )
    assert game.QUESTS["hurt"][0] in r["messages"]
    assert (
        game.QUESTS["hurt"][0]
        not in game.reward(
            s, "bolt", "duel", s["drafts"]["bolt.duel"], True, True, stats=stats
        )["messages"]
    )


def test_modules_and_programming_league():
    s = game.fresh()
    s["bolts"] = 500
    files = {
        "main.py": "def update(robot):\n    robot.move_forward()\n    robot.shoot()"
    }
    base = game.build(s, "bolt", files)
    for k in ("shell", "cannon", "battery", "scout"):
        game.equip(s, "bolt", k)
    heavy = game.build(s, "bolt", files)
    assert heavy["mass"] > base["mass"] and heavy["capacity"] == 160
    assert "parts" not in game.build(s, "bolt", files, [])

    def duel(d):
        return a.play([d, a.spec("nova", a.DUMMY)], "duel", 34, limit=5, intro=True)[
            "rounds"
        ][0]

    assert (
        0
        < duel(heavy)["frames"][8]["bots"][0][0]
        < duel(base)["frames"][8]["bots"][0][0]
    )
    assert duel(heavy)["stats"]["damage"] == 0
    heavy["files"] = {
        "main.py": files["main.py"].replace(
            "robot.shoot()",
            "if robot.installed('plasma') and robot.ready('plasma'):\n        robot.plasma()",
        )
    }
    assert duel(heavy)["stats"]["damage"] > 0
    game.equip(s, "bolt", "cannon")
    assert heavy["parts"]["weapon"] == "cannon" and "weapon" not in s["parts"]["bolt"]
    assert s["bolts"] == 300


def test_social_privacy_and_limits(client):
    c = client
    h = auth(c, "Mars")
    h2 = auth(c, "Juno")
    h3 = auth(c, "Callisto")

    def social(who, action="view", **data):
        r = c.post("/api/social", headers=who, json=dict(action=action, **data))
        assert r.status_code == 200, r.text
        return r.json()

    code = social(h2)["code"]
    social(h, "request", code=code)
    guest = social(h2)["contacts"][0]["id"]
    social(h2, "accept", target=guest)
    peer = social(h)["contacts"][0]["id"]
    social(h, "create")
    social(h, "invite", target=peer)
    assert len(social(h2, "join", target=guest)["team"]) == 2
    act(c, h2, "share")
    act(c, h3, "friendly", target=peer, status=400)
    before = c.get("/api/game", headers=h2).json()["player"]
    for _ in range(2):
        act(c, h, "friendly", target=peer, debug=True)
    view = social(h2)
    assert len(view["recent"]) == 2
    url = "/api/defense/" + str(view["recent"][0]["id"])
    assert c.get(url, headers=h3).status_code == 404
    replay = c.get(url, headers=h2).json()["rounds"][0]
    assert not replay["trace"] and "files" not in replay["designs"][0]
    assert "output" not in replay["frames"][0]
    assert (
        c.get("/api/game", headers=h2).json()["player"]["bolts"] == before["bolts"] + 5
    )
    assert c.get("/api/game", headers=h2).json()["bonus"] == 0
    social(h2, "unshare")
    act(c, h, "friendly", target=peer, status=400)
    social(h2, "block", target=guest)
    assert not social(h)["contacts"]


def test_day_bonus_and_duplicate_purchase(client):
    c = client
    h = auth(c, "Bright")
    data = c.get("/api/game", headers=h).json()
    assert data["bonus"] == 8 and c.get("/api/game", headers=h).json()["bonus"] == 0
    act(c, h, "train")
    current = c.get("/api/game", headers=h).json()["player"]
    assert current["bolts"] >= 24
    act(c, h, "equip", item="amber")
    act(c, h, "equip", rev=current["rev"], item="amber", status=409)
    assert (
        c.get("/api/game", headers=h).json()["player"]["bolts"] == current["bolts"] - 24
    )


def test_practice_keeps_current_progress(client):
    c = client
    h = auth(c, "Mira")
    act(c, h, "travel", "robot.move(3)", project="world.0")
    act(c, h, "boss", a.INTRO.replace("pass", "robot.shoot()"), project="intro")
    before = c.get("/api/game", headers=h).json()["player"]
    assert act(c, h, "tutorial", "robot.move(3)")["travel"]["arrived"]
    assert (
        act(c, h, "tutorialFight", a.INTRO.replace("pass", "robot.shoot()"))["match"][
            "winner"
        ]
        == 0
    )
    assert c.get("/api/game", headers=h).json()["player"] == before


def test_retry_from_saved_map_start(client):
    c = client
    h = auth(c, "Retry")
    act(c, h, "travel", "robot.move(3)", project="world.0")
    act(c, h, "boss", a.INTRO.replace("pass", "robot.shoot()"), project="intro")
    code = "robot.move(2)\nrobot.turn_left()\nrobot.move(2)"
    first = act(c, h, "travel", code, project="world.1")
    assert first["travel"]["collected"] > 0
    saved = c.get("/api/game", headers=h).json()
    assert saved["mapStart"] == [3, 0, 0]
    assert saved["player"]["world"]["pos"] == [5, -2, 3]
    assert saved["player"]["drafts"]["world.1"]["main.py"] == code
    retry = act(c, h, "travel", code, project="world.1", debug=True)
    assert retry["travel"]["collected"] == 0
    assert (
        retry["travel"]["frames"][0]["chips"] == first["travel"]["frames"][0]["chips"]
    )
    assert retry["travel"]["frames"][0]["bots"][0][:3] == [3, 0, 0]
    assert retry["player"]["world"]["pos"] == [5, -2, 3]
    done = act(
        c, h, "travel", code + "\nrobot.turn_right()\nrobot.move(3)", project="world.1"
    )
    assert done["travel"]["arrived"] and done["mapStart"] == [8, -2, 0]
    assert done["player"]["world"]["stage"] == 2
