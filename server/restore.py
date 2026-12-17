"""Restore a trusted backup with the application stopped."""

import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path


def restore(stream, destination):
    destination = Path(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        source = Path(tmp) / "source.db"
        with source.open("wb") as file:
            shutil.copyfileobj(stream, file)
        db = sqlite3.connect(source)
        try:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Invalid SQLite file")
            tables = {
                r[0]
                for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if (
                not {"users", "players", "sessions", "entries", "classes", "recovery"}
                <= tables
            ):
                raise ValueError("Not a compatible RoboFight backup")
            with db:
                db.execute("DELETE FROM sessions")
                db.execute("DELETE FROM recovery")
            target = sqlite3.connect(destination)
            try:
                db.backup(target)
            finally:
                target.close()
        finally:
            db.close()


if __name__ == "__main__":
    restore(sys.stdin.buffer, os.environ["ROBOFIGHT_DB"])
    print("Restored. Sign in again and create new recovery codes.")
