"""Years-of-experience detection must only count what is asked of the candidate.

A real job post said "5+ years of product management experience" and, elsewhere,
that the firm had been "in business for over 10 years". The app flagged the job
as asking for 10+ years. These tests lock in the fix.
"""
import unittest

from backend.matching import _max_years_required, _years_requirements


class YearsRequiredTests(unittest.TestCase):
    def test_company_age_is_ignored(self):
        text = (
            "We have been in business for over 10 years, serving clients worldwide. "
            "Requirements: 5+ years of product management experience."
        )
        self.assertEqual(_max_years_required(text), 5)

    def test_founded_and_history_ignored(self):
        text = "Founded 15 years ago, our firm has a 20 year history. You have 4 years experience in B2B SaaS."
        self.assertEqual(_max_years_required(text), 4)

    def test_firm_with_years_ignored(self):
        text = "Join a firm with 12 years of growth. At least 3 years working in fintech."
        self.assertEqual(_max_years_required(text), 3)

    def test_range_uses_lower_bound(self):
        self.assertEqual(_max_years_required("5-7 years of experience in product"), 5)
        self.assertEqual(_max_years_required("5 to 8 yrs experience"), 5)

    def test_word_numbers(self):
        self.assertEqual(_max_years_required("Five years of experience as a PM"), 5)

    def test_minimum_phrasing(self):
        self.assertEqual(_max_years_required("Minimum of 6 years in a similar role"), 6)

    def test_unrelated_years_ignored(self):
        self.assertIsNone(_max_years_required("2 years warranty on all laptops; contract length 3 years"))
        self.assertIsNone(_max_years_required("Our company turns 10 years old this year."))

    def test_multiple_requirements_take_largest(self):
        text = "3+ years of experience with SQL. 7+ years of experience in product management."
        self.assertEqual(_years_requirements(text), [3, 7])
        self.assertEqual(_max_years_required(text), 7)

    def test_nothing_found(self):
        self.assertIsNone(_max_years_required("A great place to work."))


if __name__ == "__main__":
    unittest.main()
