#!/usr/bin/env bash
# First-time setup. Install only on a VPS you administer.
set -euo pipefail
umask 077
if [[ $EUID -ne 0 ]]; then echo "Run this installer as root." >&2; exit 1; fi
cd /
source /etc/os-release
case "$ID" in
    debian|ubuntu) ;;
    *) echo 'This automated installer supports Debian or Ubuntu with systemd.' >&2; exit 1 ;;
esac
test -d /run/systemd/system || { echo 'systemd is required.' >&2; exit 1; }
home=/opt/robofight
if [[ -e "$home" && ! -f "$home/.git/robofight-managed" ]]; then
    echo "$home already exists. Existing files are left untouched." >&2
    exit 1
fi
export DEBIAN_FRONTEND=noninteractive
if ! (for cmd in curl python3 git ss openssl; do command -v "$cmd" >/dev/null || exit 1; done); then
    apt-get update
    apt-get install -y --no-install-recommends ca-certificates curl python3 git iproute2 openssl
fi
if ! command -v docker >/dev/null; then
    if command -v containerd >/dev/null || command -v podman >/dev/null; then
        echo 'A container runtime is already present. Install Docker with Compose alongside your existing services first.' >&2
        exit 1
    fi
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
    chmod 0644 /etc/apt/keyrings/docker.asc
    printf 'Types: deb\nURIs: https://download.docker.com/linux/%s\nSuites: %s\nComponents: stable\nArchitectures: %s\nSigned-By: /etc/apt/keyrings/docker.asc\n' \
        "$ID" "${UBUNTU_CODENAME:-$VERSION_CODENAME}" "$(dpkg --print-architecture)" > /etc/apt/sources.list.d/docker.sources
    chmod 0644 /etc/apt/sources.list.d/docker.sources
    apt-get update
    apt-get install -y --no-remove docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    systemctl enable --now docker
fi
docker compose version
docker info >/dev/null
if [[ ! -e "$home" ]]; then
    if [[ -n $(docker ps -aq --filter label=com.docker.compose.project=robofight) ]] ||
        docker volume inspect robofight_players >/dev/null 2>&1; then
        echo 'An existing RoboFight stack or database was found. Refusing to take it over.' >&2
        exit 1
    fi
    sha=$(curl -fsSL --retry 3 'https://api.github.com/repos/HansTydecks/RoboFight/actions/workflows/ci.yml/runs?branch=main&event=push&status=success&per_page=1' |
        python3 -c 'import json,sys; print(json.load(sys.stdin)["workflow_runs"][0]["head_sha"])')
    [[ $sha =~ ^[a-f0-9]{40}$ ]]
    git clone --no-checkout --single-branch --branch main --no-tags https://github.com/HansTydecks/RoboFight.git "$home"
    cd "$home"
    git merge-base --is-ancestor "$sha" origin/main
    git switch --detach "$sha"
    test -f deploy/update.py
    touch .git/robofight-managed
fi
cd "$home"
if [[ ! -e .env ]]; then
    contact=${1:-}
    if [[ -z $contact ]]; then read -r -p "Public support email for the game's contact page: " contact </dev/tty; fi
    if [[ ! $contact =~ ^[a-zA-Z0-9._+-]+@[a-zA-Z0-9.-]+$ ]]; then
        echo 'Please rerun with a valid public contact email.' >&2; exit 2
    fi
    mode=https
    if [[ -n $(ss -H -ltn '( sport = :80 or sport = :443 )') ]]; then
        mode=proxy
        echo 'Existing web server detected. Keeping its ports and using loopback proxy mode.'
    fi
    key=$(openssl rand -hex 32)
    ( set -o noclobber
      printf 'COMPOSE_FILE=compose.yaml:compose.%s.yaml\nROBOFIGHT_TEACHER_KEY=%s\nROBOFIGHT_CONTACT=%s\n' "$mode" "$key" "$contact" > .env )
fi
python3 deploy/update.py --retry
cat > /etc/systemd/system/robofight-update.service <<'UNIT'
[Unit]
Description=Install a tested RoboFight main commit
After=network-online.target docker.service
Wants=network-online.target
Requires=docker.service

[Service]
Type=oneshot
WorkingDirectory=/opt/robofight
ExecStart=/usr/bin/python3 /opt/robofight/deploy/update.py
UMask=0077
TimeoutStartSec=45min
UNIT
cat > /etc/systemd/system/robofight-update.timer <<'UNIT'
[Unit]
Description=Check GitHub for successful RoboFight builds

[Timer]
OnBootSec=2min
OnUnitInactiveSec=3min
AccuracySec=15s
Unit=robofight-update.service

[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now robofight-update.timer
systemctl is-active --quiet robofight-update.timer
echo "Automatic updates enabled. Installed commit: $(cat .git/robofight-live)"
if grep -q 'compose.proxy.yaml' .env; then
    curl -fsS http://127.0.0.1:8787/api/health
    echo
    echo 'Route robo.tinfo.space through your existing HTTPS proxy to http://127.0.0.1:8787.'
else
    echo 'Point DNS host robo at this VPS and allow TCP ports 80 and 443.'
    echo 'Check https://robo.tinfo.space/api/health once DNS resolves.'
fi
echo 'To view your private teacher key run: sudo grep ^ROBOFIGHT_TEACHER_KEY= /opt/robofight/.env'
