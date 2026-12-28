import math
import unittest

from utils.calculations import calculate_financial_metrics


class FinancialCalculationsTests(unittest.TestCase):
    def setUp(self):
        self.valid_inputs = {
            "annual_revenue": 1_200_000,
            "cost_of_goods_sold": 700_000,
            "operating_expenses": 200_000,
            "depreciation_and_amortization": 50_000,
            "interest_expense": 30_000,
            "tax_expense": 40_000,
            "current_assets": 300_000,
            "current_liabilities": 150_000,
            "total_assets": 1_000_000,
            "total_liabilities": 400_000,
            "total_equity": 600_000,
            "annual_debt_principal_repayments": 70_000,
        }

    def test_normal_financial_calculations(self):
        result = calculate_financial_metrics(self.valid_inputs)

        self.assertEqual(result["gross_profit"], 500_000)
        self.assertEqual(result["operating_profit"], 250_000)
        self.assertEqual(result["ebit"], 250_000)
        self.assertEqual(result["ebitda"], 300_000)
        self.assertEqual(result["net_profit"], 180_000)
        self.assertEqual(result["gross_profit_margin"], 41.66666666666667)
        self.assertEqual(result["operating_profit_margin"], 20.833333333333336)
        self.assertAlmostEqual(result["net_profit_margin"], 15.0)
        self.assertEqual(result["current_ratio"], 2)
        self.assertEqual(result["working_capital"], 150_000)
        self.assertAlmostEqual(result["debt_to_equity_ratio"], 0.6666666666666666)
        self.assertAlmostEqual(result["interest_coverage_ratio"], 8.333333333333334)
        self.assertEqual(result["dscr"], 3)
        self.assertEqual(result["errors"], [])

    def test_zero_revenue_returns_unavailable_margins_not_zero(self):
        inputs = dict(self.valid_inputs)
        inputs["annual_revenue"] = 0

        result = calculate_financial_metrics(inputs)

        self.assertIsNone(result["gross_profit_margin"])
        self.assertIsNone(result["operating_profit_margin"])
        self.assertIsNone(result["net_profit_margin"])

    def test_zero_current_liabilities_returns_unavailable_current_ratio(self):
        inputs = dict(self.valid_inputs)
        inputs["current_liabilities"] = 0

        result = calculate_financial_metrics(inputs)

        self.assertIsNone(result["current_ratio"])
        self.assertEqual(result["working_capital"], 300_000)

    def test_zero_equity_returns_unavailable_debt_to_equity_ratio(self):
        inputs = dict(self.valid_inputs)
        inputs["total_equity"] = 0

        result = calculate_financial_metrics(inputs)

        self.assertIsNone(result["debt_to_equity_ratio"])

    def test_zero_interest_expense_returns_unavailable_coverage_but_not_principal_dscr(self):
        inputs = dict(self.valid_inputs)
        inputs["interest_expense"] = 0

        result = calculate_financial_metrics(inputs)

        self.assertIsNone(result["interest_coverage_ratio"])
        self.assertEqual(result["dscr"], 300_000 / 70_000)

    def test_negative_and_invalid_inputs_are_not_silently_converted(self):
        inputs = dict(self.valid_inputs)
        inputs["annual_revenue"] = -1
        inputs["tax_expense"] = "invalid"
        inputs["current_assets"] = math.inf

        result = calculate_financial_metrics(inputs)

        self.assertEqual(len(result["errors"]), 3)
        self.assertIsNone(result["gross_profit"])
        self.assertIsNone(result["net_profit"])
        self.assertIsNone(result["working_capital"])

    def test_missing_input_is_distinguished_from_zero(self):
        inputs = dict(self.valid_inputs)
        del inputs["cost_of_goods_sold"]

        result = calculate_financial_metrics(inputs)

        self.assertIn("Missing required input: cost_of_goods_sold", result["errors"])
        self.assertIsNone(result["gross_profit"])
        self.assertIsNone(result["operating_profit"])

    def test_dscr_calculation(self):
        inputs = dict(self.valid_inputs)
        inputs["ebitda"] = 300_000

        result = calculate_financial_metrics(inputs)

        self.assertEqual(result["ebitda"], 300_000)
        self.assertEqual(result["dscr"], 300_000 / (30_000 + 70_000))

    def test_genuine_zero_ratio_numerator(self):
        inputs = dict(self.valid_inputs)
        inputs["cost_of_goods_sold"] = 1_200_000

        result = calculate_financial_metrics(inputs)

        self.assertEqual(result["gross_profit"], 0)
        self.assertEqual(result["gross_profit_margin"], 0)


if __name__ == "__main__":
    unittest.main()
