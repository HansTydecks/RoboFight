#!/usr/bin/env bash
set -euo pipefail
tmp=$(mktemp -d)
sed 's/robo.tinfo.space/robo.localhost/g' deploy/edge.py > "$tmp/edge.py"
sed 's/robo.tinfo.space/robo.localhost/g' deploy/Caddyfile > "$tmp/Caddyfile"
printf 'existing.localhost {\n respond "original"\n}\n' > "$tmp/original"
edge=adnh-edge-caddy-1
docker run -d --name "$edge" -p 127.0.0.1:9443:443 -v "$tmp/original:/etc/caddy/Caddyfile:ro" caddy:2
trap 'docker rm -f "$edge"' EXIT
check() {
    curl -kfsS --retry 5 --retry-all-errors --resolve "$1:9443:127.0.0.1" "https://$1:9443$2" | grep -F "$3"
}
check existing.localhost / original
sudo python3 "$tmp/edge.py"
sudo python3 "$tmp/edge.py"
check robo.localhost /api/health robofight
check existing.localhost / original
docker exec "$edge" caddy reload --config /etc/caddy/Caddyfile
sudo python3 "$tmp/edge.py"
check robo.localhost /api/health robofight
check existing.localhost / original
