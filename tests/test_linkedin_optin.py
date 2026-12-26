"""LinkedIn (and other opt-in sources) must be OFF by default.

These are pure-logic tests: the default seed and the opt-in reconciliation rule
live in backend/scrapers.py and are what init_db and the settings router call.
"""
import unittest

from backend.scrapers import (
    ALL_SOURCES,
    OPT_IN_SOURCES,
    default_enabled_sources,
    reconcile_opt_in,
)


class LinkedInOptInTests(unittest.TestCase):
    def test_linkedin_is_opt_in(self):
        self.assertIn("linkedin", OPT_IN_SOURCES)

    def test_fresh_install_defaults_exclude_linkedin(self):
        self.assertNotIn("linkedin", default_enabled_sources())
        self.assertEqual(
            set(default_enabled_sources()), set(ALL_SOURCES) - OPT_IN_SOURCES
        )

    def test_reconcile_drops_unopted_linkedin(self):
        # An old install had LinkedIn on by default; with no explicit opt-in it
        # is switched off.
        self.assertNotIn("linkedin", reconcile_opt_in(["linkedin", "muse"], []))

    def test_reconcile_keeps_explicitly_opted_linkedin(self):
        self.assertIn("linkedin", reconcile_opt_in(["linkedin", "muse"], ["linkedin"]))

    def test_reconcile_leaves_other_sources_alone(self):
        out = reconcile_opt_in(["muse", "remoteok", "linkedin"], [])
        self.assertEqual(out, ["muse", "remoteok"])


if __name__ == "__main__":
    unittest.main()
