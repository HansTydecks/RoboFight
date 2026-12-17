#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
docker compose version >/dev/null
if [[ ! -e .env ]]; then
    contact=${1:-}
    mode=${2:-https}
    if [[ ! $contact =~ ^[a-zA-Z0-9._+-]+@[a-zA-Z0-9.-]+$ || ! $mode =~ ^(https|proxy)$ ]]; then
        echo 'Usage: bash deploy/start.sh your-contact@example.org [https|proxy]' >&2
        exit 2
    fi
    key=$(openssl rand -hex 32)
    ( set -o noclobber
      printf 'COMPOSE_FILE=compose.yaml:compose.%s.yaml\nROBOFIGHT_TEACHER_KEY=%s\nROBOFIGHT_CONTACT=%s\n' "$mode" "$key" "$contact" > .env )
fi
chmod 600 .env
docker compose config --quiet
if grep -q 'compose.https.yaml' .env && [[ -z $(docker compose ps -q --status running caddy) ]] && command -v ss >/dev/null; then
    if [[ -n $(ss -H -ltn '( sport = :80 or sport = :443 )') ]]; then
        echo 'Ports 80/443 already in use. Keep the existing web server and change compose.https.yaml to compose.proxy.yaml in .env.' >&2
        exit 1
    fi
fi
if [[ -n $(docker compose ps -q --status running api) ]]; then
    bash deploy/backup.sh
fi
docker compose build --pull
docker compose up -d --wait --wait-timeout 150 runner api
docker compose exec -T api python -m server.smoke
docker compose up -d --wait --wait-timeout 150
if grep -q 'compose.https.yaml' .env; then
    docker compose exec -T caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile
    echo 'Check https://robo.tinfo.space/api/health after DNS and certificate issuance.'
else
    echo 'Forward robo.tinfo.space to http://127.0.0.1:8787 via the existing HTTPS proxy.'
fi
echo 'The teacher key is stored in .env. Keep this file private.'
