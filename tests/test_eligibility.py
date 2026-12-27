"""Location-eligibility classification for a Pakistan-based user.

Worldwide / Pakistan OK / Restricted / Unclear, from real-looking free text.
"""
import unittest

from backend.eligibility import classify_eligibility, requires_us_hours


class EligibilityTests(unittest.TestCase):
    # ---- Restricted ----
    def test_us_only_is_restricted(self):
        self.assertEqual(classify_eligibility("Remote — US only", ""), "Restricted")

    def test_authorized_to_work_us_is_restricted(self):
        self.assertEqual(
            classify_eligibility("", "Must be authorized to work in the US"), "Restricted"
        )

    def test_us_citizens_is_restricted(self):
        self.assertEqual(classify_eligibility("", "US citizens only"), "Restricted")

    def test_est_hours_is_restricted(self):
        self.assertEqual(
            classify_eligibility("", "Must be available 9-5 EST"), "Restricted"
        )

    def test_pst_hours_is_restricted(self):
        self.assertEqual(classify_eligibility("", "PST hours overlap required"), "Restricted")

    def test_us_business_hours_is_restricted(self):
        self.assertEqual(classify_eligibility("", "US business hours"), "Restricted")

    def test_based_in_germany_is_restricted(self):
        self.assertEqual(classify_eligibility("", "Must be based in Germany"), "Restricted")

    # ---- Worldwide ----
    def test_work_from_anywhere_is_worldwide(self):
        self.assertEqual(classify_eligibility("Remote", "Work from anywhere"), "Worldwide")

    def test_worldwide_is_worldwide(self):
        self.assertEqual(classify_eligibility("Worldwide", ""), "Worldwide")

    def test_100_percent_remote_is_worldwide(self):
        self.assertEqual(classify_eligibility("", "100% remote"), "Worldwide")

    # ---- Pakistan OK ----
    def test_pakistan_based_is_pakistan_ok(self):
        self.assertEqual(classify_eligibility("Remote (Pakistan)", ""), "Pakistan OK")

    def test_apac_is_pakistan_ok(self):
        self.assertEqual(classify_eligibility("APAC", ""), "Pakistan OK")

    def test_emea_is_pakistan_ok(self):
        self.assertEqual(classify_eligibility("EMEA", ""), "Pakistan OK")

    def test_south_asia_is_pakistan_ok(self):
        self.assertEqual(classify_eligibility("", "Open to South Asia"), "Pakistan OK")

    def test_apac_only_is_pakistan_ok(self):
        self.assertEqual(classify_eligibility("", "APAC only"), "Pakistan OK")

    def test_based_in_pakistan_is_pakistan_ok(self):
        self.assertEqual(classify_eligibility("", "Must be based in Pakistan"), "Pakistan OK")

    # ---- Unclear ----
    def test_plain_remote_is_unclear(self):
        self.assertEqual(classify_eligibility("Remote", ""), "Unclear")

    def test_empty_is_unclear(self):
        self.assertEqual(classify_eligibility("", ""), "Unclear")


class UsHoursTests(unittest.TestCase):
    def test_est_hours(self):
        self.assertTrue(requires_us_hours("Must be available 9-5 EST"))

    def test_pst_hours(self):
        self.assertTrue(requires_us_hours("PST hours overlap required"))

    def test_us_business_hours(self):
        self.assertTrue(requires_us_hours("US business hours"))

    def test_eastern_time(self):
        self.assertTrue(requires_us_hours("work Eastern time"))

    def test_not_us_hours(self):
        self.assertFalse(requires_us_hours("Flexible hours, async-friendly"))
        self.assertFalse(requires_us_hours("must overlap 2 hours with UTC"))


if __name__ == "__main__":
    unittest.main()
