#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
file=${1:?Supply the path to a verified RoboFight SQLite backup}
test -s "$file"
if [[ -n $(docker compose ps -q --status running api) ]]; then
    bash deploy/backup.sh
fi
docker compose stop api
docker compose run --rm --no-deps -T api python -m server.restore < "$file"
docker compose up -d --wait --wait-timeout 150
docker compose exec -T api python -m server.smoke
