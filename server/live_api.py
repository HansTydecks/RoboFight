"""Online workspace, class assignments and immutable match entries."""

import json
import secrets
import time
from datetime import date

from fastapi import Depends, HTTPException
from pydantic import BaseModel

from . import arena_live as a
from . import game as g
from . import journey as j
from . import social
from .program import validate_files
from .worker_live import run

SCHEMA = """
CREATE TABLE IF NOT EXISTS partners(uid INTEGER PRIMARY KEY, design TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS players(uid INTEGER PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY, uid INTEGER, project TEXT,
    created INTEGER, label TEXT, files TEXT);
CREATE INDEX IF NOT EXISTS versions_owner ON versions(uid,project);
CREATE TABLE IF NOT EXISTS entries(board TEXT, uid INTEGER, rating INTEGER, games INTEGER,
    wins INTEGER, version INTEGER, design TEXT, PRIMARY KEY(board,uid));
CREATE TABLE IF NOT EXISTS assignments(id INTEGER PRIMARY KEY AUTOINCREMENT, cid INTEGER, start TEXT,
    end TEXT, mode TEXT, model TEXT, upgrades TEXT);
CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY, board TEXT, uid INTEGER,
    rival INTEGER, created INTEGER, summary TEXT, replay BLOB);
"""


class Action(BaseModel):
    target: int = 0
    rev: int
    action: str
    model: str = "bolt"
    mode: str = "duel"
    project: str = ""
    files: dict[str, str] | None = None
    shared: list[str] = []
    helped: bool = False
    item: str = ""
    arena: int = 0
    week: int | None = None
    scope: str = "world"
    league: str = "code"
    debug: bool = False
    coach: str = "pixel"
    partner: bool = False
    label: str = ""


class Assignment(BaseModel):
    start: date
    end: date
    mode: str
    model: str
    upgrades: list[str] = []


def alias(uid):
    return ["Komet", "Pixel", "Funke", "Orbit", "Blitz", "Laser"][
        uid % 6
    ] + f"-{uid:04}"


