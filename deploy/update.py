"""Pull only a successful main push from the official GitHub Actions workflow."""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

REPO = "HansTydecks/RoboFight"
ORIGIN = "https://github.com/" + REPO + ".git"
URL = (
    "https://api.github.com/repos/"
    + REPO
    + "/actions/workflows/ci.yml/runs?branch=main&event=push&status=success&per_page=1"
)


def approved(data):
    runs = data["workflow_runs"]
    if not runs:
        raise RuntimeError("No successful main deployment available")
    run = runs[0]
    sha = run["head_sha"]
    if not (
        run["head_branch"] == "main"
        and run["event"] == "push"
        and run["conclusion"] == "success"
        and run["status"] == "completed"
        and run["path"] == ".github/workflows/ci.yml"
        and run["head_repository"]["full_name"].lower() == REPO.lower()
        and re.fullmatch("[a-f0-9]{40}", sha)
    ):
        raise RuntimeError("Unexpected GitHub workflow response")
    return sha


def latest():
    request = Request(
        URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "RoboFight-deployer",
        },
    )
    with urlopen(request, timeout=30) as response:
        return approved(json.load(response))


def execute(*args):
    subprocess.run(args, check=True)


def git(*args):
    return subprocess.check_output(["git", *args], text=True, timeout=90).strip()


def switch(sha):
    execute("git", "switch", "--detach", sha)


def launch():
    execute("bash", "deploy/start.sh")


def deploy(sha, state, force=False):
    previous = state.read_text().strip() if state.exists() else None
    if previous == sha and not force:
        print("Already deployed", sha[:12])
        return
    if git("remote", "get-url", "origin") != ORIGIN:
        raise RuntimeError("Unexpected deployment remote")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("Local edits detected. Refusing to overwrite them.")
    if previous and git("rev-parse", "HEAD") != previous:
        raise RuntimeError("VPS checkout changed outside the updater")
    git("fetch", "--no-tags", "origin", "refs/heads/main")
    git("merge-base", "--is-ancestor", sha, "FETCH_HEAD")
    if previous:
        git("merge-base", "--is-ancestor", previous, sha)
    if git("rev-parse", "HEAD") != sha:
        switch(sha)
    try:
        launch()
    except Exception:
        if previous and previous != sha:
            print("Deployment failed. Restoring previous release", previous, flush=True)
            switch(previous)
            launch()
        raise
    temp = state.with_suffix(".tmp")
    temp.write_text(sha + "\n")
    temp.replace(state)
    print("Deployed", sha, flush=True)


def main():
    import fcntl

    os.umask(0o077)
    os.chdir(Path(__file__).resolve().parents[1])
    os.environ["GIT_TERMINAL_PROMPT"] = "0"
    with open(".git/robofight-lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = Path(".git/robofight-live")
        candidate = latest()
        failed = Path(".git/robofight-failed")
        manual = "--retry" in sys.argv
        if (
            not manual
            and failed.exists()
            and failed.read_text().strip() == candidate
            and time.time() - failed.stat().st_mtime < 3600
        ):
            raise RuntimeError(
                "Previous deployment failed. Retry with --retry or wait one hour."
            )
        try:
            deploy(candidate, state, manual)
        except Exception:
            failed.write_text(candidate + "\n")
            raise
        failed.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
