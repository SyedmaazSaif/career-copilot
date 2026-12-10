"""Remote-eligibility rules: deterministic and settings-driven, no AI."""
import unittest
from types import SimpleNamespace as NS

from backend.autopilot import eligibility


def job(location="", description="", salary_min=None, salary_max=None):
    return NS(
        location=location, country="", description=description,
        salary_min=salary_min, salary_max=salary_max,
    )


def settings(home="Pakistan", regions=None, min_pay=None):
    if regions is None:
        regions = ["worldwide", "anywhere", "global", "emea", "apac", "asia",
                   "south asia", "middle east", "mea", "pakistan"]
    return NS(home_country=home, accepted_regions=regions, min_monthly_usd=min_pay)


class EligibilityTests(unittest.TestCase):
    def test_us_only_blocked(self):
        self.assertEqual(
            eligibility.check(job(description="US only — must reside in the US"), settings())["eligibility"],
            "blocked",
        )

    def test_remote_emea_open_for_pakistan(self):
        self.assertEqual(
            eligibility.check(job(location="Remote — EMEA"), settings())["eligibility"],
            "open",
        )

    def test_remote_pakistan_open(self):
        self.assertEqual(
            eligibility.check(job(location="Remote (Pakistan)"), settings())["eligibility"],
            "open",
        )

    def test_no_location_words_unclear(self):
        self.assertEqual(
            eligibility.check(job(location="Remote"), settings())["eligibility"],
            "unclear",
        )

    def test_pay_below_minimum_blocked(self):
        # salary is annual USD: 50,000 / 12 = 4,166 < 5,000 monthly.
        self.assertEqual(
            eligibility.check(job(location="Remote", salary_max=50000), settings(min_pay=5000))["eligibility"],
            "blocked",
        )

    def test_unknown_pay_not_blocked(self):
        self.assertEqual(
            eligibility.check(job(location="Remote — EMEA"), settings(min_pay=5000))["eligibility"],
            "open",
        )

    def test_settings_driven_home_country(self):
        us_job = job(location="United States")
        # Same job: blocked for a Pakistan-based user, open for a US-based one.
        self.assertEqual(eligibility.check(us_job, settings(home="Pakistan"))["eligibility"], "blocked")
        self.assertEqual(
            eligibility.check(
                us_job, settings(home="United States", regions=["usa", "worldwide", "anywhere", "global"])
            )["eligibility"],
            "open",
        )

    # Regressions found on real scan data (2026-12-09): description marketing
    # words and US/Canada/city locations were marked "open".
    def test_global_in_description_does_not_open_us_only_location(self):
        j = job(location="US Only", description="We are a global leader. Work anywhere you like in the office.")
        self.assertEqual(eligibility.check(j, settings())["eligibility"], "blocked")

    def test_remote_canada_blocked_for_pakistan(self):
        self.assertEqual(eligibility.check(job(location="Remote Canada"), settings())["eligibility"], "blocked")

    def test_us_state_and_city_blocked(self):
        self.assertEqual(
            eligibility.check(job(location="Massachusetts - Boston"), settings())["eligibility"], "blocked"
        )

    def test_remote_united_states_blocked(self):
        self.assertEqual(
            eligibility.check(job(location="Remote - United States"), settings())["eligibility"], "blocked"
        )

    def test_mea_inside_a_word_does_not_count(self):
        j = job(location="Remote", description="This means you will measure outcomes.")
        self.assertEqual(eligibility.check(j, settings())["eligibility"], "unclear")

    def test_region_next_to_remote_in_description_opens(self):
        j = job(location="Remote", description="This role is fully remote (EMEA time zones).")
        self.assertEqual(eligibility.check(j, settings())["eligibility"], "open")

    def test_region_as_market_in_description_stays_unclear(self):
        j = job(location="Remote", description="You will grow our Asia business.")
        self.assertEqual(eligibility.check(j, settings())["eligibility"], "unclear")

    def test_europe_only_region_blocked_for_pakistan(self):
        self.assertEqual(eligibility.check(job(location="Remote - Europe"), settings())["eligibility"], "blocked")


class HomeCountryTests(unittest.TestCase):
    def test_brackets_are_ignored(self):
        from backend.autopilot import regions
        self.assertEqual(regions.country_from_location("Islamabad, Pakistan (PKT, UTC+5)"), "Pakistan")
        self.assertTrue(regions.looks_wrong("UTC+5)"))
        self.assertFalse(regions.looks_wrong("Pakistan"))


if __name__ == "__main__":
    unittest.main()
