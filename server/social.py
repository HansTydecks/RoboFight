"""Private, opt-in contacts and asynchronous duels."""

import json
import secrets
import time
import zlib
from fastapi import Depends, HTTPException
from pydantic import BaseModel

SCHEMA = """
CREATE TABLE IF NOT EXISTS defense_bonus(peer INTEGER,uid INTEGER,day TEXT,paid INTEGER,PRIMARY KEY(peer,day,uid));
CREATE TABLE IF NOT EXISTS pilots(uid INTEGER PRIMARY KEY, code TEXT UNIQUE, team INTEGER, design TEXT);
CREATE TABLE IF NOT EXISTS contacts(uid INTEGER,peer INTEGER,kind TEXT,expires INTEGER,msg INTEGER DEFAULT 0,PRIMARY KEY(uid,peer,kind));
CREATE TABLE IF NOT EXISTS encounters(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER,peer INTEGER,day TEXT,won INTEGER,replay BLOB,team INTEGER);
CREATE INDEX IF NOT EXISTS defense ON encounters(peer,day);
"""


class Command(BaseModel):
    action: str
    target: int = 0
    code: str = ""
    emoji: int = 0


def clean(db, uid):
    sql = db.conn.execute
    sql("DELETE FROM defense_bonus WHERE uid=? OR peer=?", (uid, uid))
    sql("DELETE FROM contacts WHERE uid=? OR peer=?", (uid, uid))
    sql("DELETE FROM encounters WHERE uid=? OR peer=?", (uid, uid))
    sql("DELETE FROM pilots WHERE uid=?", (uid,))
    sql("UPDATE pilots SET team=NULL WHERE team=?", (uid,))


def link(db, u, v, k):
    return db.one(
        "SELECT * FROM contacts WHERE uid=? AND peer=? AND kind=? AND expires>?",
        (u, v, k, time.time()),
    )


def blocked(db, u, v):
    return link(db, u, v, "block") or link(db, v, u, "block")


def opponent(db, u, v):
    row = db.one("SELECT design FROM pilots WHERE uid=?", (v,))
    if not row or not row[0] or not link(db, u, v, "friend") or blocked(db, u, v):
        raise HTTPException(400, "Keine aktive Freigabe.")
    return row[0]


def record(db, u, v, match, day):
    # Never include debug output, code, or program errors in a shared replay.
    public = dict(
        match,
        rounds=[
            dict(
                r,
                trace=[],
                error=None,
                frames=[
                    {
                        k: x
                        for k, x in f.items()
                        if k not in ("log", "console", "at", "trace", "output")
                    }
                    for f in r["frames"]
                ],
            )
            for r in match["rounds"]
        ],
    )
    sql = db.conn.execute
    data = zlib.compress(json.dumps(public).encode())
    sql(
        "INSERT INTO encounters(uid,peer,day,won,replay,team) VALUES(?,?,?,?,?,(SELECT team FROM pilots WHERE uid=?))",
        (u, v, day, int(match["winner"] == 0), data, u),
    )
    sql(
        "UPDATE encounters SET replay=NULL WHERE peer=? AND replay IS NOT NULL AND id NOT IN (SELECT id FROM encounters WHERE peer=? ORDER BY id DESC LIMIT 5)",
        (v, v),
    )
    sql("DELETE FROM encounters WHERE peer=? AND day<date(?,'-7 days')", (v, day))


