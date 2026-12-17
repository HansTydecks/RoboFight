"""Connect the installed RoboFight API to the shared Docker Caddy."""

import json
import re
import subprocess
from pathlib import Path

EDGE = "adnh-edge-caddy-1"
NETWORK = "robofight_default"
HOST = "robo.tinfo.space"
API = "robofight-api-1"
TAG = "robofight-tinfo"


def run(*args, data=None):
    return subprocess.check_output(args, input=data, text=True, timeout=30)


def main():
    edge = json.loads(run("docker", "inspect", EDGE))[0]
    pid = edge["State"]["Pid"]
    if pid <= 1 or edge["HostConfig"]["NetworkMode"] == "host":
        raise RuntimeError("Expected running Docker edge with isolated network")

    path = "http://localhost:2019/config/apps/http/servers"
    curl = [
        "nsenter",
        "-t",
        str(pid),
        "-n",
        "curl",
        "-4",
        "--noproxy",
        "*",
        "--max-time",
        "15",
        "-fsS",
    ]
    response = run(*curl, "-i", path)
    headers, body = response.split("\n\n", 1)
    servers = json.loads(body)
    targets = [name for name, cfg in servers.items() if ":443" in cfg.get("listen", [])]
    if len(targets) != 1:
        raise RuntimeError("Expected exactly one Caddy HTTPS server on :443")
    name = targets[0]
    routes = servers[name]["routes"]
    installed = any(
        r.get("@id") == TAG and r.get("match") == [{"host": [HOST]}] for r in routes
    )
    if not installed and (HOST in body or TAG in body):
        raise RuntimeError("Existing RoboFight configuration found. No changes made.")
    if NETWORK not in edge["NetworkSettings"]["Networks"]:
        args = ["docker", "network", "connect"]
        if "--gw-priority" in run(*args, "--help"):
            args.extend(["--gw-priority", "-1"])
        run(*args, NETWORK, edge["Id"])
    health = run(
        "docker",
        "exec",
        edge["Id"],
        "wget",
        "-qO-",
        "-T",
        "8",
        f"http://{API}:8000/api/health",
    )
    if json.loads(health).get("server") != "robofight":
        raise RuntimeError("Unexpected upstream")
    if installed:
        print("RoboFight route already active.")
        return
    etag = re.search(r"^etag: (.+)$", headers, re.I | re.M)
    if not etag:
        raise RuntimeError("Caddy did not provide a configuration ETag")
    site = (
        Path(__file__)
        .with_name("Caddyfile")
        .read_text()
        .replace("api:8000", API + ":8000")
    )
    adapted = json.loads(
        run(
            "docker",
            "exec",
            "-i",
            edge["Id"],
            "caddy",
            "adapt",
            "--config",
            "-",
            "--adapter",
            "caddyfile",
            data=site,
        )
    )
    (route,) = adapted["apps"]["http"]["servers"]["srv0"]["routes"]
    if route.get("match") != [{"host": [HOST]}]:
        raise RuntimeError("Invalid host matcher")
    route["@id"] = TAG
    run(
        *curl,
        "-X",
        "PUT",
        "-H",
        "If-Match: " + etag[1],
        "-H",
        "Content-Type: application/json",
        "--data-binary",
        "@-",
        path + "/" + name + "/routes/0",
        data=json.dumps(route),
    )
    print("Added RoboFight HTTPS route.")


if __name__ == "__main__":
    main()
