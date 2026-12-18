"""Build the online server archive with python scripts/standalone.py RoboFight.pyz."""

import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def package(target):
    root = Path(__file__).resolve().parents[1]
    if not (root / "web/vendor/three/build/three.module.min.js").is_file():
        raise SystemExit("Zuerst npm ci ausführen.")
    with ZipFile(target, "w", ZIP_DEFLATED) as out:
        out.write(__file__, "__main__.py")
        for folder in ("server", "web"):
            for path in (root / folder).rglob("*"):
                if (
                    not path.is_file()
                    or "__pycache__" in path.parts
                    or "pyodide" in path.parts
                ):
                    continue
                rel = path.relative_to(root).as_posix()
                if rel.startswith("web/js/") and path.name not in (
                    "editor.js",
                    "icons.js",
                    "ui.js",
                    "sound.js",
                    "game.js",
                    "stage.js",
                ):
                    continue
                if rel.startswith("web/css/") and path.name not in ("game.css","pilot.css"):
                    continue
                if folder == "server" and path.suffix not in (".py", ".txt"):
                    continue
                out.write(path, rel)
        for pkg in ("codemirror", "three"):
            for path in (root / "node_modules" / pkg).glob("LICENSE*"):
                if path.is_file():
                    out.write(path, "licenses/" + pkg + "-" + path.name)


def serve():
    if not all(importlib.util.find_spec(m) for m in ("fastapi", "uvicorn")):
        raise SystemExit(
            "Bitte zuerst installieren: python -m pip install fastapi uvicorn"
        )
    args = sys.argv[1:]
    if not any(a == "--db" or a.startswith("--db=") for a in args):
        args += ["--db", os.getenv("ROBOFIGHT_DB", str(Path.home() / "RoboFight.db"))]
    with tempfile.TemporaryDirectory(prefix="RoboFight-") as tmp:
        with ZipFile(sys.argv[0]) as bundle:
            bundle.extractall(tmp)
        sys.path.insert(0, tmp)
        sys.argv[1:] = args
        from server.__main__ import main

        main()


if __name__ == "__main__":
    if getattr(globals().get("__loader__"), "archive", None):
        sys.exit(serve())
    package(sys.argv[1])
