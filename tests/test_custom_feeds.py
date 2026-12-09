"""Custom job feeds: RSS/Atom and JSON, detected automatically."""
import json
import unittest
from unittest import mock

from backend import custom_scrapers as cs

RSS = b"""<?xml version="1.0"?>
<rss version="2.0"><channel>
<item><title>Acme Corp: Senior Product Manager</title><link>https://ex.com/1</link>
<description>&lt;p&gt;Lead the roadmap&lt;/p&gt;</description><region>Anywhere</region></item>
<item><title>Business Analyst at Globex</title><link>https://ex.com/2</link></item>
<item><title>Product Manager - Payments</title><link>https://ex.com/3</link></item>
</channel></rss>"""

JSON_FEED = {
    "version": "https://jsonfeed.org/version/1.1",
    "items": [
        {"title": "Program Manager", "url": "https://ex.com/a", "content_html": "<b>Hi</b>",
         "date_published": "2026-11-20"},
        {"title": "No link here"},
    ],
}

WRAPPED = {"jobs": [
    {"position": "Product Owner", "apply_url": "https://ex.com/b", "company_name": "Initech",
     "location": {"name": "Berlin"}, "description": "Own the backlog"},
]}


class FakeResp:
    def __init__(self, body: bytes, ctype: str):
        self.status_code = 200
        self.content = body
        self.headers = {"content-type": ctype}

    def json(self):
        return json.loads(self.content)


class FeedTests(unittest.TestCase):
    def test_rss_feed_splits_company_from_title(self):
        with mock.patch.object(cs.requests, "get", return_value=FakeResp(RSS, "application/rss+xml")):
            jobs = cs.fetch_feed("https://ex.com/feed", "My feed")
        self.assertEqual(len(jobs), 3)
        self.assertEqual((jobs[0]["title"], jobs[0]["company"]), ("Senior Product Manager", "Acme Corp"))
        self.assertEqual(jobs[0]["location"], "Anywhere")
        self.assertEqual(jobs[0]["description"], "Lead the roadmap")
        self.assertEqual((jobs[1]["title"], jobs[1]["company"]), ("Business Analyst", "Globex"))
        # a dash is part of the title, not a company separator
        self.assertEqual((jobs[2]["title"], jobs[2]["company"]), ("Product Manager - Payments", ""))
        self.assertTrue(jobs[0]["source"].startswith("feed:"))

    def test_json_feed(self):
        body = json.dumps(JSON_FEED).encode()
        with mock.patch.object(cs.requests, "get", return_value=FakeResp(body, "application/feed+json")):
            jobs = cs.fetch_feed("https://ex.com/feed.json")
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["title"], "Program Manager")
        self.assertEqual(jobs[0]["description"], "Hi")

    def test_wrapped_json_list_detected_without_content_type(self):
        body = json.dumps(WRAPPED).encode()
        with mock.patch.object(cs.requests, "get", return_value=FakeResp(body, "text/plain")):
            jobs = cs.fetch_feed("https://ex.com/api")
        self.assertEqual(len(jobs), 1)
        j = jobs[0]
        self.assertEqual((j["title"], j["company"], j["location"]), ("Product Owner", "Initech", "Berlin"))

    def test_bad_feed_raises_so_scan_can_mark_failed(self):
        # A feed that can't be parsed raises (so run_custom_sources records it
        # as "failed" rather than silently empty); test_source still returns []
        # so the Settings "Test" button never crashes.
        with mock.patch.object(cs.requests, "get", return_value=FakeResp(b"<html>nope", "text/html")):
            with self.assertRaises(RuntimeError):
                cs.fetch_feed("https://ex.com/x")
            self.assertEqual(cs.test_source("feed", "https://ex.com/x"), [])

    def test_test_source_dispatches_feed(self):
        with mock.patch.object(cs.requests, "get", return_value=FakeResp(RSS, "application/xml")):
            self.assertEqual(len(cs.test_source("feed", "https://ex.com/feed")), 3)
        self.assertEqual(cs.test_source("nope", "x"), [])


if __name__ == "__main__":
    unittest.main()
