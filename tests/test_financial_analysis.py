import tempfile
import unittest
from pathlib import Path

from database import db
from modules.financial_analysis import (
    build_historical_comparison,
    calculate_record_metrics,
    create_asset_liability_chart,
    create_ratio_overview_chart,
    create_revenue_expenses_profit_chart,
    get_metric_trends,
    map_record_to_calculation_inputs,
)


class FinancialAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_directory.name) / "analysis_test.db"
        db.initialize_database(self.database_path)

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_retrieve_financial_records(self):
        business_id = db.create_business(
            "Record Test",
            "Retail",
            database_path=self.database_path,
        )
        db.add_financial_record(
            business_id,
            "FY2025",
            database_path=self.database_path,
            annual_revenue=500000,
        )

        records = db.get_financial_records(
            business_id,
            database_path=self.database_path,
        )

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["reporting_period"], "FY2025")

    def test_integrates_with_calculation_engine(self):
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

        calculation_inputs = map_record_to_calculation_inputs(record)
        metrics = calculate_record_metrics(record)

        self.assertEqual(
            calculation_inputs["depreciation_and_amortization"],
            50000,
        )
        self.assertEqual(metrics["gross_profit"], 500000)
        self.assertEqual(metrics["ebit"], 250000)
        self.assertEqual(metrics["ebitda"], 300000)
        self.assertEqual(metrics["net_profit"], 180000)
        self.assertAlmostEqual(metrics["dscr"], 3.0)

    def test_missing_values_do_not_become_zero(self):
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

        metrics = calculate_record_metrics(record)

        self.assertIsNone(metrics["gross_profit"])
        self.assertIsNone(metrics["net_profit"])
        self.assertIsNone(metrics["working_capital"])

    def test_unavailable_ratios_are_returned_as_none(self):
        record = {
            "annual_revenue": 100000,
            "cost_of_goods_sold": 60000,
            "operating_expenses": 25000,
            "depreciation_amortization": 5000,
            "interest_expense": 10000,
            "tax_expense": 5000,
            "current_assets": 50000,
            "current_liabilities": 0,
            "total_assets": 200000,
            "total_liabilities": 100000,
            "total_equity": 100000,
            "annual_debt_principal_repayments": 20000,
        }

        metrics = calculate_record_metrics(record)

        self.assertIsNone(metrics["current_ratio"])
        self.assertIsNotNone(metrics["debt_to_equity_ratio"])
        self.assertIsNotNone(metrics["dscr"])

    def test_historical_comparisons_and_trends(self):
        business_id = db.create_business(
            "History Test",
            "Manufacturing",
            database_path=self.database_path,
        )
        db.add_financial_record(
            business_id,
            "FY2024",
            database_path=self.database_path,
            annual_revenue=400000,
            cost_of_goods_sold=250000,
            operating_expenses=80000,
            depreciation_amortization=20000,
            interest_expense=10000,
            tax_expense=10000,
            current_assets=100000,
            current_liabilities=50000,
            total_assets=300000,
            total_liabilities=150000,
            total_equity=150000,
            annual_debt_principal_repayments=20000,
        )
        db.add_financial_record(
            business_id,
            "FY2025",
            database_path=self.database_path,
            annual_revenue=500000,
            cost_of_goods_sold=280000,
            operating_expenses=90000,
            depreciation_amortization=25000,
            interest_expense=10000,
            tax_expense=15000,
            current_assets=130000,
            current_liabilities=60000,
            total_assets=350000,
            total_liabilities=170000,
            total_equity=180000,
            annual_debt_principal_repayments=20000,
        )
        records = db.get_financial_records(
            business_id,
            database_path=self.database_path,
        )

        comparison = build_historical_comparison(records)
        trends = get_metric_trends(records)

        self.assertEqual(len(comparison), 2)
        self.assertIn("Annual Revenue", comparison.columns)
        self.assertIn("Net Profit", comparison.columns)
        self.assertIn(trends["Annual Revenue"], ("Improving", "Declining", "Unchanged"))

    def test_business_with_no_financial_records(self):
        business_id = db.create_business(
            "Empty Test",
            "Services",
            database_path=self.database_path,
        )

        records = db.get_financial_records(
            business_id,
            database_path=self.database_path,
        )
        comparison = build_historical_comparison(records)

        self.assertEqual(records, [])
        self.assertTrue(comparison.empty)

    def test_charts_only_created_with_available_data(self):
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
        metrics = calculate_record_metrics(record)

        self.assertIsNone(create_revenue_expenses_profit_chart(record, metrics))
        self.assertIsNone(create_ratio_overview_chart(metrics))
        self.assertIsNone(create_asset_liability_chart(record))


if __name__ == "__main__":
    unittest.main()
