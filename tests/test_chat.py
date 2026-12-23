import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from backend import accounts, chat
from backend.app import app
from test_accounts import OWNER


class ChatTest(TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(accounts, "DB", Path(folder) / "temp.sqlite3"))
        self.enterContext(
            patch.dict(
                os.environ,
                GEMINI_API_KEY="fake-secret",
                GEMINI_MODEL="gemini-test",
                GEMINI_PAID_SERVICE="0",
            )
        )
        self.enterContext(patch.object(chat, "requests", chat.deque()))
        self.post = self.enterContext(patch("httpx.AsyncClient.post"))
        self.client = self.enterContext(
            TestClient(app, base_url="http://127.0.0.1", headers={"x-motive": "1"})
        )
        self.assertEqual(self.client.get("/api/chat").status_code, 401)
        self.assertEqual(self.ask("arms").status_code, 401)
        self.assertEqual(self.client.post("/api/signup", json=OWNER).status_code, 200)

        self.profile = {
            "adult": True,
            "age": "35–44",
            "gender": "Woman",
            "gemini": True,
            "share": False,
        }
        self.assertEqual(
            self.client.put("/api/chat/profile", json=self.profile).status_code, 200
        )

    def ask(self, text, **options):
        return self.client.post(
            "/api/chat",
            json={"message": text, **options},
        )

    def provider(self, ids):
        part = {
            "text": json.dumps(
                {"message": "These previews show overhead reaching.", "exercises": ids}
            )
        }
        self.post.return_value = httpx.Response(
            200,
            request=httpx.Request("POST", "https://example.org"),
            json={"candidates": [{"content": {"parts": [part]}}]},
        )

    def test_validation(self):
        self.assertEqual(
            self.client.put("/api/chat/profile", json={"adult": False}).status_code, 403
        )
        self.assertEqual(
            self.client.put(
                "/api/chat/profile", json={**self.profile, "age": "16"}
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.put(
                "/api/chat/profile", json={**self.profile, "share": True}
            ).status_code,
            422,
        )
        for message in ("  ", "x" * 601):
            self.assertEqual(self.ask(message).status_code, 422)
        self.assertEqual(self.ask("arms", previous=["unknown"]).status_code, 422)
        self.assertEqual(self.ask("arms", gender="female").status_code, 422)
        self.post.assert_not_called()

    def test_local_guide(self):
        for query in (
            "knee pain",
            "I cannot lift my arm",
            "my shoulder hurts",
            "after hip surgery",
            "chest pressure",
            "trouble breathing",
            "check my camera",
            "reps not counting",
            "hello",
        ):
            result = self.ask(query).json()
            self.assertEqual(result["source"], "guide", query)
            self.assertFalse(result["exercises"], query)
        self.assertIn("emergency", self.ask("sudden chest pain").json()["message"])
        self.assertIn("clinician", self.ask("knee injury").json()["message"])
        self.client.put("/api/chat/profile", json={"adult": True})
        self.assertEqual(
            self.ask("right side leg raise").json()["exercises"],
            ["legraise-right"],
        )
        os.environ["GEMINI_API_KEY"] = ""
        self.assertEqual(
            self.client.get("/api/chat").json(),
            {
                "configured": False,
                "paid": False,
                "profile": {**self.profile, "age": "", "gender": "", "gemini": False},
            },
        )
        self.assertEqual(self.ask("seated exercise").json()["exercises"], ["extension"])
        steps = self.ask("How do I do that?", previous=["legraise-left"]).json()
        self.assertIn("straight left leg", steps["message"])
        self.assertNotIn("{side}", steps["message"])
        self.assertEqual(
            self.ask("right instead", previous=["legraise-left"]).json()["exercises"],
            ["legraise-right"],
        )
        self.assertEqual(
            self.ask("Show me a mini squat").json()["exercises"], ["squat"]
        )
        self.assertEqual(
            self.ask("another one", previous=["lateral", "overhead"]).json()[
                "exercises"
            ][0],
            "press",
        )
        self.post.assert_not_called()

    def test_gemini_request_is_restricted(self):
        self.provider(["overhead"])
        result = self.ask("I am Anna, age 52, and want to reach a high shelf")
        self.assertEqual(result.json()["source"], "gemini")
        self.assertEqual(result.json()["exercises"], ["overhead"])
        url = self.post.call_args.args[0]
        self.assertTrue(url.endswith("gemini-test:generateContent"))
        self.assertNotIn("fake-secret", url + result.text)
        payload = self.post.call_args.kwargs
        self.assertEqual(payload["headers"]["x-goog-api-key"], "fake-secret")
        data = json.dumps(payload["json"])
        for value in (
            "Anna",
            "Woman",
            "preferences",
            "52",
            "high shelf",
            OWNER["name"],
            OWNER["email"],
            "fake-secret",
        ):
            self.assertNotIn(value, data)
        self.assertIn("overhead reach", data)

    def test_render_key_added_after_profile_saved(self):
        os.environ["GEMINI_API_KEY"] = ""
        self.client.put("/api/chat/profile", json={**self.profile, "gemini": False})
        self.assertFalse(self.client.get("/api/chat").json()["configured"])
        os.environ["GEMINI_API_KEY"] = ' "fake-secret" '
        os.environ["GEMINI_MODEL"] = "models/gemini-test"
        self.assertTrue(self.client.get("/api/chat").json()["configured"])
        self.assertEqual(self.ask("Reaching overhead").json()["source"], "library")
        self.post.assert_not_called()
        self.client.put("/api/chat/profile", json=self.profile)
        self.provider(["overhead"])
        for query in ("Reaching overhead", "Suggest an exercise", "Show me exercises"):
            self.assertEqual(self.ask(query).json()["source"], "gemini")
            args, kwargs = self.post.call_args
            self.assertTrue(args[0].endswith("/models/gemini-test:generateContent"))
            self.assertEqual(kwargs["headers"]["x-goog-api-key"], "fake-secret")
            self.assertNotIn(query, json.dumps(kwargs["json"]))
        self.assertEqual(self.post.call_count, 3)
        self.assertTrue(self.ask("Hello").json()["explore"])
        self.assertNotIn("explore", self.ask("suggest exercises for knee pain").json())
        self.assertEqual(self.post.call_count, 3)

    def test_provider_diagnostics_are_redacted(self):
        for status, reason, issue in (
            (400, "API_KEY_INVALID", "key"),
            (400, "UNKNOWN", "request"),
            (403, "UNKNOWN", "permission"),
            (404, "UNKNOWN", "model"),
            (429, "UNKNOWN", "quota"),
            (503, "UNKNOWN", "provider"),
        ):
            self.post.return_value = httpx.Response(
                status,
                request=httpx.Request("POST", "https://example.org/fake-secret"),
                json={
                    "error": {"message": "fake-secret", "details": [{"reason": reason}]}
                },
            )
            with self.assertLogs(chat.logger, level="WARNING") as logs:
                result = self.ask("private-message Reaching overhead")
            self.assertEqual(result.json()["source"], "fallback")
            self.assertEqual(result.json()["issue"], issue)
            self.assertIn(f"http_status={status}", logs.output[0])
            for private in ("fake-secret", "private-message"):
                self.assertNotIn(private, result.text + str(logs.output))
        os.environ["GEMINI_MODEL"] = "bad/path"
        self.assertEqual(self.ask("arms").json()["issue"], "model")
        self.assertEqual(self.post.call_count, 6)

    def test_persist_and_reuse_per_account(self):
        os.environ["GEMINI_PAID_SERVICE"] = "1"
        profile = {**self.profile, "share": True}
        self.client.put("/api/chat/profile", json=profile)
        self.client.post("/api/logout")
        self.client.post("/api/signup", json={**OWNER, "email": "another@example.org"})
        self.assertIsNone(self.client.get("/api/chat").json()["profile"])
        self.assertEqual(self.ask("arms").status_code, 403)
        self.client.post("/api/logout")
        self.client.post(
            "/api/login", json={"email": OWNER["email"], "password": OWNER["password"]}
        )
        self.assertEqual(self.client.get("/api/chat").json()["profile"], profile)
        self.provider(["overhead"])
        for query in ("shoulders", "reaching overhead"):
            self.assertEqual(self.ask(query).json()["source"], "gemini")
            payload = self.post.call_args.kwargs["json"]
            context = json.loads(payload["contents"][0]["parts"][0]["text"])
            self.assertEqual(
                context["preferences"],
                {"age": profile["age"], "gender": profile["gender"]},
            )
        os.environ["GEMINI_PAID_SERVICE"] = "0"
        self.ask("shoulders")
        self.assertNotIn("Woman", str(self.post.call_args))
        self.client.delete("/api/chat/profile")
        self.assertIsNone(self.client.get("/api/chat").json()["profile"])
        self.assertEqual(self.ask("arms").status_code, 403)

    def test_failure_and_quota(self):
        for ids in (["legraise"], ["other"], ["squat"], ["overhead", "overhead"]):
            self.provider(ids)
            self.assertEqual(self.ask("reach up").json()["issue"], "response")
        self.post.side_effect = httpx.TimeoutException("fake-secret")
        for _ in range(6):
            result = self.ask("reach up")
            self.assertNotIn("fake-secret", result.text)
            self.assertEqual(result.json()["source"], "fallback")
            self.assertEqual(result.json()["issue"], "timeout")
        self.assertEqual(self.ask("reach up").status_code, 429)
        self.assertEqual(self.post.call_count, 10)
