import unittest

from modules.credit_assessment import (
    apply_simulated_values,
    assess_financial_readiness,
)


class CreditAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.strong_record = {
            "reporting_period": "FY2025",
            "annual_revenue": 1200000,
            "cost_of_goods_sold": 700000,
            "operating_expenses": 200000,
            "depreciation_amortization": 50000,
            "interest_expense": 30000,
            "tax_expense": 40000,
            "current_assets": 300000,
            "current_liabilities": 150000,
            "total_assets": 1000000,
            "total_liabilities": 400000,
            "total_equity": 600000,
            "annual_debt_principal_repayments": 70000,
        }

    def test_strong_financial_indicators(self):
        result = assess_financial_readiness(self.strong_record)

        self.assertEqual(result["category"], "Strong financial indicators")
        self.assertGreaterEqual(len(result["strengths"]), 4)
        self.assertEqual(result["missing_information"], [])

    def test_low_liquidity(self):
        record = dict(self.strong_record)
        record["current_assets"] = 100000
        record["current_liabilities"] = 150000
        record["total_assets"] = 950000

        result = assess_financial_readiness(record)
        liquidity_risk = [
            finding
            for finding in result["risk_indicators"]
            if finding["category"] == "Liquidity"
        ]

        self.assertEqual(result["category"], "Significant financial concerns")
        self.assertTrue(liquidity_risk)
        self.assertIn("Working capital", liquidity_risk[0]["explanation"])

    def test_negative_profitability(self):
        record = dict(self.strong_record)
        record["cost_of_goods_sold"] = 900000
        record["operating_expenses"] = 400000
        record["depreciation_amortization"] = 100000
        record["interest_expense"] = 50000
        record["tax_expense"] = 20000

        result = assess_financial_readiness(record)
        profitability_risk = [
            finding
            for finding in result["risk_indicators"]
            if finding["category"] == "Profitability"
        ]

        self.assertTrue(profitability_risk)
        self.assertLess(result["metrics"]["net_profit"], 0)

    def test_high_leverage(self):
        record = dict(self.strong_record)
        record["total_liabilities"] = 1800000
        record["total_equity"] = 200000

        result = assess_financial_readiness(record)
        leverage_risk = [
            finding
            for finding in result["risk_indicators"]
            if finding["category"] == "Leverage"
        ]

        self.assertTrue(leverage_risk)
        self.assertGreater(result["metrics"]["debt_to_equity_ratio"], 3)

    def test_poor_interest_coverage(self):
        record = dict(self.strong_record)
        record["interest_expense"] = 300000

        result = assess_financial_readiness(record)
        interest_risk = [
            finding
            for finding in result["risk_indicators"]
            if finding["category"] == "Interest repayment"
        ]

        self.assertTrue(interest_risk)
        self.assertLess(result["metrics"]["interest_coverage_ratio"], 1.5)

    def test_poor_dscr(self):
        record = dict(self.strong_record)
        record["annual_debt_principal_repayments"] = 500000

        result = assess_financial_readiness(record)
        debt_risk = [
            finding
            for finding in result["risk_indicators"]
            if finding["category"] == "Debt servicing"
        ]

        self.assertTrue(debt_risk)
        self.assertLess(result["metrics"]["dscr"], 1.0)

    def test_negative_equity(self):
        record = dict(self.strong_record)
        record["total_equity"] = -100000
        record["total_liabilities"] = 1100000

        result = assess_financial_readiness(record)
        negative_equity = [
            finding
            for finding in result["risk_indicators"]
            if finding["title"] == "Negative equity"
        ]

        self.assertTrue(negative_equity)
        self.assertIsNone(result["metrics"]["debt_to_equity_ratio"])

    def test_missing_financial_information(self):
        record = dict(self.strong_record)
        record["annual_revenue"] = None
        record["total_assets"] = None

        result = assess_financial_readiness(record)

        self.assertEqual(result["category"], "Insufficient data")
        self.assertIn("Annual revenue", result["missing_information"])
        self.assertIn("Total assets", result["missing_information"])

    def test_invalid_and_inconsistent_financial_data(self):
        record = dict(self.strong_record)
        record["annual_revenue"] = -100
        record["total_assets"] = 500000

        result = assess_financial_readiness(record)
        inconsistency = [
            finding
            for finding in result["data_quality"]
            if finding["title"] == "Inconsistent balance-sheet totals"
        ]

        self.assertEqual(result["category"], "Insufficient data")
        self.assertTrue(inconsistency)
        self.assertTrue(
            any(
                "negative" in finding["explanation"].lower()
                for finding in result["data_quality"]
            )
        )

    def test_simulated_values_change_assessment_without_saved_data_change(self):
        weak_record = dict(self.strong_record)
        weak_record["current_assets"] = 100000
        weak_record["current_liabilities"] = 150000
        weak_record["total_assets"] = 950000
        weak_assessment = assess_financial_readiness(weak_record)

        simulated_record = apply_simulated_values(
            weak_record,
            {
                "current_assets": 300000,
                "current_liabilities": 150000,
                "total_assets": 1000000,
            },
        )
        simulated_assessment = assess_financial_readiness(simulated_record)

        self.assertEqual(weak_record["current_assets"], 100000)
        self.assertEqual(simulated_record["current_assets"], 300000)
        self.assertNotEqual(
            weak_assessment["category"],
            simulated_assessment["category"],
        )


if __name__ == "__main__":
    unittest.main()
