"""Password changes, one-time recovery and deletion without collecting emails."""

import hashlib
import hmac
import os
import secrets

from fastapi import Depends, HTTPException
from pydantic import BaseModel


class Proof(BaseModel):
    password: str


class Change(Proof):
    new_password: str


class Recovery(BaseModel):
    username: str
    code: str
    new_password: str


def install_accounts(app, db, current_user, hash_pw):
    db.x(
        "CREATE TABLE IF NOT EXISTS recovery(uid INTEGER PRIMARY KEY, digest TEXT NOT NULL)"
    )

    @app.get("/api/contact")
    def contact():
        return {"contact": os.getenv("ROBOFIGHT_CONTACT", "")}

    def verify(user, password):
        row = db.user(user["id"])
        if not row or not hmac.compare_digest(
            hash_pw(password, row["pw_salt"]), row["pw_hash"]
        ):
            raise HTTPException(403, "Das Passwort stimmt nicht.")

    def reset(uid, password):
        if not 8 <= len(password) <= 256:
            raise HTTPException(400, "Verwende 8 bis 256 Zeichen.")
        salt = secrets.token_bytes(16)
        db.conn.execute(
            "UPDATE users SET pw_salt=?,pw_hash=? WHERE id=?",
            (salt, hash_pw(password, salt), uid),
        )
        db.conn.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
        db.conn.execute("DELETE FROM recovery WHERE uid=?", (uid,))
        return {"ok": True}

    @app.post("/api/auth/password")
    def change(body: Change, user=Depends(current_user)):
        with db.lock, db.conn:
            verify(user, body.password)
            return reset(user["id"], body.new_password)

    @app.post("/api/auth/key")
    def issue(body: Proof, user=Depends(current_user)):
        with db.lock, db.conn:
            verify(user, body.password)
            code = secrets.token_urlsafe(20)
            db.conn.execute(
                "INSERT OR REPLACE INTO recovery VALUES(?,?)",
                (user["id"], hashlib.sha256(code.encode()).hexdigest()),
            )
            return {"code": code}

    @app.post("/api/auth/recover")
    def recover(body: Recovery):
        with db.lock, db.conn:
            row = db.one(
                "SELECT uid,digest FROM recovery JOIN users ON users.id=uid WHERE username=?",
                (body.username.strip(),),
            )
            if not row or not hmac.compare_digest(
                row["digest"], hashlib.sha256(body.code.strip().encode()).hexdigest()
            ):
                raise HTTPException(403, "Name oder Rettungscode stimmt nicht.")
            return reset(row["uid"], body.new_password)

    @app.post("/api/auth/delete")
    def delete(body: Proof, user=Depends(current_user)):
        uid = user["id"]
        with db.lock, db.conn:
            verify(user, body.password)
            sql = db.conn.execute
            for table in ("players", "entries", "versions", "partners", "recovery"):
                sql(f"DELETE FROM {table} WHERE uid=?", (uid,))
            from .social import clean
            clean(db,uid)
            sql("DELETE FROM results WHERE uid=? OR rival=?", (uid, uid))
            sql("DELETE FROM matches WHERE user_id=? OR opponent_user=?", (uid, uid))
            sql("DELETE FROM sessions WHERE user_id=?", (uid,))
            for cls in db.q("SELECT id FROM classes WHERE teacher_id=?", (uid,)):
                cid = cls["id"]
                sql("UPDATE users SET class_id=NULL WHERE class_id=?", (cid,))
                for task in db.q("SELECT id FROM assignments WHERE cid=?", (cid,)):
                    for table in ("results", "entries"):
                        sql(
                            f"DELETE FROM {table} WHERE board LIKE ?",
                            (f"class-{task['id']}-%",),
                        )
                sql("DELETE FROM assignments WHERE cid=?", (cid,))
            sql("DELETE FROM classes WHERE teacher_id=?", (uid,))
            sql("DELETE FROM users WHERE id=?", (uid,))
        return {"ok": True}
