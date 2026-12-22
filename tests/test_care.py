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
        self.assertEqual(self.doctor.post(path + "/accept").status_code, 403)
        self.assertEqual(self.admin.post(path + "/accept").status_code, 404)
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

    def test_completions_only_include_saved_goals_for_connected_patients(self):
        path = self.invite()
        feed = "/api/care/completions"
        key = int(path.split("/")[-1])
        self.assertEqual(self.patient.get(feed).status_code, 403)
        self.assertEqual(self.admin.get(feed).status_code, 403)
        complete = {**WORKOUT, "reps": 5}
        self.patient.post("/api/workouts", json=complete)
        self.patient.post("/api/workouts", json=complete)
        self.patient.post("/api/workouts", json={**WORKOUT, "id": WORKOUT["id"] + 1})
        self.assertEqual(self.doctor.get(feed).json()["items"], [])
        self.patient.post(path + "/accept")
        self.assertEqual(self.other.get(feed).json()["items"], [])
        self.assertEqual(
            self.other.get(feed, params={"connection": key}).status_code, 404
        )
        (entry,) = self.doctor.get(feed).json()["items"]
        self.assertEqual(entry["connection"], key)
        self.assertEqual(entry["name"], "patient")
        self.assertEqual(entry["completedAt"], WORKOUT["id"])
        self.assertEqual(entry["exercise"], "legraise-left")
        self.assertEqual(entry["reps"], 5)
        self.patient.delete("/api/workouts/" + str(WORKOUT["id"]))
        self.assertEqual(self.doctor.get(feed).json()["items"], [])
        self.patient.post("/api/workouts", json=complete)
        self.patient.delete(path)
        self.assertEqual(self.doctor.get(feed).json()["items"], [])

    def test_completions_filter_and_paging(self):
        path = self.invite()
        self.patient.post(path + "/accept")
        self.doctor.post("/api/care/invite", json={"email": "owner@example.org"})
        key = self.admin.get("/api/care").json()["doctors"][0]["id"]
        self.admin.post(f"/api/care/{key}/accept")
        complete = {**WORKOUT, "reps": 5}
        self.admin.post("/api/workouts", json=complete)
        for n in range(25):
            self.patient.post(
                "/api/workouts", json={**complete, "id": WORKOUT["id"] + n}
            )
        feed = "/api/care/completions"
        first = self.doctor.get(feed).json()
        self.assertTrue(first["more"])
        self.assertEqual(first["items"][0]["completedAt"], WORKOUT["id"] + 24)
        second = self.doctor.get(feed, params={"page": 2}).json()
        self.assertFalse(second["more"])
        self.assertEqual(len(second["items"]), 1)
        self.assertNotIn(second["items"][0], first["items"])
        filtered = self.doctor.get(feed, params={"connection": key}).json()
        self.assertEqual([i["name"] for i in filtered["items"]], ["owner"])

    def test_doctors_have_no_patient_portal(self):
        path = self.invite()
        self.patient.post(path + "/accept")
        self.assertEqual(
            self.doctor.post(
                "/api/care/invite", json={"email": "other@example.org"}
            ).status_code,
            422,
        )
        self.admin.post("/api/admin/doctors", json={"email": "patient@example.org"})
        self.assertEqual(self.patient.get("/api/care").json()["doctors"], [])
        self.assertEqual(self.patient.post(path + "/accept").status_code, 403)
        self.assertEqual(self.doctor.get(path + "/progress").status_code, 404)
        self.assertEqual(self.doctor.get("/api/care").json()["patients"], [])
        key = self.patient.get("/api/state").json()["user"]["id"]
        self.admin.delete(f"/api/admin/doctors/{key}")
        self.assertEqual(self.doctor.get(path + "/progress").status_code, 404)
        self.assertEqual(self.patient.post(path + "/accept").status_code, 200)
        self.assertEqual(self.doctor.get(path + "/progress").status_code, 200)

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
