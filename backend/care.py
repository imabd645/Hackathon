"""Doctor access, patient consent and per-connection exercise plans."""

from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import EmailStr, Field

from .accounts import Input, admin, current, custom_catalog, database, saved_workouts
from .tracker import CATALOG, supports_side

router = APIRouter(prefix="/api")


class Address(Input):
    email: EmailStr


class Assignment(Input):
    exercise: str = Field(min_length=1, max_length=64)
    side: Literal["left", "right", "both", "auto"]
    goal: int = Field(strict=True, ge=1, le=30)
    kind: Literal["assigned", "suggested"]
    note: str = Field(default="", max_length=300)


def doctor(user=Depends(current)):
    if not user["doctor"]:
        raise HTTPException(403, "Doctor access required.")
    return user["id"]


def account_id(db, address):
    row = db.execute(
        "SELECT id FROM users WHERE email=?", (address.email.casefold(),)
    ).fetchone()
    if not row:
        raise HTTPException(
            404,
            "Ask the person to create a Motive account first and check their email address.",
        )
    return row["id"]


@router.get("/admin/doctors", dependencies=[Depends(admin)])
def list_doctors():
    with database() as db:
        return [
            dict(row)
            for row in db.execute(
                "SELECT id,name,email FROM doctors JOIN users USING(id) ORDER BY name"
            )
        ]


@router.post("/admin/doctors", dependencies=[Depends(admin)])
def grant(address: Address):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        key = account_id(db, address)
        if db.execute("INSERT OR IGNORE INTO doctors VALUES(?)", (key,)).rowcount:
            # A former patient must opt in again if they return to the patient role.
            db.execute("UPDATE connections SET accepted=0 WHERE patient=?", (key,))
    return {"ok": True}


@router.delete("/admin/doctors/{key}", dependencies=[Depends(admin)])
def revoke(key: int):
    with database() as db:
        db.execute("DELETE FROM doctors WHERE id=?", (key,))
    return {"ok": True}


def plan(db, connection):
    return [
        dict(row)
        for row in db.execute(
            "SELECT id,exercise,side,goal,kind,note FROM plans WHERE connection=? ORDER BY id DESC",
            (connection,),
        )
    ]


@router.get("/care")
def overview(user=Depends(current)):
    with database() as db:
        db.execute("BEGIN")
        doctors = [
            {**row, "plan": plan(db, row["id"]) if row["accepted"] else []}
            for row in db.execute(
                """SELECT c.id,c.accepted,u.name,u.email FROM patient_connections c
                JOIN users u ON u.id=c.doctor WHERE c.patient=? ORDER BY c.accepted,c.id DESC""",
                (user["id"],),
            )
        ]
        patients = [
            dict(row)
            for row in db.execute(
                """SELECT c.id,c.accepted,u.email,CASE WHEN c.accepted THEN u.name END AS name
            FROM patient_connections c JOIN users u ON u.id=c.patient WHERE c.doctor=?
            ORDER BY c.accepted DESC,u.name""",
                (user["id"],),
            )
        ]
        return {"doctors": doctors, "patients": patients, "custom": custom_catalog(db)}


@router.get("/care/completions")
def completions(
    owner=Depends(doctor),
    connection: int | None = Query(default=None, gt=0, lt=2**63),
    page: int = Query(default=1, ge=1, le=1_000_000),
):
    # Workout IDs are finish times in epoch milliseconds, captured before the
    # save prompt. Derive the feed from saved rows so deletion/revocation applies
    # immediately and retries cannot create duplicate notifications.
    size = 25
    with database() as db:
        db.execute("BEGIN")
        if connection is not None:
            authorized_patient(db, connection, owner)
        rows = db.execute(
            """SELECT c.id AS connection, u.name, u.email, w.id AS completedAt,
                      json_extract(w.data,'$.idExercise') AS exercise,
                      json_extract(e.definition,'$.name') AS customName,
                      json_extract(w.data,'$.side') AS side,
                      json_extract(w.data,'$.reps') AS reps,
                      json_extract(w.data,'$.goal') AS goal,
                      json_extract(w.data,'$.seconds') AS seconds
               FROM patient_connections c
               JOIN users u ON u.id=c.patient
               JOIN workouts w ON w.owner=c.patient
               LEFT JOIN exercises e ON e.id=json_extract(w.data,'$.idExercise')
               WHERE c.doctor=? AND c.accepted
                 AND (? IS NULL OR c.id=?)
                 AND json_extract(w.data,'$.reps')=json_extract(w.data,'$.goal')
               ORDER BY w.id DESC,c.id DESC
               LIMIT ? OFFSET ?""",
            (owner, connection, connection, size + 1, (page - 1) * size),
        ).fetchall()
        return {"items": [dict(row) for row in rows[:size]], "more": len(rows) > size}


