"""Work-type classification (full-time / part-time / contract / freelance /
fractional / project-based / internship / unknown) and the fractional /
project-based search queries derived from the user's titles.
"""
import unittest

from backend.matching import classify_employment_type, derive_queries


class ClassifyEmploymentTypeTests(unittest.TestCase):
    def test_full_time(self):
        self.assertEqual(classify_employment_type("Full-time Product Manager"), "full-time")

    def test_part_time(self):
        self.assertEqual(classify_employment_type("Part time nurse"), "part-time")

    def test_contract(self):
        self.assertEqual(classify_employment_type("6-month contract"), "contract")

    def test_freelance(self):
        self.assertEqual(classify_employment_type("Freelance designer"), "freelance")

    def test_fractional(self):
        self.assertEqual(classify_employment_type("Fractional CMO"), "fractional")

    def test_project_based(self):
        self.assertEqual(classify_employment_type("Project-based analyst"), "project-based")

    def test_internship(self):
        self.assertEqual(classify_employment_type("Summer internship"), "internship")

    def test_unknown(self):
        self.assertEqual(classify_employment_type(""), "unknown")

    def test_specific_wins_over_broad(self):
        self.assertEqual(classify_employment_type("fractional, part-time role"), "fractional")
        self.assertEqual(classify_employment_type("freelance contract"), "freelance")


class WorkTypeQueryTests(unittest.TestCase):
    def test_fractional_and_project_queries_derived(self):
        q = derive_queries({"target_titles": ["Product Manager"], "skills": []})
        self.assertIn("fractional product manager", q)
        # the query normaliser strips the hyphen, so "project-based" becomes
        # "project based" — the same words, just without punctuation.
        self.assertIn("project based product manager", q)
        self.assertIn("contract product manager", q)

    def test_no_titles_no_worktype_queries(self):
        self.assertEqual(derive_queries({"target_titles": [], "skills": []}), [])


if __name__ == "__main__":
    unittest.main()
