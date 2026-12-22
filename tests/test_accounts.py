from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend import accounts
from backend.app import app
from backend.tracker import Tracker
from test_tracker import pose

OWNER = dict(name="Owner", email="owner@example.org", password="temporary test only")
MEMBER = dict(
    name="Member", email="member@example.org", password="separate test account"
)
CUSTOM = dict(
    name="Half raise",
    movement="lateral",
    low=50,
    high=75,
    goal=4,
    instructions=["Start low.", "Lift halfway.", "Return."],
)


class AccountTest(TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(accounts, "DB", Path(folder) / "temp.sqlite3"))
        self.client = self.enterContext(
            TestClient(app, base_url="http://127.0.0.1", headers={"x-motive": "1"})
        )

    def state(self):
        return self.client.get("/api/state").json()

    def signup(self, data):
        response = self.client.post("/api/signup", json=data)
        self.assertEqual(response.status_code, 200, response.text)
        return self.state()["user"]

    def test_first_admin_and_access(self):
        self.assertEqual(self.state(), {"first": True, "user": None})
        self.assertEqual(
            self.client.post("/api/admin/exercises", json=CUSTOM).status_code, 401
        )
        with self.assertRaises(WebSocketDisconnect):
            with self.client.websocket_connect(
                "/api/track/lateral/both", headers={"origin": "http://127.0.0.1"}
            ):
                self.fail("camera accepted a logged-out user")
        self.assertTrue(self.signup(OWNER)["admin"])
        self.client.post("/api/logout")
        self.assertEqual(
            self.client.post("/api/signup", json={**MEMBER, "admin": True}).status_code,
            422,
        )
        self.assertFalse(self.signup(MEMBER)["admin"])
        self.assertEqual(
            self.client.post("/api/admin/exercises", json=CUSTOM).status_code, 403
        )

    def test_credentials_and_logout(self):
        self.signup(OWNER)
        cookie = self.client.cookies.get(accounts.COOKIE)
        self.client.post("/api/logout")
        self.assertIsNone(accounts.find_user(cookie))
        self.assertIsNone(self.state()["user"])
        creds = {"email": OWNER["email"].upper(), "password": OWNER["password"]}
        self.assertEqual(
            self.client.post("/api/signup", json={**OWNER, **creds}).status_code, 409
        )
        self.assertEqual(
            self.client.post(
                "/api/login", json={**creds, "password": "incorrect"}
            ).status_code,
            401,
        )
        self.assertEqual(self.client.post("/api/login", json=creds).status_code, 200)
        self.assertTrue(self.state()["user"]["admin"])
        self.assertNotIn("password_hash", self.state()["user"])
        self.assertEqual(
            self.client.post(
                "/api/logout", headers={"origin": "https://other.example"}
            ).status_code,
            403,
        )

    def test_profile_and_fixed_side_tracking(self):
        self.signup(OWNER)
        workout = dict(
            id=202,
            idExercise="squat",
            side="auto",
            model="full",
            reps=2,
            goal=5,
            form=90,
            seconds=9,
            samples=50,
            peak=57,
        )
        self.assertEqual(
            self.client.post("/api/workouts", json=workout).status_code, 200
        )
        self.assertEqual(self.state()["history"], [workout])
        for i, (movement, side) in enumerate(
            [
                ("extension", "auto"),
                ("legraise-left", "left"),
                ("legraise-right", "right"),
                ("legraise", "left"),
            ]
        ):
            valid = {**workout, "id": 203 + i, "idExercise": movement, "side": side}
            self.assertEqual(
                self.client.post("/api/workouts", json=valid).status_code, 200
            )
        wrong = {**workout, "idExercise": "legraise-right", "side": "left"}
        self.assertEqual(self.client.post("/api/workouts", json=wrong).status_code, 422)
        for movement in ("legraise-left", "legraise-right", "lateral"):
            bad = {**workout, "idExercise": movement}
            self.assertEqual(
                self.client.post("/api/workouts", json=bad).status_code, 422
            )
            with self.assertRaises(WebSocketDisconnect):
                with self.client.websocket_connect(
                    f"/api/track/{movement}/auto",
                    headers={"origin": "http://127.0.0.1"},
                ):
                    self.fail("auto was accepted outside a squat")

    def test_saved_results_are_private(self):
        self.signup(OWNER)
        workout = dict(
            id=101,
            idExercise="lateral",
            side="both",
            model="lite",
            reps=3,
            goal=5,
            form=95,
            seconds=12,
            samples=75,
            peak=87,
        )
        self.assertEqual(
            self.client.post("/api/workouts", json=workout).status_code, 200
        )
        self.client.post("/api/logout")
        self.signup(MEMBER)
        self.assertEqual(self.state()["history"], [])
        self.client.delete("/api/workouts/101")
        self.client.post("/api/logout")
        self.client.post(
            "/api/login", json={k: OWNER[k] for k in ("email", "password")}
        )
        self.assertEqual(self.state()["history"], [workout])
        self.client.delete("/api/workouts/101")
        self.assertEqual(self.state()["history"], [])

    def test_custom_tracking_and_archive(self):
        self.signup(OWNER)
        path = "/api/admin/exercises"
        for bad in (
            {"low": 80},
            {"high": 181},
            {"movement": "unrecognized"},
            {"instructions": [""]},
        ):
            self.assertEqual(
                self.client.post(path, json={**CUSTOM, **bad}).status_code, 422
            )
        created = self.client.post(path, json=CUSTOM).json()
        key = next(iter(created))
        rule = accounts.lookup(key)
        self.assertEqual(rule["goal"], 4)
        self.assertEqual(rule["steps"][1][1], "Lift halfway.")
        self.assertEqual(self.client.post(path, json=CUSTOM).status_code, 409)
        for tracker, expected in [
            (Tracker("lateral", "both", rule), 1),
            (Tracker("lateral", "both"), 0),
        ]:
            for n, deg in enumerate([0, 0, 60, 60, 0, 0]):
                result = tracker.update(pose(deg), n * 130)
            self.assertEqual(result["reps"], expected)
        self.client.patch(path + "/" + key, json={"archived": True})
        self.assertTrue(accounts.lookup(key)["archived"])
        self.client.patch(path + "/" + key, json={"archived": False})
        self.client.post("/api/logout")
        self.signup(MEMBER)
        self.assertIn(key, self.state()["custom"])
        self.assertEqual(
            self.client.patch(path + "/" + key, json={"archived": True}).status_code,
            403,
        )
