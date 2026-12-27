"""Salary parsing: currency conversion to annual USD and period normalisation.

These lock in the soft min-pay filter (backend/salary.py), which uses a fixed
documented FX table (no paid API) and normalises hourly/monthly/yearly.
"""
import unittest

from backend.salary import parse_salary


class ParseSalaryTests(unittest.TestCase):
    def test_annual_usd(self):
        s = parse_salary("$120,000 per year")
        self.assertEqual(s["min"], 120000)
        self.assertEqual(s["max"], 120000)
        self.assertEqual(s["currency"], "USD")

    def test_hourly_normalised_to_annual(self):
        s = parse_salary("$60/hr")
        self.assertEqual(s["min"], 60 * 2080)

    def test_gbp_converted_to_usd(self):
        s = parse_salary("£50,000")
        self.assertEqual(s["min"], int(round(50000 * 1.27)))

    def test_pkr_monthly_converted_to_usd(self):
        s = parse_salary("PKR 300,000/month")
        self.assertEqual(s["min"], int(round(300000 * 12 * 0.0036)))

    def test_range(self):
        s = parse_salary("£90,000 - £110,000")
        self.assertEqual(s["min"], int(round(90000 * 1.27)))
        self.assertEqual(s["max"], int(round(110000 * 1.27)))

    def test_no_salary(self):
        self.assertIsNone(parse_salary("no salary listed"))

    def test_401k_is_not_a_salary(self):
        self.assertIsNone(parse_salary("401(k) match and health cover"))


if __name__ == "__main__":
    unittest.main()
