"""Privacy guard: the local API must not be readable by other origins.

These tests exercise the middleware in backend/main.py directly (via
FastAPI's TestClient), so they need no network and no database:

  * a request from the wrong origin can't read data (CORS gives it no
    Access-Control-Allow-Origin, and a preflight is refused),
  * a request without the per-launch token is 401,
  * a request with the wrong token is 401,
  * a request with a non-loopback Host header is 403 (DNS rebinding),
  * a request with the right token works,
  * /health stays open for the shell's watchdog.

The app is imported once; the token is patched per test.
"""
import unittest

from fastapi.testclient import TestClient

from backend.main import app

BASE = "http://127.0.0.1:8000"
TOKEN = "test-secret-token"


def client(token=TOKEN, base=BASE):
    import backend.main as main

    main.COPILOT_TOKEN = token
    return TestClient(app, base_url=base)


class PrivacyTests(unittest.TestCase):
    def test_missing_token_is_401(self):
        c = client()
        r = c.get("/api/profile")
        self.assertEqual(r.status_code, 401)

    def test_wrong_token_is_401(self):
        c = client()
        r = c.get("/api/profile", headers={"X-Copilot-Token": "wrong"})
        self.assertEqual(r.status_code, 401)

    def test_correct_token_works(self):
        c = client()
        # /health is token-exempt; use a real route that also needs no DB work
        # at the guard layer. The route itself would hit the DB, so assert the
        # guard let it through rather than a specific 200.
        r = c.get("/api/settings/companies", headers={"X-Copilot-Token": TOKEN})
        self.assertNotIn(r.status_code, (401, 403))

    def test_health_stays_open_without_token(self):
        c = client()
        r = c.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["service"], "career-copilot")

    def test_bad_host_is_rejected(self):
        c = client()
        r = c.get(
            "/health",
            headers={"Host": "evil.example.com", "X-Copilot-Token": TOKEN},
        )
        self.assertEqual(r.status_code, 403)

    def test_localhost_host_is_allowed(self):
        c = client(token=TOKEN, base="http://localhost:8000")
        r = c.get("/health")
        self.assertEqual(r.status_code, 200)

    def test_wrong_origin_preflight_is_refused(self):
        # A browser on another origin asking to send X-Copilot-Token must be
        # told by the CORS layer that the origin is disallowed.
        c = client()
        r = c.options(
            "/api/profile",
            headers={
                "Origin": "http://evil.example.com",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "x-copilot-token",
            },
        )
        self.assertNotEqual(r.status_code, 200)

    def test_allowed_origin_preflight_ok(self):
        c = client()
        r = c.options(
            "/api/profile",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "x-copilot-token",
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("access-control-allow-origin"), "http://localhost:5173")

    def test_disallowed_origin_gets_no_allow_header(self):
        # A simple (non-preflight) request from a hostile origin still reaches
        # the guard, but the response carries no Access-Control-Allow-Origin, so
        # the hostile page's JavaScript cannot read the body.
        c = client()
        r = c.get(
            "/health",
            headers={"Origin": "http://evil.example.com"},
        )
        self.assertNotIn("access-control-allow-origin", {k.lower() for k in r.headers})


if __name__ == "__main__":
    unittest.main()
