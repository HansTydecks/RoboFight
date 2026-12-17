"""Exercise release gating and the exact Git checkout/rollback sequence."""

import subprocess

import pytest

from deploy import update


def test_gate():
    run = dict(
        head_branch="main",
        event="push",
        conclusion="success",
        status="completed",
        path=".github/workflows/ci.yml",
        head_repository={"full_name": update.REPO},
        head_sha="a" * 40,
    )
    assert update.approved({"workflow_runs": [run]}) == "a" * 40
    for field, bad in (
        ("head_branch", "dev"),
        ("event", "pull_request"),
        ("conclusion", "failure"),
        ("status", "in_progress"),
        ("head_repository", {"full_name": "another/fork"}),
        ("head_sha", "not-a-sha"),
        ("path", "other.yml"),
    ):
        with pytest.raises(RuntimeError):
            update.approved({"workflow_runs": [{**run, field: bad}]})


def test_update_and_rollback(tmp_path, monkeypatch):
    def git(*args):
        return subprocess.check_output(["git", *args], text=True).strip()

    origin = tmp_path / "source"
    vps = tmp_path / "vps"
    origin.mkdir()
    monkeypatch.chdir(origin)
    git("init", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "ci@example.org")
    commits = []
    for n in range(3):
        (origin / "code").write_text(str(n))
        git("add", "code")
        git("commit", "-m", str(n))
        commits.append(git("rev-parse", "HEAD"))
    git("clone", str(origin), str(vps))
    monkeypatch.chdir(vps)
    monkeypatch.setattr(update, "ORIGIN", git("remote", "get-url", "origin"))
    git("switch", "--detach", commits[0])
    state = vps / ".git" / "live"
    applied = []

    def launch():
        version = (vps / "code").read_text()
        applied.append(version)
        if version == "2":
            raise RuntimeError("health check failed")

    monkeypatch.setattr(update, "launch", launch)
    for sha in [commits[0], commits[1], commits[1]]:
        update.deploy(sha, state)
    assert applied == ["0", "1"]
    with pytest.raises(RuntimeError):
        update.deploy(commits[2], state)
    assert applied == ["0", "1", "2", "1"]
    assert git("rev-parse", "HEAD") == state.read_text().strip() == commits[1]
    with pytest.raises(subprocess.CalledProcessError):
        update.deploy(commits[0], state)
    (vps / "code").write_text("private change")
    with pytest.raises(RuntimeError, match="Local edits"):
        update.deploy(commits[2], state)
    assert (vps / "code").read_text() == "private change"
