import re
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from database import db
from modules.reports import (
    build_report_sections,
    format_inr,
    generate_pdf_report,
    generate_report_for_selection,
)


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_directory.name) / "report_test.db"
        db.initialize_database(self.database_path)
        self.business = {
            "business_id": 1,
            "business_name": "Northstar Manufacturing",
            "industry": "Manufacturing",
            "business_description": "Precision component manufacturer",
        }
        self.record = {
            "record_id": 1,
            "business_id": 1,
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

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_pdf_generation_returns_valid_pdf(self):
        pdf = generate_pdf_report(
            self.business,
            self.record,
            generated_at=datetime(2026, 1, 15),
        )

        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", pdf[-1024:])
        self.assertGreater(len(pdf), 1000)

    def test_business_information_is_included(self):
        pdf = generate_pdf_report(
            self.business,
            self.record,
            generated_at=datetime(2026, 1, 15),
        )

        content = pdf.decode("latin1", errors="ignore")
        self.assertIn("Northstar Manufacturing", content)
        self.assertIn("Manufacturing", content)
        self.assertIn("Precision component manufacturer", content)
        self.assertIn("FY2025", content)

    def test_financial_analysis_is_included(self):
        sections = build_report_sections(self.business, self.record)

        self.assertEqual(sections["metrics"]["gross_profit"], 500000)
        self.assertEqual(sections["metrics"]["ebitda"], 300000)
        self.assertEqual(sections["metrics"]["net_profit"], 180000)

        pdf = generate_pdf_report(
            self.business,
            self.record,
            generated_at=datetime(2026, 1, 15),
        )
        content = pdf.decode("latin1", errors="ignore")
        self.assertIn("Financial Summary", content)
        self.assertIn("Financial Ratio Analysis", content)
        self.assertIn("Working capital", content)

    def test_credit_assessment_is_included(self):
        sections = build_report_sections(self.business, self.record)

        self.assertIn(
            sections["assessment"]["category"],
            (
                "Strong financial indicators",
                "Moderate financial concerns",
                "Significant financial concerns",
                "Insufficient data",
            ),
        )
        pdf = generate_pdf_report(
            self.business,
            self.record,
            generated_at=datetime(2026, 1, 15),
        )
        content = pdf.decode("latin1", errors="ignore")
        self.assertIn("Creditworthiness Assessment", content)
        self.assertIn("Financial strengths", content)
        self.assertIn("Potential risk indicators", content)

    def test_optional_loan_simulation_is_included(self):
        loan = {
            "loan_amount": 500000,
            "annual_interest_rate": 12,
            "loan_tenure_months": 36,
            "processing_fee": 2500,
        }
        sections = build_report_sections(
            self.business,
            self.record,
            loan_simulation=loan,
        )

        self.assertIsNotNone(sections["loan_totals"])
        self.assertIsNotNone(sections["affordability"])

        pdf = generate_pdf_report(
            self.business,
            self.record,
            loan_simulation=loan,
            generated_at=datetime(2026, 1, 15),
        )
        content = pdf.decode("latin1", errors="ignore")
        self.assertIn("Loan Simulation", content)
        self.assertIn("Monthly EMI", content)
        self.assertIn("Estimated post-loan DSCR", content)
        self.assertIn("Processing fee", content)

    def test_missing_financial_values_are_handled(self):
        record = dict(self.record)
        record["annual_revenue"] = None
        record["cost_of_goods_sold"] = None
        record["operating_expenses"] = None
        record["depreciation_amortization"] = None
        record["interest_expense"] = None
        record["tax_expense"] = None
        record["current_assets"] = None
        record["current_liabilities"] = None
        record["total_assets"] = None
        record["total_liabilities"] = None
        record["total_equity"] = None
        record["annual_debt_principal_repayments"] = None

        sections = build_report_sections(self.business, record)
        pdf = generate_pdf_report(
            self.business,
            record,
            generated_at=datetime(2026, 1, 15),
        )

        self.assertEqual(sections["assessment"]["category"], "Insufficient data")
        self.assertIn(b"Unavailable", pdf)
        self.assertIn(b"Missing Financial Information", pdf)

    def test_invalid_incomplete_record_is_rejected_or_reported(self):
        invalid_record = dict(self.record)
        invalid_record["annual_revenue"] = -100
        invalid_record["total_assets"] = 500000

        sections = build_report_sections(self.business, invalid_record)
        pdf = generate_pdf_report(
            self.business,
            invalid_record,
            generated_at=datetime(2026, 1, 15),
        )

        self.assertIn("negative", " ".join(
            finding["explanation"]
            for finding in sections["assessment"]["data_quality"]
        ).lower())
        self.assertTrue(pdf.startswith(b"%PDF-"))

    def test_report_contains_multiple_pages_when_complete(self):
        pdf = generate_pdf_report(
            self.business,
            self.record,
            loan_simulation={
                "loan_amount": 500000,
                "annual_interest_rate": 12,
                "loan_tenure_months": 36,
                "processing_fee": 2500,
            },
            generated_at=datetime(2026, 1, 15),
        )

        page_count = len(re.findall(rb"/Type\s*/Page\b", pdf))
        self.assertGreaterEqual(page_count, 3)

    def test_generate_report_for_selection_uses_database(self):
        business_id = db.create_business(
            "Database Report Company",
            "Services",
            "Reporting test",
            database_path=self.database_path,
        )
        record_id = db.add_financial_record(
            business_id,
            "FY2026",
            database_path=self.database_path,
            annual_revenue=800000,
            cost_of_goods_sold=500000,
        )

        pdf = generate_report_for_selection(
            business_id,
            record_id,
            database_path=self.database_path,
            generated_at=datetime(2026, 2, 1),
        )

        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertIn(b"Database Report Company", pdf)

    def test_inr_formatting(self):
        self.assertEqual(format_inr(1234567.5), "INR 1,234,567.50")
        self.assertEqual(format_inr(None), "Unavailable")


if __name__ == "__main__":
    unittest.main()
