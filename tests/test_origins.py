from unittest import TestCase
from unittest.mock import patch

from starlette.requests import HTTPConnection

from backend import origins


class OriginTest(TestCase):
    def test_configuration(self):
        self.assertEqual(origins.public_origin(""), "")
        self.assertEqual(
            origins.public_origin("https://DEMO.example.org:443/"),
            "https://demo.example.org",
        )
        for invalid in (
            "http://demo.example.org",
            "https://*.example.org",
            "https://user@demo.example.org",
            "https://demo.example.org/site",
            "https://demo.example.org?x=1",
            "https://demo.example.org:70000",
        ):
            with self.subTest(origin=invalid), self.assertRaises(ValueError):
                origins.public_origin(invalid)

    def test_render_defaults_and_override(self):
        host = "my-demo.onrender.com"
        url = "https://" + host
        self.assertEqual(origins.configured_origin({}), "")
        self.assertEqual(
            origins.configured_origin({"RENDER_EXTERNAL_HOSTNAME": host}), url
        )
        env = {"RENDER_EXTERNAL_URL": url, "MOTIVE_PUBLIC_ORIGIN": ""}
        self.assertEqual(origins.configured_origin(env), url)
        env["MOTIVE_PUBLIC_ORIGIN"] = "https://demo.example.org"
        self.assertEqual(origins.configured_origin(env), "https://demo.example.org")

    def test_proxy_host_and_port_must_match_for_http_and_websocket(self):
        def expected(host, scheme):
            return origins.expected_origin(
                HTTPConnection(
                    {
                        "type": "http" if scheme == "http" else "websocket",
                        "scheme": scheme,
                        "path": "/",
                        "headers": [(b"host", host.encode())],
                    }
                )
            )

        public = "https://demo.example.org:8443"
        for scheme in ("http", "ws"):
            with (
                self.subTest(scheme=scheme),
                patch.object(origins, "PUBLIC_ORIGIN", public),
            ):
                self.assertEqual(expected("demo.example.org:8443", scheme), public)
                self.assertIsNone(expected("demo.example.org", scheme))
                self.assertIsNone(expected("other.example.org:8443", scheme))
                self.assertEqual(
                    expected("localhost:8080", scheme), "http://localhost:8080"
                )
            with patch.object(origins, "PUBLIC_ORIGIN", ""):
                self.assertIsNone(expected("demo.example.org:8443", scheme))
