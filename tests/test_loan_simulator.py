import unittest

from modules.loan_simulator import (
    LoanValidationError,
    calculate_affordability,
    calculate_emi,
    calculate_loan_totals,
    compare_loan_scenarios,
    generate_amortization_schedule,
    validate_loan_inputs,
)


class LoanSimulatorTests(unittest.TestCase):
    def test_normal_emi_calculation(self):
        result = calculate_emi(1000000, 12, 12)

        self.assertAlmostEqual(result["monthly_emi"], 88848.79, places=2)
        self.assertAlmostEqual(result["total_repayment"], 1066185.48, places=1)
        self.assertAlmostEqual(result["total_interest"], 66185.48, places=1)

    def test_zero_interest_loan(self):
        result = calculate_emi(120000, 0, 12)

        self.assertEqual(result["monthly_emi"], 10000)
        self.assertEqual(result["total_repayment"], 120000)
        self.assertEqual(result["total_interest"], 0)

    def test_different_tenures_change_emi(self):
        short = calculate_emi(500000, 10, 12)
        long = calculate_emi(500000, 10, 24)

        self.assertGreater(short["monthly_emi"], long["monthly_emi"])

    def test_different_interest_rates_change_emi(self):
        low = calculate_emi(500000, 8, 36)
        high = calculate_emi(500000, 18, 36)

        self.assertGreater(high["monthly_emi"], low["monthly_emi"])

    def test_invalid_inputs(self):
        invalid_cases = (
            (0, 12, 12, 0),
            (100000, -1, 12, 0),
            (100000, 12, 0, 0),
            (100000, 12, 12, -1),
        )
        for loan_amount, rate, tenure, fee in invalid_cases:
            with self.assertRaises(LoanValidationError):
                validate_loan_inputs(
                    loan_amount,
                    rate,
                    tenure,
                    fee,
                )

    def test_total_repayment_and_interest_with_processing_fee(self):
        result = calculate_loan_totals(100000, 12, 12, 2500)

        self.assertAlmostEqual(
            result["total_repayment"],
            result["monthly_emi"] * 12,
        )
        self.assertAlmostEqual(
            result["total_interest"],
            result["total_repayment"] - 100000,
        )
        self.assertAlmostEqual(
            result["total_cost"],
            result["total_repayment"] + 2500,
        )

    def test_amortization_schedule_reaches_zero(self):
        schedule = generate_amortization_schedule(100000, 12, 12)

        self.assertEqual(len(schedule), 12)
        self.assertEqual(schedule[0]["Month"], 1)
        self.assertEqual(schedule[-1]["Closing Balance"], 0)
        self.assertGreater(schedule[0]["Interest Component"], 0)

    def test_existing_debt_integration(self):
        record = {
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

        result = calculate_affordability(record, 500000, 12, 36)

        self.assertEqual(result["existing_annual_debt_service"], 100000)
        self.assertGreater(
            result["combined_annual_debt_service"],
            result["existing_annual_debt_service"],
        )
        self.assertIsNotNone(result["existing_dscr"])
        self.assertIsNotNone(result["estimated_post_loan_dscr"])

    def test_missing_financial_data(self):
        record = {
            "annual_revenue": None,
            "cost_of_goods_sold": None,
            "operating_expenses": None,
            "depreciation_amortization": None,
            "interest_expense": None,
            "tax_expense": None,
            "current_assets": None,
            "current_liabilities": None,
            "total_assets": None,
            "total_liabilities": None,
            "total_equity": None,
            "annual_debt_principal_repayments": None,
        }

        result = calculate_affordability(record, 500000, 12, 36)

        self.assertEqual(result["status"], "Insufficient data")
        self.assertIsNone(result["estimated_post_loan_dscr"])

    def test_dscr_approximation(self):
        record = {
            "annual_revenue": 1000000,
            "cost_of_goods_sold": 600000,
            "operating_expenses": 100000,
            "depreciation_amortization": 50000,
            "interest_expense": 20000,
            "tax_expense": 30000,
            "current_assets": 300000,
            "current_liabilities": 100000,
            "total_assets": 800000,
            "total_liabilities": 300000,
            "total_equity": 500000,
            "annual_debt_principal_repayments": 30000,
        }

        result = calculate_affordability(record, 100000, 0, 12)

        self.assertAlmostEqual(result["existing_dscr"], 6.0)
        self.assertAlmostEqual(
            result["estimated_post_loan_dscr"],
            300000 / (50000 + 100000),
        )

    def test_scenario_comparison(self):
        scenarios = [
            {
                "name": "Small",
                "loan_amount": 500000,
                "annual_interest_rate": 10,
                "loan_tenure_months": 36,
            },
            {
                "name": "Medium",
                "loan_amount": 750000,
                "annual_interest_rate": 12,
                "loan_tenure_months": 48,
            },
            {
                "name": "Large",
                "loan_amount": 1000000,
                "annual_interest_rate": 14,
                "loan_tenure_months": 60,
            },
        ]

        comparison = compare_loan_scenarios(scenarios)

        self.assertEqual(len(comparison), 3)
        self.assertIn("Monthly EMI", comparison.columns)
        self.assertIn("Estimated Affordability", comparison.columns)


if __name__ == "__main__":
    unittest.main()
