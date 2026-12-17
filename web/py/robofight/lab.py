"""Local Python bot league. The UI only requests and replays completed matches."""
import ast
import json

from . import data, economy
from .arena import run_match

MAPS = ("werkhalle", "saeulen", "kreuzung")


def build(code, side=0):
    name = ("Bolt", "Nova")[side]
    parts = dict(data.parts()["default_loadout"], paint=("gold", "purple")[side])
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise ValueError(f"{name}, Zeile {exc.lineno}: {exc.msg}") from exc
    for node in tree.body:
        if not isinstance(node, ast.Assign) or not any(
                isinstance(t, ast.Name) and t.id == "BUILD" for t in node.targets):
            continue
        try:
            config = ast.literal_eval(node.value)
            if not isinstance(config, dict) or set(config) - {"chassis", "weapons", "modules"}:
                raise ValueError
            parts.update(config)
            if not isinstance(parts["chassis"], str) or not all(
                    isinstance(parts[k], list) and all(isinstance(v, str) for v in parts[k])
                    for k in ("weapons", "modules")):
                raise ValueError
        except (ValueError, TypeError) as exc:
            raise ValueError(f"{name}, Zeile {node.lineno}: BUILD braucht ein Dictionary mit "
                             "chassis (Text), weapons und modules (Listen).") from exc
    errors = economy.validate_loadout({"inventory": list(data.part_index())}, parts)
    if errors:
        raise ValueError(name + ": " + " ".join(errors))
    return {"name": name, "loadout": parts, "code": code}


def compete(code, opponent="kreisel", rival="", arena="werkhalle", mode="duel"):
    player = build(code)
    if mode == "cup":
        rivals = data.ai_bots()
    elif opponent == "custom":
        rivals = [build(rival, 1)]
    else:
        rivals = [data.ai_bot(opponent)]
    rounds = []
    for index, enemy in enumerate(rivals):
        maps = MAPS if mode == "series" else [MAPS[index % len(MAPS)] if mode == "cup" else arena]
        for field in maps:
            for reverse in range(1 if mode == "duel" else 2):
                rows = data.arena(field)["rows"]
                if reverse:
                    rows = [r.translate(str.maketrans("12", "21")) for r in rows]
                result = run_match([player, enemy], field, seed=17 + index, max_ticks=120, rows=rows)
                for bot in result["bots"]:
                    if bot["error"]:
                        error = bot["error"]
                        return {"error": error["message"], "line": error.get("line"),
                                "side": bot["id"], "name": bot["name"]}
                result["reverse"] = bool(reverse)
                result["outcome"] = {0: "Sieg", 1: "Niederlage", None: "Remis"}[result["winner"]]
                rounds.append(result)
    wins = sum(r["winner"] == 0 for r in rounds)
    draws = sum(r["winner"] is None for r in rounds)
    return {"rounds": rounds, "wins": wins, "draws": draws, "losses": len(rounds)-wins-draws,
            "points": 3*wins + draws, "maximum": len(rounds)*3}


def compete_json(args):
    try:
        return json.dumps(compete(**json.loads(args)))
    except ValueError as exc:
        return json.dumps({"error": str(exc)})