def install(app, db, current_user, teacher, own_class):
    db.conn.executescript(SCHEMA + social.SCHEMA)
    social.install(app, db, current_user, alias, g.today)

    def state(uid):
        row = db.one("SELECT data FROM players WHERE uid=?", (uid,))
        s = json.loads(row[0]) if row else g.fresh()
        g.upgrade(s)
        g.reset_calendar(s)
        return s

    def assignment(cid):
        day = str(g.today())
        row = db.one(
            "SELECT * FROM assignments WHERE cid=? AND start<=? AND end>=? ORDER BY id DESC LIMIT 1",
            (cid, day, day),
        )
        if row:
            return dict(dict(row), upgrades=json.loads(row["upgrades"]))

    def view(s, user):
        w = s["world"]
        cid = user["class_id"]
        cls = db.one("SELECT id,name FROM classes WHERE id=?", (cid,))
        return dict(
            player=s,
            alias=alias(user["id"]),
            username=user["username"],
            role=user["role"],
            classroom=dict(cls) if cls else None,
            assignment=assignment(cid),
            cells=sorted(j.layout(w["stage"])),
            chips=[p for p in j.pickups(w["stage"]) if p not in w["taken"]],
            today=str(g.today()),
            weeks=[g.challenge(i) for i in range(g.week(), -1, -1)],
        )

    @app.get("/api/game")
    def game(user=Depends(current_user)):
        uid = user["id"]
        with db.lock, db.conn:
            s = state(uid)
            bonus = g.login_bonus(s)
            credits = db.q(
                "SELECT day,uid FROM defense_bonus WHERE peer=? AND paid=0", (uid,)
            )
            if credits:
                earned = 5 * len(credits)
                s["bolts"] += earned
                s["daily"].setdefault("defenses", []).extend(
                    row["uid"] for row in credits if row["day"] == str(g.today())
                )
                db.conn.execute("UPDATE defense_bonus SET paid=1 WHERE peer=?", (uid,))
                db.conn.execute(
                    "DELETE FROM defense_bonus WHERE paid=1 AND day<?",
                    (str(g.today()),),
                )
                bonus += earned
            if bonus:
                s["rev"] += 1
                db.conn.execute(
                    "INSERT OR REPLACE INTO players VALUES(?,?)", (uid, json.dumps(s))
                )
        return dict(
            bonus=bonus,
            defenseCount=len(credits),
            **view(s, user),
            catalog=dict(
                parts=g.PARTS,
                quests=g.quests(s),
                calendar=g.CALENDAR,
                robots=a.ROBOTS,
                modes=a.MODES,
                tree=a.TREE,
                skins=a.SKINS,
                hats=a.HATS,
                story=j.STORY,
                bosses=j.BOSSES,
                coaches={k: [v[0], v[3]] for k, v in a.COACHES.items()},
                goals=g.GOALS,
                arenas=[x[0] for x in a.TERRAIN],
                start=a.START,
                intro=a.INTRO,
            ),
        )

    @app.get("/api/history")
    def history(project: str, user=Depends(current_user)):
        return [
            dict(r)
            for r in db.q(
                "SELECT id,created,label FROM versions WHERE uid=? AND project=? ORDER BY id DESC",
                (user["id"], project),
            )
        ]

    @app.get("/api/history/{vid}")
    def version(vid: int, user=Depends(current_user)):
        row = db.one(
            "SELECT files FROM versions WHERE id=? AND uid=?", (vid, user["id"])
        )
        if not row:
            raise HTTPException(404, "Version nicht gefunden.")
        return json.loads(row[0])

    @app.post("/api/classroom/{cid}")
    def assign(cid: int, b: Assignment, user=Depends(teacher)):
        own_class(cid, user)
        if (
            b.end < b.start
            or b.model not in a.ROBOTS
            or b.mode not in g.ROTATION
            or not set(b.upgrades) <= set(a.TREE)
        ):
            raise HTTPException(400, "Prüfe Zeitraum und Spielregeln.")
        db.x(
            "INSERT INTO assignments(cid,start,end,mode,model,upgrades) VALUES(?,?,?,?,?,?)",
            (cid, str(b.start), str(b.end), b.mode, b.model, json.dumps(b.upgrades)),
        )
        return {"ok": True}

    @app.get("/api/classroom/{cid}")
    def roster(cid: int, user=Depends(teacher)):
        own_class(cid, user)
        students = []
        for r in db.q(
            "SELECT id,username FROM users WHERE class_id=? AND role='student'", (cid,)
        ):
            s = state(r["id"])
            students.append(
                dict(
                    name=r["username"],
                    alias=alias(r["id"]),
                    stage=s["world"]["stage"],
                    qualified=s["qualified"],
                    skills=s["skills"],
                    xp=s["xp"],
                )
            )
        return dict(
            students=students,
            assignment=assignment(cid),
            schedule=[
                dict(r)
                for r in db.q(
                    "SELECT * FROM assignments WHERE cid=? ORDER BY id DESC", (cid,)
                )
            ],
        )

    @app.post("/api/leave")
    def leave(user=Depends(current_user)):
        db.x("UPDATE users SET class_id=NULL WHERE id=?", (user["id"],))
        return {"ok": True}

    def rules(user, scope, league, week):
        if scope == "class":
            task = assignment(user["class_id"])
            if not task:
                raise HTTPException(400, "Keine aktive Klassenaufgabe.")
            key = "class-" + str(task["id"])
        else:
            if week is None or week < 0:
                week = g.week()
            if week > g.week():
                raise HTTPException(400, "Diese Woche hat noch nicht begonnen.")
            task = g.challenge(week)
            key = "world-" + str(week)
        return key + ("-open" if league == "open" else "-code"), task

    def entries(board, user):
        query = "SELECT e.* FROM entries e JOIN users u ON e.uid=u.id WHERE board=? AND e.design IS NOT NULL"
        args = [board]
        if board.startswith("class-"):
            query += " AND u.class_id=?"
            args.append(user["class_id"])
        return db.q(query + " ORDER BY rating DESC,wins DESC,uid", args)

    @app.get("/api/board")
    def board(
        scope: str = "world",
        league: str = "code",
        week: int = -1,
        user=Depends(current_user),
    ):
        key, task = rules(user, scope, league, week)
        rows = entries(key, user)
        return dict(
            task=task,
            rows=[
                dict(
                    alias=alias(r["uid"]),
                    mine=r["uid"] == user["id"],
                    rating=r["rating"],
                    wins=r["wins"],
                    games=r["games"],
                    model=json.loads(r["design"])["model"],
                    version=r["version"] if r["uid"] == user["id"] else None,
                )
                for r in rows
            ],
        )

    def action(b, user):
        uid = user["id"]
        s = state(uid)
        if s["rev"] != b.rev:
            raise HTTPException(
                409, "Spielstand hat sich geändert. Sichere deinen Code und lade neu."
            )
        op = b.action
        w = s["world"]
        model, mode = b.model, b.mode
        out = {}
        label = None
        files = {}
        key = task = opponent = mine = None
        g.check(
            model in a.ROBOTS and mode in a.MODES and b.arena in range(3),
            "Ungültige Arena.",
        )
        if op in ("tutorial", "tutorialFight"):
            files = {"main.py": (b.files or {}).get("main.py", "")}
            validate_files(files)
            if op == "tutorial":
                return dict(travel=run("travel", world=j.initial(), files=files))
            return dict(
                match=run(
                    "play",
                    designs=[
                        g.build(s, "bolt", files, []),
                        a.spec("nova", a.DUMMY, name=j.BOSSES[0]),
                    ],
                    mode="duel",
                    intro=True,
                    seed=1,
                )
            )
        if op == "train":
            g.check(
                b.arena == 0 or s["legacy"] or s["best"] >= [0, 40, 100][b.arena],
                "Diese Arena ist noch gesperrt.",
            )
        if op in ("submit", "ranked", "weekly"):
            key, task = rules(user, b.scope, b.league, b.week)
            mode = task["mode"]
            if op != "weekly":
                g.check(s["qualified"], "Bestehe zuerst die Programmierprüfung.")
                g.check(
                    task.get("week", g.week()) == g.week(),
                    "Das Archiv ist nur zum Trainieren.",
                )
            if b.league != "open":
                model = task["model"]
        if op == "revoke":
            key, task = rules(user, b.scope, b.league, b.week)
            g.check(task.get("week", g.week()) == g.week(), "Archiv")
        elif op == "withdraw":
            s["partner"] = None
        elif op == "equip":
            g.equip(s, model, b.item)
        elif op == "ranked":
            rows = entries(key, user)
            mine = next((r for r in rows if r["uid"] == uid), None)
            g.check(mine, "Reiche zuerst deine Strategie ein.")
            others = [
                r
                for r in rows
                if r["uid"] != uid and not social.blocked(db, uid, r["uid"])
            ]
            g.check(
                others, "Noch keine andere Einreichung. Deine Strategie ist startklar."
            )
            opponent = min(
                others,
                key=lambda x: abs(x["rating"] - mine["rating"]) + secrets.randbelow(60),
            )
            design = json.loads(mine["design"])
            model = design["model"]
            files = design["files"]
        else:
            g.check(
                op
                in (
                    "save",
                    "snapshot",
                    "test",
                    "travel",
                    "boss",
                    "train",
                    "exam",
                    "submit",
                    "weekly",
                    "partner",
                    "share",
                    "friendly",
                ),
                "Unbekannte Aktion.",
            )
            g.check(
                b.project
                and len(b.project) <= 80
                and (b.project in s["drafts"] or len(s["drafts"]) < 300),
                "Prüfe den Projektnamen.",
            )
            files = b.files or {}
            validate_files(files)
            g.check(
                "main.py" in files
                and "main.py" not in b.shared
                and set(b.shared) <= set(files),
                "main.py muss zum Projekt gehören.",
            )
            libs = {k: v for k, v in files.items() if k in b.shared}
            for project, draft in s["drafts"].items():
                if project != b.project:
                    g.check(
                        not set(libs).intersection(draft),
                        "Modulname bereits in anderem Projekt belegt.",
                    )
                    validate_files({**draft, **libs})
            s["libs"] = libs
            s["drafts"][b.project] = {k: v for k, v in files.items() if k not in libs}
            if b.helped and b.project not in s["helped"]:
                s["helped"].append(b.project)
            if op == "snapshot":
                label = b.label[:48] or "Gespeichert"
            if op == "test":
                g.check(
                    "tests.py" in files, "Lege zuerst tests.py mit assert-Prüfungen an."
                )
                out["test"] = run("test", files=files)
            if op == "exam":
                g.check(
                    g.fingerprint({"main.py": files["main.py"]})
                    not in [
                        g.fingerprint({"main.py": code})
                        for code in (a.START, a.INTRO, a.RIVAL)
                    ],
                    "Entwickle eine eigene Lösung.",
                )
                out.update(run("exam", design=g.build(s, "bolt", files, [])))
                if all(c["ok"] for c in out["checks"]):
                    s["qualified"] = True
                    label = "Prüfung bestanden"
            if op == "travel":
                g.check(not w["pending"], "Gewinne zuerst den Stationskampf.")
                stage = w["stage"]
                result = run("travel", world=w, files=files, debug=b.debug)
                s["world"] = result["world"]
                out["travel"] = result
                if result["arrived"] and not w.get("complete"):
                    label = j.STORY[stage][0]
                    item = {1: "scout", 2: "aurora"}.get(stage)
                    if item and item not in s["items"]:
                        s["items"].append(item)
                        out["found"] = "Radar" if item == "scout" else "Polarlicht"
                out["reward"] = g.reward(
                    s,
                    "bolt",
                    "story",
                    files,
                    not result["error"],
                    arrival=result["arrived"] and not w.get("complete"),
                    collected=result["collected"],
                    helped=b.helped
                    or files["main.py"].strip() == j.STORY[stage][4].strip(),
                )
            if op in (
                "weekly",
                "submit",
                "boss",
                "train",
                "partner",
                "share",
                "friendly",
            ):
                if op in ("share", "friendly"):
                    mode = "duel"
                if op == "partner":
                    mode = "boss"
                if op == "boss":
                    g.check(w["pending"], "Erreiche erst die Station.")
                    mode = "boss" if w["stage"] == 10 else "duel"
                design = g.build(
                    s,
                    model,
                    files,
                    task["upgrades"] if task and b.league != "open" else None,
                )

        if op in (
            "submit",
            "weekly",
            "ranked",
            "boss",
            "train",
            "partner",
            "share",
            "friendly",
        ):
            intro = op == "boss" and w["stage"] == 0
            rival = a.spec(
                "nova",
                a.DUMMY if intro else a.RIVAL,
                name=j.BOSSES[w["stage"]]
                if op == "boss" and mode != "boss"
                else "Pixel",
            )
            if op == "train":
                s["activeBot"] = model
                name, chassis, code, _ = a.COACHES.get(b.coach, a.COACHES["pixel"])
                rival = a.spec(chassis, code, name=name)
            if op == "boss" and w["stage"] in (4, 7):
                rival = a.spec(
                    "bolt" if w["stage"] == 4 else "io",
                    a.GUARD if w["stage"] == 4 else a.ORBIT,
                    name=j.BOSSES[w["stage"]],
                )
            if op == "friendly":
                g.check(0 < b.target < 2**63, "Ungültiges Ziel.")
                challenge = social.opponent(db, uid, b.target)
                rival = json.loads(challenge)
                rival["name"] = alias(b.target)
            if op == "train" and mode == "boss" and b.partner:
                peer = db.one(
                    "SELECT uid,design FROM partners WHERE uid<>? ORDER BY RANDOM() LIMIT 1",
                    (uid,),
                )
                g.check(
                    peer,
                    "Noch kein Partner verfügbar. Trainiere mit Pixel oder teile dein Programm.",
                )
                rival = json.loads(peer["design"])
                rival["name"] = alias(peer["uid"])
            seed = secrets.randbelow(2**30)
            if task and op != "ranked":
                seed = task.get("week", task.get("id")) + 101
                rival = a.spec(model, a.RIVAL, task["upgrades"], name="Echo")
            if opponent:
                rival = json.loads(opponent["design"])
                rival["name"] = alias(opponent["uid"])
            match = run(
                "play",
                designs=[design, rival],
                mode=mode,
                seed=seed,
                series=op == "ranked",
                arena=0 if intro else seed % 3 if task else b.arena,
                intro=intro,
                debug=b.debug,
            )
            r = match["rounds"][0]
            success = not any(rd["error"] for rd in match["rounds"])
            if op == "share":
                g.check(success, "Teste den Roboter vor der Freigabe.")
            elif op == "partner":
                g.check(success, "Teste deinen Code vor der Freigabe.")
                label = "Titan-Raid · Teamversion"
            elif op == "submit":
                g.check(
                    success, "Dein Code hat noch einen Fehler. Teste ihn im Training."
                )
                label = "Liga · " + key
            else:
                out["match"] = match
                won = match["winner"] == 0 and success
                if intro and success:
                    if not s["passedIntro"]:
                        if "mint" not in s["items"]:
                            s["items"].append("mint")
                        s["equipped"].setdefault("bolt", {}).setdefault("skin", "mint")
                    s["passedIntro"] = True
                    s["drafts"].setdefault("bolt.duel", s["drafts"][b.project].copy())
                if won and op == "boss":
                    label = j.BOSSES[w["stage"]] + " besiegt"

                    j.advance(w)
                if op == "weekly" and success:
                    score = round(
                        1000 * won
                        + 100 * r["stats"]["points"]
                        + r["stats"]["damage"]
                        + r["stats"]["hp"]
                    )
                    out["score"] = score
                    if score > s["records"].get(key, {}).get("score", -1):
                        label = "Rekord · " + key
                        s["records"][key] = dict(score=score)
                out["reward"] = g.reward(
                    s,
                    model,
                    mode,
                    files,
                    success,
                    won,
                    stats=r["stats"],
                    helped=b.helped or files["main.py"].strip() == a.START.strip(),
                )
        if op in ("train", "boss", "travel", "weekly") and b.project in s["helped"]:
            s["helped"].remove(b.project)
        with db.lock, db.conn:
            if (
                not db.user(uid)
                or db.user(uid)["pw_hash"] != user["pw_hash"]
                or state(uid)["rev"] != b.rev
                or db.user(uid)["class_id"] != user["class_id"]
            ):
                raise HTTPException(
                    409, "Spielstand geändert. Sichere deinen Code und lade neu."
                )
            if key and rules(user, b.scope, b.league, b.week)[0] != key:
                raise HTTPException(409, "Die Aufgabe hat gewechselt.")
            sql = db.conn.execute
            if op == "revoke":
                sql(
                    "UPDATE entries SET version=NULL,design=NULL WHERE board=? AND uid=?",
                    (key, uid),
                )
            if op == "share":
                sql(
                    "INSERT INTO pilots(uid,design,code) VALUES(?,?,?) ON CONFLICT(uid) DO UPDATE SET design=excluded.design",
                    (uid, json.dumps(design), secrets.token_hex(5).upper()),
                )
            if op == "friendly":
                g.check(
                    social.opponent(db, uid, b.target) == challenge,
                    "Die Freigabe hat sich geändert.",
                )
                social.record(db, uid, b.target, match, str(g.today()))
            if label:
                vid = sql(
                    "INSERT INTO versions(uid,project,created,label,files) VALUES(?,?,?,?,?)",
                    (uid, b.project, int(time.time()), label, json.dumps(files)),
                ).lastrowid
                out["version"] = vid
                if op == "partner":
                    s["partner"] = vid
                    sql(
                        "INSERT OR REPLACE INTO partners VALUES(?,?)",
                        (uid, json.dumps(design)),
                    )
                if op == "weekly":
                    s["records"][key]["version"] = vid
                if op == "submit":
                    sql(
                        """INSERT INTO entries VALUES(?,?,1000,0,0,?,?)
                           ON CONFLICT(board,uid) DO UPDATE SET version=excluded.version,design=excluded.design""",
                        (key, uid, vid, json.dumps(design)),
                    )
            if op == "ranked":
                current = {r["uid"]: r for r in entries(key, user)}
                for r in [mine, opponent]:
                    if (
                        r["uid"] not in current
                        or current[r["uid"]]["version"] != r["version"]
                    ):
                        raise HTTPException(
                            409,
                            "Die Einreichung hat sich geändert. Starte die Serie neu.",
                        )
                g.check(
                    not social.blocked(db, uid, opponent["uid"]),
                    "Diese Begegnung ist nicht mehr verfügbar.",
                )
                expected = 1 / (
                    1
                    + 10
                    ** (
                        (current[opponent["uid"]]["rating"] - current[uid]["rating"])
                        / 400
                    )
                )
                value = 0.5 if match["winner"] is None else 1 - match["winner"]
                change = round(32 * (value - expected))
                sql(
                    "UPDATE entries SET rating=rating+?,games=games+1,wins=wins+? WHERE board=? AND uid=?",
                    (change, int(match["winner"] == 0), key, uid),
                )
                if key.startswith("world-"):
                    out["trophyChange"] = max(-s["trophies"], change)
                    s["trophies"] = max(0, s["trophies"] + change)
                    s["best"] = max(s["best"], s["trophies"])
                social.record(db, uid, opponent["uid"], match, str(g.today()))
                out["rating"] = change
                sql(
                    "INSERT INTO results(board,uid,rival,created,summary) VALUES(?,?,?,?,?)",
                    (
                        key,
                        uid,
                        opponent["uid"],
                        int(time.time()),
                        json.dumps(
                            [
                                match["wins"],
                                change,
                                mine["version"],
                                opponent["version"],
                                seed,
                            ]
                        ),
                    ),
                )
            if op == "withdraw":
                sql("DELETE FROM partners WHERE uid=?", (uid,))
            if op in ("ranked", "friendly"):
                peer = opponent["uid"] if op == "ranked" else b.target
                day = str(g.today())
                sql(
                    "INSERT OR IGNORE INTO defense_bonus SELECT ?,?,?,0 WHERE (SELECT COUNT(*) FROM defense_bonus WHERE peer=? AND day=?)<3",
                    (peer, uid, day, peer, day),
                )
            s["rev"] += 1
            sql("INSERT OR REPLACE INTO players VALUES(?,?)", (uid, json.dumps(s)))
        return dict(**view(s, user), **out)

    @app.post("/api/play")
    def play(b: Action, user=Depends(current_user)):
        try:
            return action(b, user)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
