import inspect
import tempfile
import unittest
from pathlib import Path

import app
from database import db
from modules import (
    business_profile,
    credit_assessment,
    financial_analysis,
    loan_simulator,
    reports,
)


class ApplicationIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_directory.name) / "app_test.db"
        db.initialize_database(self.database_path)

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_application_imports_successfully(self):
        self.assertTrue(callable(app.main))
        self.assertTrue(callable(app.render_dashboard))
        self.assertEqual(len(app.NAVIGATION_ITEMS), 6)

    def test_all_module_entry_points_are_callable(self):
        entry_points = (
            business_profile.render_business_profile,
            financial_analysis.render_financial_analysis,
            credit_assessment.render_credit_assessment,
            loan_simulator.render_loan_simulator,
            reports.render_reports,
        )
        for entry_point in entry_points:
            self.assertTrue(callable(entry_point))

    def test_dashboard_empty_database_handling(self):
        dashboard = app.load_dashboard_metrics(self.database_path)

        self.assertEqual(dashboard["business_count"], 0)
        self.assertEqual(dashboard["financial_record_count"], 0)
        self.assertEqual(dashboard["businesses_with_records"], 0)
        self.assertIsNone(dashboard["latest_revenue"])
        self.assertTrue(dashboard["history"].empty)

    def test_business_selection_and_reporting_period_signatures(self):
        for render_function in (
            financial_analysis.render_financial_analysis,
            credit_assessment.render_credit_assessment,
            loan_simulator.render_loan_simulator,
            reports.render_reports,
        ):
            parameters = inspect.signature(render_function).parameters
            self.assertIn("selected_business_id", parameters)
            self.assertIn("selected_record_id", parameters)

    def test_dashboard_and_pdf_use_actual_database_values(self):
        business_id = db.create_business(
            "Integration Test",
            "Technology",
            "Application integration record",
            database_path=self.database_path,
        )
        record_id = db.add_financial_record(
            business_id,
            "FY2026",
            database_path=self.database_path,
            annual_revenue=900000,
            cost_of_goods_sold=500000,
            operating_expenses=200000,
            depreciation_amortization=50000,
            interest_expense=30000,
            tax_expense=40000,
            current_assets=250000,
            current_liabilities=100000,
            total_assets=700000,
            total_liabilities=300000,
            total_equity=400000,
            annual_debt_principal_repayments=60000,
        )

        dashboard = app.load_dashboard_metrics(self.database_path)
        pdf = reports.generate_report_for_selection(
            business_id,
            record_id,
            database_path=self.database_path,
        )

        self.assertEqual(dashboard["business_count"], 1)
        self.assertEqual(dashboard["financial_record_count"], 1)
        self.assertEqual(dashboard["latest_revenue"], 900000)
        self.assertEqual(dashboard["businesses_with_records"], 1)
        self.assertTrue(pdf.startswith(b"%PDF-"))


if __name__ == "__main__":
    unittest.main()
