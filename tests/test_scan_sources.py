"""Scan "sources" breakdown: the backend streams per-source status/error.

These lock in the contract the redesigned scan panel relies on: every source
reports (scanning → done|failed) with an error message for hard failures, and
the full source list is grouped so the UI can show "N of M sources done".
"""
import unittest
from types import SimpleNamespace as NS
from unittest import mock

from backend import custom_scrapers as cs
from backend import scan_manager as sm
from backend.http_client import is_blocked_error, looks_blocked_html
from backend.scrapers import run_scan


class _Q:
    def __init__(self, rows):
        self._rows = rows

    def filter(self, *a, **k):
        return self

    def all(self):
        return self._rows


class _FakeDB:
    def __init__(self, custom_rows):
        self._custom = _Q(custom_rows)

    def query(self, model):
        return self._custom


class RunScanStatusTests(unittest.TestCase):
    def test_blocked_source_reports_blocked(self):
        def boom(q):
            raise RuntimeError("HTTP 403")

        events = []

        def prog(name, added, total, status=None, error=""):
            events.append((name, status, error))

        with mock.patch("backend.scrapers.QUERY_SOURCES", [("hiringcafe", boom)]):
            jobs, counts, health = run_scan(
                queries=["pm"], enabled_sources=["hiringcafe"], on_progress=prog
            )

        self.assertEqual(jobs, [])
        self.assertTrue(
            any(e[0] == "hiringcafe" and e[1] == "blocked" and "403" in e[2] for e in events),
            events,
        )

    def test_real_error_reports_failed(self):
        def boom(q):
            raise RuntimeError("timeout")

        events = []

        def prog(name, added, total, status=None, error=""):
            events.append((name, status, error))

        with mock.patch("backend.scrapers.QUERY_SOURCES", [("remoteok", boom)]):
            jobs, counts, health = run_scan(
                queries=["pm"], enabled_sources=["remoteok"], on_progress=prog
            )

        self.assertEqual(jobs, [])
        self.assertTrue(
            any(e[0] == "remoteok" and e[1] == "failed" and "timeout" in e[2] for e in events),
            events,
        )

    def test_healthy_source_reports_done(self):
        def ok(q):
            return [{"url": "https://ex.com/a", "title": "PM"}]

        events = []

        def prog(name, added, total, status=None, error=""):
            events.append((name, status, error))

        with mock.patch("backend.scrapers.QUERY_SOURCES", [("remoteok", ok)]):
            jobs, counts, health = run_scan(
                queries=["pm"], enabled_sources=["remoteok"], on_progress=prog
            )

        self.assertEqual(len(jobs), 1)
        self.assertTrue(any(e[0] == "remoteok" and e[1] == "done" for e in events), events)


class RunCustomSourcesStatusTests(unittest.TestCase):
    def test_broken_custom_source_reports_failed(self):
        def boom(url, label=""):
            raise RuntimeError("HTTP 404")

        events = []

        def prog(name, added, total, status=None, error=""):
            events.append((name, status, error))

        src = NS(kind="url", value="https://ex.com/job", label="")
        with mock.patch.dict(cs._DISPATCH, {"url": boom}):
            jobs, counts = cs.run_custom_sources([src], on_progress=prog)

        self.assertEqual(jobs, [])
        self.assertTrue(any(e[1] == "failed" and "404" in e[2] for e in events), events)


class BlockClassificationTests(unittest.TestCase):
    def test_block_vs_error_reasons(self):
        for reason in ("HTTP 403", "HTTP 429", "blocked by Cloudflare (HTTP 403)",
                       "blocked by robots.txt", "blocked by the site (captcha / access denied)"):
            self.assertTrue(is_blocked_error(reason), reason)
        for reason in ("timeout", "request failed", "HTTP 404", "HTTP 500",
                       "invalid JSON response", "no parser matched this page",
                       "could not parse feed: no element found"):
            self.assertFalse(is_blocked_error(reason), reason)

    def test_block_page_detection(self):
        self.assertTrue(looks_blocked_html("<title>Just a moment...</title>"))
        self.assertTrue(looks_blocked_html("Access Denied — you are a robot"))
        self.assertFalse(looks_blocked_html("<title>Senior Product Manager at Acme</title>"))


class BuildSourceListTests(unittest.TestCase):
    def test_groups_boards_companies_custom(self):
        companies = [NS(ats="greenhouse", slug="stripe", name="Stripe")]
        customs = [NS(kind="url", value="https://jadarat.sa", label="")]
        db = _FakeDB(customs)

        with mock.patch.object(sm, "enabled_companies", return_value=companies):
            sources = sm._build_source_list(db, ["weworkremotely"])

        self.assertEqual(
            [s["key"] for s in sources],
            ["weworkremotely", "company:greenhouse:stripe", "url:https://jadarat.sa"],
        )
        self.assertEqual(sources[0]["group"], "board")
        self.assertEqual(sources[0]["name"], "We Work Remotely")
        self.assertEqual(sources[1]["group"], "company")
        self.assertEqual(sources[1]["name"], "Stripe")
        self.assertEqual(sources[2]["group"], "custom")
        self.assertEqual(sources[2]["name"], "jadarat.sa")


if __name__ == "__main__":
    unittest.main()
