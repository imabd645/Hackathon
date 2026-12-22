from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import accounts
from backend.app import app
from test_accounts import OWNER, CUSTOM

PLAN = dict(
    exercise="legraise-left", side="left", kind="suggested", goal=5, note="Demo"
)
WORKOUT = dict(
    id=1700000000000,
    idExercise="legraise-left",
    side="left",
    model="full",
    reps=3,
    goal=5,
    form=91,
    seconds=13,
    samples=60,
    peak=42,
)


class CareTest(TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(accounts, "DB", Path(folder) / "temp.sqlite3"))
        self.admin = self.account("owner")
        self.doctor = self.account("doctor")
        self.patient = self.account("patient")
        self.other = self.account("other")

    def account(self, name):
        client = self.enterContext(
            TestClient(app, base_url="http://127.0.0.1", headers={"x-motive": "1"})
        )
        self.assertEqual(
            client.post(
                "/api/signup",
                json={**OWNER, "email": name + "@example.org", "name": name},
            ).status_code,
            200,
        )
        return client

    def invite(self):
        for email in ("doctor@example.org", "other@example.org"):
            self.assertEqual(
                self.admin.post(
                    "/api/admin/doctors", json={"email": email}
                ).status_code,
                200,
            )
        self.assertEqual(
            self.doctor.post(
                "/api/care/invite", json={"email": "patient@example.org"}
            ).status_code,
            200,
        )
        connection = self.doctor.get("/api/care").json()["patients"][0]
        self.assertIsNone(connection["name"])
        self.assertEqual(self.patient.get("/api/state").json()["pending"], 1)
        return "/api/care/" + str(connection["id"])

    def test_requires_grant_and_acceptance(self):
        address = {"email": "patient@example.org"}
        self.assertEqual(
            self.doctor.post("/api/admin/doctors", json=address).status_code, 403
        )
        self.assertEqual(
            self.doctor.post("/api/care/invite", json=address).status_code, 403
        )
        path = self.invite()
        self.assertEqual(self.admin.get(path + "/progress").status_code, 403)
        self.assertEqual(
            self.doctor.post("/api/care/invite", json=address).status_code, 409
        )
        self.assertEqual(
            self.doctor.post(
                "/api/care/invite", json={"email": "doctor@example.org"}
            ).status_code,
            422,
        )
        self.assertEqual(self.doctor.get(path + "/progress").status_code, 404)
        self.assertEqual(self.doctor.post(path + "/plan", json=PLAN).status_code, 404)
        self.assertEqual(self.doctor.post(path + "/accept").status_code, 404)
        self.assertEqual(self.other.delete(path).status_code, 404)
        self.assertEqual(self.patient.delete(path).status_code, 200)
        self.assertEqual(self.doctor.get("/api/care").json()["patients"], [])

    def test_private_plan_and_review(self):
        self.patient.post("/api/workouts", json=WORKOUT)
        self.patient.put("/api/chat/profile", json={"adult": True, "gender": "Woman"})
        path = self.invite()
        self.assertEqual(self.patient.post(path + "/accept").status_code, 200)
        self.assertEqual(self.patient.get("/api/state").json()["pending"], 0)
        for update in (
            {"side": "right"},
            {"exercise": "missing"},
            {"goal": 31},
            {"kind": "wrong"},
            {"note": "a" * 301},
        ):
            self.assertEqual(
                self.doctor.post(path + "/plan", json={**PLAN, **update}).status_code,
                422,
            )
        self.assertEqual(self.other.get(path + "/progress").status_code, 404)
        self.assertEqual(self.other.post(path + "/plan", json=PLAN).status_code, 404)
        self.assertEqual(self.patient.post(path + "/plan", json=PLAN).status_code, 403)
        added = self.doctor.post(path + "/plan", json=PLAN).json()
        item = added[0]["id"]
        self.assertEqual(
            self.patient.get("/api/care").json()["doctors"][0]["plan"], added
        )
        edited = self.doctor.post(
            path + "/plan", json={**PLAN, "kind": "assigned", "goal": 8}
        ).json()
        self.assertEqual(edited, [{**PLAN, "kind": "assigned", "goal": 8, "id": item}])
        progress = self.doctor.get(path + "/progress").json()
        self.assertEqual(progress, {"history": [WORKOUT], "plan": edited, "custom": {}})
        self.assertEqual(
            self.other.delete(path + "/plan/" + str(item)).status_code, 404
        )
        self.assertEqual(self.doctor.delete(path + "/plan/" + str(item)).json(), [])
        self.doctor.post(path + "/plan", json=PLAN)
        self.patient.delete(path)
        self.assertEqual(self.doctor.get(path + "/progress").status_code, 404)
        self.assertEqual(self.patient.get("/api/state").json()["history"], [WORKOUT])
        new_path = self.invite()
        self.assertNotEqual(path, new_path)
        self.patient.post(new_path + "/accept")
        self.assertEqual(self.doctor.get(new_path + "/progress").json()["plan"], [])

    def test_custom_and_revoke(self):
        path = self.invite()
        self.patient.post(path + "/accept")
        exercise = next(
            iter(self.admin.post("/api/admin/exercises", json=CUSTOM).json())
        )
        custom = {**PLAN, "exercise": exercise, "side": "both"}
        self.assertEqual(self.doctor.post(path + "/plan", json=custom).status_code, 200)
        self.admin.patch("/api/admin/exercises/" + exercise, json={"archived": True})
        self.assertEqual(self.doctor.post(path + "/plan", json=custom).status_code, 422)
        key = self.doctor.get("/api/state").json()["user"]["id"]
        self.admin.delete("/api/admin/doctors/" + str(key))
        self.assertEqual(self.doctor.get(path + "/progress").status_code, 403)
        self.assertFalse(self.doctor.get("/api/state").json()["user"]["doctor"])
        self.assertEqual(self.patient.get("/api/care").json()["doctors"], [])
