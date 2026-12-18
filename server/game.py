"""Account progression and rotating, reproducible challenge definitions."""

import ast
import json
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256

from . import journey
from .arena_live import HATS, ROBOTS, SKINS, TREE, spec

EPOCH = date(2026, 12, 14)
GOALS = {
    "Navigation": [1, 3, 6, 11],
    "Energie": [1, 3, 8, 20],
    "Zuverlässigkeit": [2, 5, 12, 30],
    "Strategie": [1, 3, 5, 8],
}
ROTATION = ["crystals", "zone", "duel", "race", "base", "team", "survival"]
KITS = [[], ["motor", "boost"], ["armor", "repair"], ["cell", "beam"]]


def today():
    return datetime.now(timezone.utc).date()


def week():
    return max(0, (today() - EPOCH).days // 7)


def challenge(n):
    return dict(
        week=n,
        start=str(EPOCH + timedelta(days=n * 7)),
        mode=ROTATION[n % 7],
        model=list(ROBOTS)[n % 4],
        upgrades=KITS[(n + n // 4) % 4],
    )


# slot, label, price, mass delta, power delta, hull delta, capacity delta
PARTS = {
    "scout": ["head", "Radar", 35, 2, 0, 0, 0],
    "shell": ["body", "Schwerlast", 50, 22, 0, 28, 0],
    "sport": ["body", "Leichtbau", 40, -8, 0, -12, 0],
    "tracks": ["drive", "Ketten", 55, 10, 5, 12, 0],
    "jet": ["drive", "Turbine", 65, 4, 26, 0, 0],
    "cannon": ["weapon", "Plasma", 70, 12, 0, 0, 0],
    "battery": ["battery", "Langstrecke", 45, 7, 0, 0, 60],
    "amber": ["eyes", "Bernstein", 24, 0, 0, 0, 0],
    "violet": ["trail", "Kometenschweif", 40, 0, 0, 0, 0],
    "dance": ["gesture", "Siegestanz", 60, 0, 0, 0, 0],
}
QUESTS = {
    "fight": ["Starte drei Kämpfe", 3, 16],
    "hurt": ["Verursache 100 Schaden", 100, 14],
    "try": ["Teste zwei neue Programme", 2, 20],
    "win": ["Gewinne ein Duell", 1, 16],
    "walk": ["Fahre 40 Meter in der Arena", 40, 14],
    "story": ["Erreiche eine Station", 1, 22],
    "power": ["Verbrauche 60 Energie", 60, 12],
    "swap": ["Teste zwei Spielmodi", 2, 22],
    "again": ["Gewinne zweimal", 2, 25],
    "safe": ["Beende einen Kampf mit 60 Struktur", 1, 18],
}


def quests(s):
    # Rotate two optional goals, keeping core experiments available every day.
    optional = ["power", "safe", "again", "swap", "walk"]
    skip = {optional[(today().toordinal() + n) % len(optional)] for n in (0, 1)}
    if s["world"].get("complete"):
        skip.add("story")
    return {k: v for k, v in QUESTS.items() if k not in skip}


CALENDAR = [8, 12, 15, 20, 25, 30, 50]


def upgrade(s):
    if s.get("schema") == 3:
        return
    s.update(
        schema=3,
        trophies=0,
        best=0,
        days=0,
        parts={},
        passedIntro=bool(
            s["world"]["stage"] or s["qualified"] or s["xp"] or s["drafts"]
        ),
        legacy=bool(s["xp"] or s["drafts"] or s["qualified"]),
    )


def login_bonus(s):
    reset_calendar(s)
    if s["daily"].get("login"):
        return 0
    amount = CALENDAR[s["days"] % 7]
    s["days"] += 1
    s["daily"]["login"] = amount
    s["bolts"] += amount
    return amount


def hardware(s, model):
    parts = s["parts"].get(model, {})
    mass, power, hull, capacity = [
        sum(PARTS[x][i] for x in parts.values()) for i in range(3, 7)
    ]
    return dict(
        parts=parts.copy(),
        mass=40 + mass,
        power=40 + power,
        hull=hull,
        capacity=100 + capacity,
    )


def fresh():
    return dict(
        rev=0,
        world=journey.initial(),
        owned={"bolt": []},
        equipped={},
        items=[],
        xp=0,
        bolts=0,
        mastery={},
        qualified=False,
        drafts={},
        libs={},
        records={},
        skills=dict.fromkeys(GOALS, 0),
        concepts={},
        modes=[],
        streak=0,
        daily={},
        season={},
        experiments=[],
        helped=[],
        efficient=[],
        last="",
    )


def check(condition, message):
    if not condition:
        raise ValueError(message)


def equip(s, model, item):
    check(model in s["owned"], "Dieser Roboter fehlt noch.")
    upgrade(s)
    if item in PARTS:
        slot, title, price, *_ = PARTS[item]
        cost = 0 if item in s["items"] else price
        check(s["bolts"] >= cost, "Dir fehlen noch Schrauben.")
        if item not in s["items"]:
            s["items"].append(item)
        slots = s["parts"].setdefault(model, {})
        if slots.get(slot) == item:
            del slots[slot]
        else:
            slots[slot] = item
    elif item in ROBOTS:
        check(item not in s["owned"], "Bereits freigeschaltet.")
        cost = ROBOTS[item][-1]
        s["owned"][item] = []
    elif item in TREE:
        name, cost, requires, _ = TREE[item]
        parts = s["owned"][model]
        check(
            item not in parts and (not requires or requires in parts),
            "Prüfe den Technikbaum.",
        )
        parts.append(item)
    else:
        check(item in SKINS or item in HATS, "Unbekanntes Zubehör.")
        cost = 0
        if item not in s["items"]:
            check(item != "aurora", "Erreiche das Solardach.")
            check(item != "sun", "Erreiche 200 Saison-XP.")
            cost = (SKINS.get(item) or HATS[item])[-1]
            s["items"].append(item)
        slot = "skin" if item in SKINS else "hat"
        kit = s["equipped"].setdefault(model, {})
        kit[slot] = "" if kit.get(slot) == item else item
    check(s["bolts"] >= cost, "Dir fehlen noch Schrauben.")
    s["bolts"] -= cost


def build(s, model, files, kit=None):
    upgrade(s)
    custom = kit is None
    if kit is None:
        check(model in s["owned"], "Schalte diesen Bot zuerst frei.")
        kit = s["owned"][model]
    bot = spec(model, upgrades=kit, **s["equipped"].get(model, {}))
    if custom:
        bot.update(hardware(s, model))
        bot["expert"] = any(n >= 2 for n in s["concepts"].values())
    bot["files"] = files
    return bot


def reset_calendar(s):
    if s["daily"].get("day") != str(today()):
        s["daily"] = dict(day=str(today()), runs=0, unique=0)
    if s["season"].get("id") != week() // 4:
        s["season"] = dict(id=week() // 4, xp=0)


def fingerprint(files):
    normalized = {}
    for file, code in files.items():
        try:
            normalized[file] = ast.dump(ast.parse(code))
        except (ValueError, SyntaxError, RecursionError):
            normalized[file] = code.strip()
    return sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()[:20]


def reward(
    s,
    model,
    mode,
    files,
    success,
    won=False,
    arrival=False,
    collected=0,
    stats=None,
    helped=False,
):
    reset_calendar(s)
    day = s["daily"]
    key = fingerprint(files)
    new = key not in s["experiments"]
    old = s["skills"].copy()
    messages = []
    xp = coins = 0

    def add(label, points, amount):
        nonlocal xp, coins
        xp += points
        coins += amount
        messages.append(label)

    upgrade(s)
    if stats and success:
        day["battles"] = day.get("battles", 0) + 1
        if day["battles"] <= 3:
            add("Tagesstart", 10, 0)
    day["runs"] += 1
    if new:
        s["experiments"] = (s["experiments"] + [key])[-500:]
        day["unique"] += 1
        if day["unique"] <= 12:
            add("Neuer Versuch", 4, 3)
        if day["unique"] == 3:
            add("Tagesziel · 3 Varianten", 15, 10)
    elif day["runs"] <= 5:
        add("Weitergetestet", 1, 1)
    skills = s["skills"]
    if collected:
        add(f"Chips gefunden · {collected}", 2 * collected, 2 * collected)
    if arrival:
        skills["Navigation"] += 1
        add("Station erreicht", 25, 18)
    if not success:
        s["streak"] = 0
    elif new:
        s["streak"] += 1
        skills["Zuverlässigkeit"] = max(skills["Zuverlässigkeit"], s["streak"])
    if (
        success
        and stats
        and stats["damage"] >= 50
        and stats["spent"] <= stats["damage"] * 0.72
        and key not in s["efficient"]
    ):
        s["efficient"].append(key)
        skills["Energie"] += 1
    # A personal record is tied to a chassis and mode, not the match outcome.
    if success and stats:
        records = s.setdefault("personal", {}).setdefault(model + "." + mode, {})
        metrics = {
            "Trefferpunkte": stats["damage"],
            "Zielpunkte": stats["points"],
            "Reststruktur": stats["hp"] if stats["damage"] or stats["points"] else 0,
        }
        if stats["damage"] >= 50 and stats["spent"]:
            metrics["Schaden pro 10 Energie"] = round(
                stats["damage"] * 10 / stats["spent"], 1
            )
        if mode in ("race", "crystals") and stats["collected"] and stats["travel"]:
            metrics["Ziele pro 10 m"] = round(
                10 * stats["collected"] / stats["travel"], 2
            )
        for metric, value in metrics.items():
            previous = records.get(metric, 0)
            if value > previous:
                records[metric] = value
                if previous and new and day["unique"] <= 12:
                    add(f"{metric} · {previous} → {value}", 12, 6)
    if won:
        if mode not in s["modes"]:
            s["modes"].append(mode)
            skills["Strategie"] = len(s["modes"])
            add("Erster Sieg im Modus", 20, 15)
        elif new and day["unique"] <= 12:
            add("Sieg mit neuer Variante", 6, 4)
    for name, thresholds in GOALS.items():
        for level, target in enumerate(thresholds, 1):
            if old[name] < target <= skills[name]:
                add(f"{name} · Stufe {level}", level * 20, level * 10)

    # Count distinct working solutions only. Hints are always available on demand.
    if new:
        try:
            tree = ast.parse(files["main.py"])
            tags = {
                ast.If: "Bedingungen",
                ast.For: "Schleifen",
                ast.While: "Schleifen",
                ast.Assign: "Variablen",
                ast.FunctionDef: "Funktionen",
                ast.List: "Listen",
                ast.Dict: "Dictionaries",
            }
            concepts = {tags[type(n)] for n in ast.walk(tree) if type(n) in tags}
            for n in ast.walk(tree):
                if isinstance(n, ast.Attribute):
                    if n.attr.startswith("turn_"):
                        concepts.add("Drehen")
                    if n.attr.startswith("move"):
                        concepts.add("Befehle")
                    if n.attr in ("enemy_ahead", "front_is_clear", "target"):
                        concepts.add("Sensoren")
                if isinstance(n, ast.FunctionDef) and n.name == "update":
                    concepts.add("Autonomie")
        except (SyntaxError, ValueError, RecursionError):
            concepts = set()
        if mode != "story":
            concepts.add("Strategie")
        for concept in concepts:
            delta = (
                -1
                if not success
                else int(
                    not helped
                    and (won or arrival or (stats and stats["points"] > 0) or False)
                )
            )
            s["concepts"][concept] = max(
                0, min(4, s["concepts"].get(concept, 0) + delta)
            )
    if success and (s["xp"] + xp >= 100 or s.get("legacy")):
        modes = day.setdefault("modes", [])
        if stats and mode not in modes:
            modes.append(mode)
        stats = stats or {}
        values = dict(
            fight=int(bool(stats)),
            hurt=stats.get("damage", 0),
            try_=int(new),
            win=int(won and mode == "duel"),
            walk=int(stats.get("travel", 0)),
            story=int(arrival),
            power=int(stats.get("spent", 0)),
            swap=len(modes),
            again=int(won),
            safe=int(stats.get("hp", 0) >= 60),
        )
        values["try"] = values.pop("try_")
        progress = day.setdefault("progress", {})
        for k, (title, target, amount) in quests(s).items():
            prev = progress.get(k, 0)
            progress[k] = min(target, values[k] if k == "swap" else prev + values[k])
            if prev < target <= progress[k]:
                add(title, amount, amount)
    season = s["season"]
    if season["xp"] < 200 <= season["xp"] + xp:
        if "sun" not in s["items"]:
            s["items"].append("sun")
            messages.append("Saisonlack · Sonnensturm")
        add("Saisonziel", 30, 60)
    season["xp"] += xp
    s["xp"] += xp
    s["bolts"] += coins
    s["mastery"][model] = s["mastery"].get(model, 0) + xp
    return dict(messages=messages, xp=xp, bolts=coins)
