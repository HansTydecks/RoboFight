import sys

import pytest
from fastapi.testclient import TestClient

from server import app, worker_live


@pytest.fixture
def production(monkeypatch, tmp_path):
    monkeypatch.delenv("ROBOFIGHT_INPROCESS", raising=False)
    monkeypatch.setenv("ROBOFIGHT_PRODUCTION", "1")
    monkeypatch.setenv("ROBOFIGHT_RUNNER", "/ipc/runner.sock")
    monkeypatch.setenv("ROBOFIGHT_TEACHER_KEY", "t" * 36)
    monkeypatch.setattr(app, "PBKDF2_ROUNDS", 200000)
    with TestClient(app.create_app(str(tmp_path / "game.db"))) as client:
        yield client


def test_production_cannot_switch_to_local(production, monkeypatch):
    monkeypatch.setenv("ROBOFIGHT_INPROCESS", "1")
    with pytest.raises(RuntimeError):
        app.create_app(":memory:")
    with pytest.raises(ValueError):
        worker_live.run("test", files={"tests.py": "assert True"})


def test_limits(production):
    c = production
    assert c.post("/api/play", content=b"x" * 512001).status_code == 413
    assert c.get("/api/arena/leaderboard").status_code == 404
    for _ in range(60):
        assert c.post("/api/auth/login", json={}).status_code == 422
    assert c.post("/api/auth/login", json={}).status_code == 429


def test_recovery_and_delete(production):
    c = production
    data = {"username": "Orbital", "password": "testing123"}
    assert (
        c.post("/api/auth/register", json=dict(data, role="teacher")).status_code == 403
    )
    registered = c.post("/api/auth/register", json=data).json()
    auth = {"Authorization": "Bearer " + registered["token"]}
    assert (
        c.post(
            "/api/play",
            headers=auth,
            json=dict(
                action="save", rev=0, project="test", files={"main.py": "robot.move()"}
            ),
        ).status_code
        == 200
    )
    assert (
        c.post("/api/auth/delete", headers=auth, json={"password": "bad"}).status_code
        == 403
    )
    code = c.post("/api/auth/key", headers=auth, json=data).json()["code"]
    body = dict(username=data["username"], code=code, new_password="newpassword")
    assert c.post("/api/auth/recover", json=body).status_code == 200
    assert c.post("/api/auth/recover", json=body).status_code == 403
    assert c.get("/api/game", headers=auth).status_code == 401
    assert c.post("/api/auth/login", json=data).status_code == 401
    data["password"] = body["new_password"]
    token = c.post("/api/auth/login", json=data).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    assert (
        c.post(
            "/api/auth/password",
            headers=auth,
            json=dict(data, new_password="changedagain"),
        ).status_code
        == 200
    )
    assert c.get("/api/game", headers=auth).status_code == 401
    data["password"] = "changedagain"
    token = c.post("/api/auth/login", json=data).json()["token"]
    auth = {"Authorization": "Bearer " + token}
    assert c.post("/api/auth/delete", headers=auth, json=data).status_code == 200
    for table in ("users", "sessions", "players", "recovery"):
        assert not c.app.state.db.q("SELECT * FROM " + table)


@pytest.mark.skipif(sys.platform != "linux", reason="Linux worker")
def test_restricted_linux_worker():
    from server.journey import initial

    job = dict(
        kind="travel",
        args=dict(
            world=initial(),
            files={"main.py": "import math\nrobot.move(math.floor(3.2))"},
        ),
    )
    assert worker_live.isolated(job, restricted=True)["arrived"]


def test_restore(tmp_path, production):
    from server.restore import restore
    import sqlite3
    import io

    c = production
    c.post("/api/auth/register", json={"username": "Saved", "password": "testing123"})
    target = tmp_path / "restored.db"
    with (tmp_path / "game.db").open("rb") as stream:
        restore(stream, target)
    with pytest.raises(ValueError):
        restore(io.BytesIO(b""), target)
    db = sqlite3.connect(target)
    assert db.execute("SELECT username FROM users").fetchone()[0] == "Saved"
    assert db.execute("SELECT count(*) FROM sessions").fetchone()[0] == 0
    db.close()
