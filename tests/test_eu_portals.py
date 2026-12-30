"""Tests for the EU portal adapters and their pure helpers.

Uses saved real samples of the sites' server-rendered replies under
tests/fixtures/ (no live network in these tests).
"""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.eu_portals import (
    detect_relocation,
    detect_visa_sponsorship,
    extract_landing_json,
    extract_newjob_itemlist,
    extract_next_data,
    fetch_duunitori,
    fetch_itjobs,
    fetch_newjob,
    parse_city_country,
    parse_duunitori_entries,
    parse_ictcareer_detail,
    parse_ictcareer_jobs,
    parse_itjobs_feed,
    parse_landing_offers,
    parse_newjob_detail,
    parse_newjob_jobs,
)

FIXTURES = Path(__file__).parent / "fixtures"


# ---------------------------------------------------------------------------
# visa sponsorship / relocation detection
# ---------------------------------------------------------------------------

class VisaSponsorshipTests(unittest.TestCase):
    def test_detects_english_mentions(self):
        for text in (
            "We offer visa sponsorship for this role.",
            "Visa sponsorship available.",
            "We can sponsor your work visa.",
            "Work permit support provided.",
        ):
            self.assertTrue(detect_visa_sponsorship(text), text)

    def test_detects_other_language_mentions(self):
        for text in (
            "Wir unterstützen bei der Arbeitserlaubnis.",
            "Prise en charge du permis de travail.",
            "We bieden een werkvergunning.",
            "Arbeidstillatelse kan sponsres.",
        ):
            self.assertTrue(detect_visa_sponsorship(text), text)

    def test_negation_wins(self):
        for text in (
            "No visa sponsorship is available for this role.",
            "We do not offer sponsorship.",
            "Unable to sponsor a visa.",
        ):
            self.assertFalse(detect_visa_sponsorship(text), text)

    def test_absent(self):
        self.assertFalse(detect_visa_sponsorship("Fully remote product role."))


class RelocationTests(unittest.TestCase):
    def test_detects_relocation_package(self):
        for text in (
            "Relocation package available.",
            "We offer relocation assistance to Lisbon.",
            "Relocation support and a signing bonus.",
            "Umzugsunterstützung wird angeboten.",
        ):
            self.assertTrue(detect_relocation(text), text)

    def test_no_relocation_required_is_not_a_package(self):
        self.assertFalse(detect_relocation("Remote role — no relocation required."))

    def test_absent(self):
        self.assertFalse(detect_relocation("On-site role in Lisbon."))


# ---------------------------------------------------------------------------
# city / country parsing
# ---------------------------------------------------------------------------

class ParseCityCountryTests(unittest.TestCase):
    def test_city_comma_country(self):
        city, country = parse_city_country("Lisbon, Portugal")
        self.assertEqual(city, "Lisbon")
        self.assertEqual(country, "Portugal")

    def test_bare_city_uses_default_country(self):
        city, country = parse_city_country("Wabern", default_country="Switzerland")
        self.assertEqual(city, "Wabern")
        self.assertEqual(country, "Switzerland")

    def test_remote_or_empty(self):
        city, country = parse_city_country("", default_country="Portugal")
        self.assertEqual(city, "")
        self.assertEqual(country, "Portugal")

    def test_country_only_location(self):
        city, country = parse_city_country("Portugal", default_country="Portugal")
        self.assertEqual(country, "Portugal")


# ---------------------------------------------------------------------------
# Landing.jobs
# ---------------------------------------------------------------------------

class LandingJobsParseTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads((FIXTURES / "landingjobs_search.json").read_text())

    def test_extracts_script_json_from_html(self):
        html = (
            '<html><body>'
            '<script id="initial-search-results" type="application/json">'
            + json.dumps(self.payload) +
            '</script></body></html>'
        )
        self.assertEqual(extract_landing_json(html)["offers"], self.payload["offers"])

    def test_extract_returns_none_when_missing(self):
        self.assertIsNone(extract_landing_json("<html>no script</html>"))

    def test_parses_real_offers(self):
        jobs = parse_landing_offers(self.payload)
        self.assertEqual(len(jobs), len(self.payload["offers"]))
        for j in jobs:
            self.assertEqual(j["source"], "landingjobs")
            self.assertTrue(j["title"])
            self.assertTrue(j["url"].startswith("https://"))
            self.assertTrue(j["country"])  # Portugal / other EU country

    def test_offers_carry_work_type_hints(self):
        jobs = parse_landing_offers(self.payload)
        # The first real offer (Dashlane, Lisbon) is on-site or hybrid; whatever
        # it is, the description must contain a work-type hint.
        self.assertTrue(
            any(k in jobs[0]["description"] for k in ("remote", "Remote", "Hybrid", "On-site")),
            jobs[0]["description"],
        )


# ---------------------------------------------------------------------------
# ICTCareer
# ---------------------------------------------------------------------------

class ICTCareerParseTests(unittest.TestCase):
    def setUp(self):
        self.jobs = json.loads((FIXTURES / "ictcareer_jobs.json").read_text())
        self.detail = json.loads((FIXTURES / "ictcareer_detail.json").read_text())

    def test_extracts_next_data(self):
        payload = {"props": {"pageProps": {"jobsSSR": {"jobs": self.jobs}}}}
        html = (
            '<html><script id="__NEXT_DATA__" type="application/json">'
            + json.dumps(payload) + "</script></html>"
        )
        data = extract_next_data(html)
        self.assertEqual(len(data["props"]["pageProps"]["jobsSSR"]["jobs"]), 10)

    def test_parses_real_list(self):
        payload = {"props": {"pageProps": {"jobsSSR": {"jobs": self.jobs}}}}
        jobs = parse_ictcareer_jobs(payload)
        self.assertEqual(len(jobs), len(self.jobs))
        for j in jobs:
            self.assertEqual(j["source"], "ictcareer")
            self.assertTrue(j["title"])
            self.assertTrue(j["url"].startswith("https://www.ictcareer.ch/job/"))
            self.assertEqual(j["country"], "Switzerland")

    def test_parses_detail(self):
        detail = parse_ictcareer_detail(self.detail)
        self.assertTrue(detail["description"])
        # The saved real sample is a French posting.
        self.assertIn("Ingénieur", detail["description"])

    def test_employment_hint_from_workload(self):
        from backend.eu_portals import _ictcareer_employment_hint
        self.assertEqual(_ictcareer_employment_hint("80 - 100%"), "Part-time position.")
        self.assertEqual(_ictcareer_employment_hint("100%"), "Full-time position.")
        self.assertEqual(_ictcareer_employment_hint(""), "")


# ---------------------------------------------------------------------------
# NewJob.tech
# ---------------------------------------------------------------------------

class NewJobTechTests(unittest.TestCase):
    def setUp(self):
        self.html = (FIXTURES / "newjobtech_list.html").read_text(encoding="utf-8")

    def test_extracts_itemlist(self):
        itemlist = extract_newjob_itemlist(self.html)
        self.assertIsNotNone(itemlist)
        self.assertEqual(itemlist["@type"], "ItemList")
        self.assertEqual(len(itemlist["itemListElement"]), 3)

    def test_parses_list(self):
        jobs = parse_newjob_jobs(extract_newjob_itemlist(self.html))
        self.assertEqual(len(jobs), 3)
        for j in jobs:
            self.assertEqual(j["source"], "newjobtech")
            self.assertTrue(j["title"])
            self.assertTrue(j["url"].startswith("https://newjob.tech/j/"))

    def test_parses_detail(self):
        detail = parse_newjob_detail({
            "@type": "JobPosting",
            "title": "Software QA Analyst",
            "description": "We are looking for a QA Analyst.",
            "datePosted": "2026-11-19T08:01:12",
            "employmentType": "FULL_TIME",
            "hiringOrganization": {"@type": "Organization", "name": "Verifone"},
            "jobLocation": {"@type": "Place", "address": {
                "@type": "PostalAddress",
                "addressLocality": "Seattle",
                "addressCountry": "US",
            }},
        })
        self.assertEqual(detail["company"], "Verifone")
        self.assertEqual(detail["country"], "United States")
        self.assertEqual(detail["city"], "Seattle")
        self.assertTrue(detail["description"])