def install(app, db, current_user, alias, today):
    @app.get("/api/defense/{eid}")
    def replay(eid: int, user=Depends(current_user)):
        row = db.one(
            "SELECT replay FROM encounters WHERE peer=? AND id=?", (user["id"], eid)
        )
        if not row or not row[0]:
            raise HTTPException(404, "Wiederholung abgelaufen.")
        return json.loads(zlib.decompress(row[0]))

    @app.post("/api/social")
    def social(b: Command, user=Depends(current_user)):
        u = user["id"]
        now = int(time.time())

        def require(ok):
            if not ok:
                raise HTTPException(400, "Diese Einladung ist nicht verfügbar.")

        def pilot(v):
            return db.one("SELECT * FROM pilots WHERE uid=?", (v,))

        def code():
            return secrets.token_hex(5).upper()

        with db.lock, db.conn:
            sql = db.conn.execute
            if not pilot(u):
                sql("INSERT INTO pilots(uid,code) VALUES(?,?)", (u, code()))
            op, v = b.action, b.target
            forever = 2**40

            def put(a, z, k, duration=forever):
                sql(
                    "INSERT OR REPLACE INTO contacts(uid,peer,kind,expires) VALUES(?,?,?,?)",
                    (a, z, k, now + duration),
                )

            def remove(a, z, k):
                sql("DELETE FROM contacts WHERE uid=? AND peer=? AND kind=?", (a, z, k))

            sql("DELETE FROM contacts WHERE expires<=?", (now,))
            if op == "renew":
                sql("UPDATE pilots SET code=? WHERE uid=?", (code(), u))
            elif op == "leave":
                if pilot(u)["team"] == u:
                    sql("UPDATE pilots SET team=NULL WHERE team=?", (u,))
                else:
                    sql("UPDATE pilots SET team=NULL WHERE uid=?", (u,))
                sql("DELETE FROM contacts WHERE uid=? AND kind='invite'", (u,))
            elif op == "unshare":
                sql("UPDATE pilots SET design=NULL WHERE uid=?", (u,))
            elif op == "create":
                require(not pilot(u)["team"])
                sql("UPDATE pilots SET team=? WHERE uid=?", (u, u))
            elif op != "view":
                if op == "request":
                    found = db.one(
                        "SELECT uid FROM pilots WHERE code=?", (b.code.strip().upper(),)
                    )
                    require(found)
                    v = found[0]
                require(0 < v < 2**63 and v != u and pilot(v) and not blocked(db, u, v))
                friend = link(db, u, v, "friend")
                if op == "request":
                    require(not friend)
                    put(u, v, "request", 86400 * 3)
                elif op in ("accept", "decline"):
                    require(link(db, v, u, "request"))
                    remove(v, u, "request")
                    if op == "accept":
                        remove(u, v, "request")
                        put(u, v, "friend")
                        put(v, u, "friend")
                elif op in ("block", "remove", "report"):
                    for k in ("friend", "invite", "request"):
                        remove(u, v, k)
                        remove(v, u, k)
                    if op != "remove":
                        put(u, v, "block")
                    if op == "report":
                        put(u, v, "report")
                elif op == "teacherInvite":
                    target = db.user(v)
                    require(
                        user["role"] == "teacher"
                        and pilot(u)["team"] == u
                        and target
                        and db.one(
                            "SELECT 1 FROM classes WHERE id=? AND teacher_id=?",
                            (target["class_id"], u),
                        )
                    )
                    put(u, v, "invite", 86400)
                elif op == "invite":
                    require(friend and pilot(u)["team"] == u)
                    put(u, v, "invite", 86400)
                elif op in ("join", "reject"):
                    require(link(db, v, u, "invite"))
                    if op == "join":
                        require(
                            (
                                friend
                                or db.one(
                                    "SELECT 1 FROM classes WHERE id=? AND teacher_id=?",
                                    (user["class_id"], v),
                                )
                            )
                            and pilot(v)["team"] == v
                            and not pilot(u)["team"]
                        )
                        sql("UPDATE pilots SET team=? WHERE uid=?", (v, u))
                    remove(v, u, "invite")
                elif op == "emoji":
                    require(friend and 1 <= b.emoji <= 4)
                    sql(
                        "UPDATE contacts SET msg=? WHERE uid=? AND peer=? AND kind='friend'",
                        (b.emoji, u, v),
                    )
                else:
                    require(False)
            me = pilot(u)
            contacts = []
            for row in db.q(
                "SELECT c.uid,c.kind,c.msg,p.design FROM contacts c JOIN pilots p ON p.uid=c.uid WHERE peer=? AND expires>? AND kind IN ('friend','request','invite')",
                (u, now),
            ):
                v = row["uid"]
                d = (
                    json.loads(row["design"])
                    if row["design"] and row["kind"] == "friend"
                    else {}
                )
                contacts.append(
                    dict(
                        id=v,
                        name=alias(v),
                        kind=row["kind"],
                        msg=row["msg"],
                        bot={
                            k: d[k] for k in ("model", "parts", "skin", "hat") if k in d
                        },
                    )
                )
            team = []
            if me["team"]:
                for row in db.q(
                    """SELECT p.uid,count(distinct case when e.won=1 then e.peer end) wins FROM pilots p LEFT JOIN encounters e ON p.uid=e.uid AND e.team=p.team AND e.day=? WHERE p.team=? GROUP BY p.uid ORDER BY wins DESC""",
                    (str(today()), me["team"]),
                ):
                    if not blocked(db, u, row["uid"]):
                        team.append(dict(name=alias(row["uid"]), wins=row["wins"]))
            recent = [
                dict(id=r["id"], name=alias(r["uid"]), day=r["day"], lost=r["won"])
                for r in db.q(
                    "SELECT id,uid,day,won FROM encounters WHERE peer=? AND replay IS NOT NULL ORDER BY id DESC LIMIT 5",
                    (u,),
                )
                if not blocked(db, u, r["uid"])
            ]
            pupils = []
            if user["role"] == "teacher":
                pupils = [
                    dict(id=r["id"], name=alias(r["id"]))
                    for r in db.q(
                        "SELECT u.id FROM users u JOIN classes c ON u.class_id=c.id JOIN pilots p ON p.uid=u.id WHERE c.teacher_id=? AND p.team IS NULL",
                        (u,),
                    )
                    if not blocked(db, u, r["id"])
                ]
            return dict(
                pupils=pupils,
                code=me["code"],
                contacts=contacts,
                team=team,
                leader=me["team"] == u,
                shared=bool(me["design"]),
                recent=recent,
            )
