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


if __name__ == "__main__":
    unittest.main()