# ---------------------------------------------------------------------------
# ITJobs.pt
# ---------------------------------------------------------------------------

class ITJobsTests(unittest.TestCase):
    def setUp(self):
        self.xml = (FIXTURES / "itjobs_feed.xml").read_text(encoding="utf-8")

    def test_parses_feed(self):
        jobs = parse_itjobs_feed(self.xml)
        self.assertEqual(len(jobs), 5)
        cities = set()
        for j in jobs:
            self.assertEqual(j["source"], "itjobs")
            self.assertTrue(j["title"])
            self.assertTrue(j["url"].startswith("https://www.itjobs.pt/oferta/"))
            self.assertEqual(j["country"], "Portugal")
            cities.add(j["city"])
        self.assertIn("Lisboa", cities)
        self.assertIn("Braga", cities)

    def test_work_type_hints(self):
        descs = [j["description"].lower() for j in parse_itjobs_feed(self.xml)]
        self.assertTrue(any("remote" in d for d in descs), descs)
        self.assertTrue(any("hybrid" in d for d in descs), descs)
        self.assertTrue(any("on-site" in d for d in descs), descs)

    def test_no_portuguese_labels_leak_into_description(self):
        for j in parse_itjobs_feed(self.xml):
            self.assertNotIn("Função", j["description"])
            self.assertNotIn("Localidade", j["description"])
            self.assertNotIn("Modelo", j["description"])


# ---------------------------------------------------------------------------
# Duunitori
# ---------------------------------------------------------------------------

class DuunitoriTests(unittest.TestCase):
    def setUp(self):
        self.payload = json.loads(
            (FIXTURES / "duunitori_jobentries.json").read_text(encoding="utf-8")
        )

    def test_parses_entries(self):
        jobs = parse_duunitori_entries(self.payload)
        self.assertEqual(len(jobs), 5)
        for j in jobs:
            self.assertEqual(j["source"], "duunitori")
            self.assertTrue(j["title"])
            self.assertTrue(j["company"])
            self.assertTrue(j["url"].startswith("https://duunitori.fi/tyopaikat/"))
            self.assertEqual(j["country"], "Finland")
            self.assertTrue(j["city"])

    def test_fetch_drops_non_english(self):
        # The fixture mixes English and Finnish postings; the language filter
        # must drop the Finnish ones and keep the English ones.
        with patch("backend.eu_portals.get_json", return_value=self.payload):
            jobs = fetch_duunitori("python")
        self.assertGreater(len(jobs), 0)
        self.assertLess(len(jobs), 5)  # Finnish entries dropped
        titles = [j["title"] for j in jobs]
        self.assertIn("Measurement Support Team Leader", titles)
        self.assertNotIn("Data- ja analytiikkakehittäjä", titles)


# ---------------------------------------------------------------------------
# Fetch fail-soft
# ---------------------------------------------------------------------------

class FetchFailSoftTests(unittest.TestCase):
    def test_http_error_returns_empty(self):
        with patch("backend.eu_portals.get_text", return_value=None), \
                patch("backend.eu_portals.get_json", return_value=None):
            self.assertEqual(fetch_newjob("python"), [])
            self.assertEqual(fetch_itjobs("python"), [])
            self.assertEqual(fetch_duunitori("python"), [])


if __name__ == "__main__":
    unittest.main()
