"""Connector parsing tests against saved real responses (tests/fixtures/)."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.aggregators import fetch_hackernews, fetch_muse
from backend.ats import fetch_workable

FIX = Path(__file__).parent / "fixtures"


def _load(name):
    return json.loads((FIX / name).read_text())


class WorkableTests(unittest.TestCase):
    def test_parses_jobs(self):
        with patch("backend.ats.get_json", return_value=_load("workable.json")):
            jobs = fetch_workable("1password")
        self.assertGreaterEqual(len(jobs), 1)
        j = jobs[0]
        self.assertTrue(j["title"])
        self.assertTrue(j["company"])
        self.assertTrue(j["url"].startswith("https://"))
        self.assertEqual(j["source"], "workable:1password")


class MuseTests(unittest.TestCase):
    def test_parses_jobs_into_app_shape(self):
        payload = _load("muse.json")
        with patch("backend.aggregators.get_json", return_value=payload), \
             patch("backend.aggregators.time.sleep"):  # no real pause in tests
            jobs = fetch_muse()
        self.assertGreaterEqual(len(jobs), 1)
        j = jobs[0]
        # Every key the app's job model expects, populated from the fixture.
        self.assertEqual(j["source"], "muse")
        self.assertEqual(j["title"], "LPN - Inpatient")
        self.assertEqual(j["company"], "Methodist Le Bonheur Healthcare")
        self.assertEqual(j["location"], "Hernando, MS")
        self.assertTrue(j["url"].startswith("https://www.themuse.com/"))
        self.assertEqual(j["posted"], "2025-03-06T00:50:37Z")
        self.assertEqual(j["tags"], [])
        # The HTML description is stripped to plain text.
        self.assertTrue(j["description"])
        self.assertNotIn("<", j["description"])


class HackerNewsTests(unittest.TestCase):
    def test_parses_comments(self):
        story = {"objectID": "1", "title": "Ask HN: Who is hiring?", "created_at": "2026-10-01"}
        items = _load("hackernews.json")

        def fake_get_json(url, params=None, **kwargs):
            if "/items/" in url:
                return items
            return {"hits": [story]}

        with patch("backend.aggregators.get_json", side_effect=fake_get_json):
            jobs = fetch_hackernews()
        self.assertGreaterEqual(len(jobs), 1)
        self.assertTrue(all(j["title"] for j in jobs))
        self.assertTrue(all(j["source"] == "hackernews" for j in jobs))


if __name__ == "__main__":
    unittest.main()
