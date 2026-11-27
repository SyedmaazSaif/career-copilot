"""GCC job-portal directory tests."""
import unittest

from backend.portals import PORTALS, portal_list


class PortalsTests(unittest.TestCase):
    def test_all_portals_present(self):
        # The directory ships the full GCC list (28 portals).
        self.assertEqual(len(PORTALS), 28)

    def test_fields_complete(self):
        for p in PORTALS:
            with self.subTest(name=p.get("name")):
                self.assertTrue(p.get("name", "").strip())
                self.assertTrue(p.get("country", "").strip())
                self.assertTrue(p.get("focus", "").strip())
                self.assertTrue(p.get("url", "").strip())

    def test_urls_are_https_and_unique(self):
        urls = [p["url"] for p in PORTALS]
        self.assertEqual(len(urls), len(set(urls)))
        for u in urls:
            self.assertTrue(u.startswith("https://"), u)
            self.assertNotIn(" ", u)

    def test_names_unique(self):
        names = [p["name"] for p in PORTALS]
        self.assertEqual(len(names), len(set(names)))

    def test_portal_list_returns_copy(self):
        out = portal_list()
        out[0]["name"] = "CHANGED"
        self.assertNotEqual(PORTALS[0]["name"], "CHANGED")
        self.assertEqual(len(out), len(PORTALS))


if __name__ == "__main__":
    unittest.main()
