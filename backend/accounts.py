"""Accounts and saved activity for a local Motive installation."""

import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    SecretStr,
    model_validator,
)

from .origins import LOCAL_HOSTS
from .tracker import CATALOG, supports_side

DB = Path(
    os.environ.get("MOTIVE_DB", Path(__file__).resolve().parents[1] / "motive.sqlite3")
)
COOKIE = "motive_session"
TTL = 12 * 60 * 60
hasher = PasswordHasher()
router = APIRouter(prefix="/api")


@contextmanager
def database():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            yield db
    finally:
        db.close()


def initialize():
    with database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
            password_hash TEXT NOT NULL, admin INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS logins (
            digest TEXT PRIMARY KEY, owner INTEGER REFERENCES users(id), expires INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS workouts (
            owner INTEGER REFERENCES users(id), id INTEGER, data TEXT NOT NULL,
            PRIMARY KEY(owner,id)
        );
        CREATE TABLE IF NOT EXISTS exercises (
            id TEXT PRIMARY KEY, name_key TEXT UNIQUE NOT NULL, definition TEXT NOT NULL,
            archived INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS chat_profiles (
            owner INTEGER PRIMARY KEY REFERENCES users(id), data TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS connections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doctor INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
            patient INTEGER NOT NULL REFERENCES users(id),
            accepted INTEGER NOT NULL DEFAULT 0,
            UNIQUE(doctor,patient), CHECK(doctor <> patient)
        );
        CREATE INDEX IF NOT EXISTS by_patient ON connections(patient);
        CREATE VIEW IF NOT EXISTS patient_connections AS
            SELECT * FROM connections
            WHERE patient NOT IN (SELECT id FROM doctors);
        CREATE TABLE IF NOT EXISTS plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            connection INTEGER NOT NULL REFERENCES connections(id) ON DELETE CASCADE,
            exercise TEXT NOT NULL, side TEXT NOT NULL, goal INTEGER NOT NULL,
            kind TEXT NOT NULL, note TEXT NOT NULL,
            UNIQUE(connection,exercise,side)
        );
        CREATE TABLE IF NOT EXISTS attempts (
            email TEXT PRIMARY KEY, failures INTEGER NOT NULL, until INTEGER NOT NULL
        );
        """)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
]


class Profile(Input):
    name: Name


class Credentials(Input):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=256)


class Signup(Credentials):
    name: Name
    password: SecretStr = Field(min_length=8, max_length=256)


Instruction = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)
]


class Exercise(Input):
    name: Name
    movement: str
    goal: int = Field(strict=True, ge=1, le=30)
    low: int = Field(strict=True, ge=1, le=180)
    high: int = Field(strict=True, ge=1, le=180)
    instructions: list[Instruction] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def check_range(self):
        rule = CATALOG.get(self.movement)
        if not rule or not rule["rest"] + 5 <= self.low < self.high <= 180:
            raise ValueError("Invalid movement or angle range")
        if any(ord(c) < 32 for c in self.name) or self.name[0] in "=+-@":
            raise ValueError("Invalid exercise name")
        return self


class Archive(Input):
    archived: bool


class Workout(Input):
    id: int = Field(gt=0, lt=10**14)
    idExercise: str
    side: Literal["both", "left", "right", "auto"]
    model: Literal["full", "lite"]
    goal: int = Field(ge=1, le=30)
    reps: int = Field(ge=0, le=30)
    form: int = Field(ge=0, le=100)
    peak: int = Field(ge=0, le=180)
    seconds: int = Field(ge=0)
    samples: int = Field(gt=0)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def find_user(token):
    if not token:
        return None
    with database() as db:
        row = db.execute(
            """SELECT u.id,u.email,u.name,u.admin, EXISTS(SELECT 1 FROM doctors WHERE id=u.id) AS doctor FROM logins l
            JOIN users u ON l.owner=u.id WHERE l.digest=? AND l.expires>?""",
            (digest(token), time.time()),
        ).fetchone()
    return (
        {**row, "admin": bool(row["admin"]), "doctor": bool(row["doctor"])}
        if row
        else None
    )


def current(request: Request):
    user = find_user(request.cookies.get(COOKIE))
    if not user:
        raise HTTPException(401, "Please log in again.")
    # Do not let a stale browser tab write data under a different login.
    if request.headers.get("x-motive-user", str(user["id"])) != str(user["id"]):
        raise HTTPException(401, "Account changed. Reload this tab.")
    return user


def admin(user=Depends(current)):
    if not user["admin"]:
        raise HTTPException(403, "Admin access required.")
    return user


def lookup(key):
    if key in CATALOG:
        return CATALOG[key]
    with database() as db:
        row = db.execute(
            "SELECT definition,archived FROM exercises WHERE id=?", (key,)
        ).fetchone()
    return (
        {**json.loads(row["definition"]), "archived": bool(row["archived"])}
        if row
        else None
    )


def custom_catalog(db):
    return {
        r["id"]: {**json.loads(r["definition"]), "archived": bool(r["archived"])}
        for r in db.execute("SELECT * FROM exercises ORDER BY rowid DESC")
    }


def saved_workouts(db, owner):
    return [
        json.loads(r["data"])
        for r in db.execute(
            "SELECT data FROM workouts WHERE owner=? ORDER BY id DESC", (owner,)
        )
    ]


@router.get("/state")
def state(request: Request):
    user = find_user(request.cookies.get(COOKIE))
    with database() as db:
        if not user:
            return {
                "user": None,
                "first": db.execute("SELECT 1 FROM users LIMIT 1").fetchone() is None,
            }
        pending = db.execute(
            "SELECT COUNT(*) FROM patient_connections WHERE patient=? AND NOT accepted",
            (user["id"],),
        ).fetchone()[0]
        return {
            "user": user,
            "history": saved_workouts(db, user["id"]),
            "custom": custom_catalog(db),
            "pending": pending,
        }


def sign_in(db, request, response, owner):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db.execute(
        "DELETE FROM logins WHERE expires<=? OR digest=?",
        (now, digest(request.cookies.get(COOKIE, ""))),
    )
    db.execute("INSERT INTO logins VALUES(?,?,?)", (digest(token), owner, now + TTL))
    response.set_cookie(
        COOKIE,
        token,
        max_age=TTL,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https" or request.url.hostname not in LOCAL_HOSTS,
    )
    return {"ok": True}


@router.post("/signup")
def signup(data: Signup, request: Request, response: Response):
    password = data.password.get_secret_value()
    if not password.strip():
        raise HTTPException(
            422, "Choose a password with at least one non-space character."
        )
    hashed = hasher.hash(password)
    with database() as db:
        # Serialize the initial signup so only one account can bootstrap this installation.
        db.execute("BEGIN IMMEDIATE")
        first = db.execute("SELECT 1 FROM users LIMIT 1").fetchone() is None
        try:
            owner = db.execute(
                "INSERT INTO users(email,name,password_hash,admin) VALUES(?,?,?,?)",
                (data.email.casefold(), data.name, hashed, first),
            ).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(
                409, "This email is already registered. Try logging in."
            ) from None
        return sign_in(db, request, response, owner)


@router.post("/login")
def login(data: Credentials, request: Request, response: Response):
    email = data.email.casefold()
    now = int(time.time())
    with database() as db:
        db.execute("DELETE FROM attempts WHERE until<=?", (now,))
        attempt = db.execute(
            "SELECT failures FROM attempts WHERE email=?", (email,)
        ).fetchone()
        if attempt and attempt["failures"] >= 6:
            raise HTTPException(429, "Too many login attempts. Try again in 5 minutes.")
        row = db.execute(
            "SELECT id,password_hash FROM users WHERE email=?", (email,)
        ).fetchone()
        if row:
            try:
                hasher.verify(row["password_hash"], data.password.get_secret_value())
            except VerifyMismatchError:
                pass
            else:
                db.execute("DELETE FROM attempts WHERE email=?", (email,))
                return sign_in(db, request, response, row["id"])
        db.execute(
            """INSERT INTO attempts VALUES(?,1,?)
            ON CONFLICT(email) DO UPDATE SET failures=failures+1""",
            (email, now + 300),
        )
    raise HTTPException(401, "The email or password is incorrect.")


@router.post("/logout")
def logout(request: Request, response: Response):
    with database() as db:
        db.execute(
            "DELETE FROM logins WHERE digest=?",
            (digest(request.cookies.get(COOKIE, "")),),
        )
    response.delete_cookie(COOKIE)
    return {"ok": True}


@router.patch("/profile")
def profile(data: Profile, user=Depends(current)):
    with database() as db:
        db.execute("UPDATE users SET name=? WHERE id=?", (data.name, user["id"]))
    return {**user, "name": data.name}


@router.post("/workouts")
def save(data: Workout, user=Depends(current)):
    exercise = lookup(data.idExercise)
    if (
        not exercise
        or data.reps > data.goal
        or not supports_side(exercise.get("movement", data.idExercise), data.side)
    ):
        raise HTTPException(422, "Invalid session details.")
    with database() as db:
        db.execute(
            "INSERT OR IGNORE INTO workouts VALUES(?,?,?)",
            (user["id"], data.id, data.model_dump_json()),
        )
    return data


@router.delete("/workouts/{key}")
def remove(key: int, user=Depends(current)):
    with database() as db:
        db.execute("DELETE FROM workouts WHERE owner=? AND id=?", (user["id"], key))
    return {"ok": True}


@router.post("/admin/exercises", dependencies=[Depends(admin)])
def create_exercise(data: Exercise):
    base = CATALOG[data.movement]
    key = "custom-" + secrets.token_hex(10)
    name_key = data.name.casefold()
    if any(name_key == item["name"].casefold() for item in CATALOG.values()):
        raise HTTPException(409, "That exercise name is already taken.")
    definition = {
        **base,
        "movement": data.movement,
        "name": data.name,
        "goal": data.goal,
        "low": data.low,
        "high": data.high,
        "angle": round((data.low + data.high) / 2),
        "steps": [
            [step[0], desc] for step, desc in zip(base["steps"], data.instructions)
        ],
    }
    with database() as db:
        try:
            db.execute(
                "INSERT INTO exercises(id,name_key,definition) VALUES(?,?,?)",
                (key, name_key, json.dumps(definition)),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                409, "That name is in use. Check archived exercises too."
            ) from None
        return custom_catalog(db)


@router.patch("/admin/exercises/{key}", dependencies=[Depends(admin)])
def archive(key: str, data: Archive):
    with database() as db:
        changed = db.execute(
            "UPDATE exercises SET archived=? WHERE id=?", (data.archived, key)
        ).rowcount
        if not changed:
            raise HTTPException(404, "Custom exercise not found.")
        return custom_catalog(db)