@router.post("/care/invite")
def invite(address: Address, owner=Depends(doctor)):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        patient = account_id(db, address)
        if owner == patient:
            raise HTTPException(422, "Choose a different account.")
        if db.execute("SELECT 1 FROM doctors WHERE id=?", (patient,)).fetchone():
            raise HTTPException(422, "Doctor accounts cannot be invited as patients.")
        if not db.execute(
            "INSERT OR IGNORE INTO connections(doctor,patient) VALUES(?,?)",
            (owner, patient),
        ).rowcount:
            raise HTTPException(409, "This patient is already connected or invited.")
    return {"ok": True}


@router.post("/care/{key}/accept")
def accept(key: int, user=Depends(current)):
    if user["doctor"]:
        raise HTTPException(403, "Only patient accounts can accept invitations.")
    with database() as db:
        if not db.execute(
            """UPDATE connections SET accepted=1 WHERE id=? AND patient=? AND NOT accepted
               AND patient NOT IN (SELECT id FROM doctors)""",
            (key, user["id"]),
        ).rowcount:
            raise HTTPException(404, "Invitation unavailable.")
    return {"ok": True}


@router.delete("/care/{key}")
def disconnect(key: int, user=Depends(current)):
    with database() as db:
        if not db.execute(
            "DELETE FROM connections WHERE id=? AND (patient=? OR doctor=?)",
            (key, user["id"], user["id"]),
        ).rowcount:
            raise HTTPException(404, "Connection unavailable.")
    return {"ok": True}


def authorized_patient(db, key, owner):
    row = db.execute(
        """SELECT patient FROM patient_connections
                      WHERE id=? AND doctor=? AND accepted""",
        (key, owner),
    ).fetchone()
    if not row:
        raise HTTPException(
            404, "Patient access unavailable. Refresh the patient list."
        )
    return row["patient"]


@router.get("/care/{key}/progress")
def progress(key: int, owner=Depends(doctor)):
    with database() as db:
        db.execute("BEGIN")
        patient = authorized_patient(db, key, owner)
        return {
            "history": saved_workouts(db, patient),
            "plan": plan(db, key),
            "custom": custom_catalog(db),
        }


@router.post("/care/{key}/plan")
def assign(key: int, item: Assignment, owner=Depends(doctor)):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        authorized_patient(db, key, owner)
        rule = CATALOG.get(item.exercise) or custom_catalog(db).get(item.exercise)
        if (
            not rule
            or rule.get("archived")
            or item.exercise == "legraise"
            or not supports_side(rule.get("movement", item.exercise), item.side)
        ):
            raise HTTPException(422, "Select an active exercise and supported side.")
        db.execute(
            """INSERT INTO plans(connection,exercise,side,goal,kind,note)
                      VALUES(?,?,?,?,?,?) ON CONFLICT(connection,exercise,side)
                      DO UPDATE SET goal=excluded.goal,kind=excluded.kind,note=excluded.note""",
            (key, item.exercise, item.side, item.goal, item.kind, item.note.strip()),
        )
        return plan(db, key)


@router.delete("/care/{key}/plan/{item}")
def remove(key: int, item: int, owner=Depends(doctor)):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        authorized_patient(db, key, owner)
        if not db.execute(
            "DELETE FROM plans WHERE connection=? AND id=?", (key, item)
        ).rowcount:
            raise HTTPException(404, "Plan entry unavailable.")
        return plan(db, key)
