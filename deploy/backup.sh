#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
mkdir -p backups
file=$(mktemp backups/game-$(date -u +%Y%m%d-%H%M%S)-XXXXXX)
docker compose exec -T api python -c '
import os, sqlite3, sys, tempfile, shutil
with tempfile.TemporaryDirectory(dir="/data") as d:
    name = d + "/game.db"
    db = sqlite3.connect("file:" + os.environ["ROBOFIGHT_DB"] + "?mode=ro", uri=True)
    backup = sqlite3.connect(name)
    db.backup(backup)
    assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    backup.close()
    with open(name, "rb") as f:
        shutil.copyfileobj(f, sys.stdout.buffer)
' > "$file"
test -s "$file"
mv "$file" "$file.db"
echo "Verified backup: $file.db"
