import tempfile
import unittest
from pathlib import Path

from database import db
from modules.business_profile import (
    BusinessProfileValidationError,
    add_profile_financial_record,
    create_business_profile,
    delete_profile,
    delete_profile_financial_record,
    edit_profile_financial_record,
    edit_business_profile,
    get_balance_sheet_warning,
    reporting_period_exists,
    validate_business_details,
    validate_financial_values,
)


class BusinessProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_directory.name) / "profile_test.db"
        db.initialize_database(self.database_path)

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_validate_business_details(self):
        details = validate_business_details(
            "  Example SME  ",
            " Manufacturing ",
            "  Food components supplier  ",
        )

        self.assertEqual(details["business_name"], "Example SME")
        self.assertEqual(details["industry"], "Manufacturing")
        self.assertEqual(details["business_description"], "Food components supplier")

    def test_missing_business_details_are_rejected(self):
        with self.assertRaises(BusinessProfileValidationError):
            validate_business_details("", "Retail")
        with self.assertRaises(BusinessProfileValidationError):
            validate_business_details("Test", "")

    def test_negative_financial_values_are_rejected(self):
        with self.assertRaises(BusinessProfileValidationError):
            validate_financial_values(
                "FY2025",
                {"annual_revenue": -100},
            )

    def test_missing_financial_values_remain_null(self):
        cleaned = validate_financial_values(
            "FY2025",
            {"annual_revenue": None, "tax_expense": ""},
        )

        self.assertIsNone(cleaned["annual_revenue"])
        self.assertIsNone(cleaned["tax_expense"])

    def test_balance_sheet_warning(self):
        warning = get_balance_sheet_warning(
            100000,
            70000,
            50000,
        )

        self.assertIsNotNone(warning)
        self.assertIn("Balance sheet warning", warning)

    def test_create_edit_historical_and_delete_records(self):
        business_id, record_id = create_business_profile(
            "Northstar Trading",
            "Retail",
            "FY2024",
            business_description="Wholesale distributor",
            financial_values={
                "annual_revenue": 500000,
                "cost_of_goods_sold": 300000,
                "current_assets": 120000,
                "current_liabilities": 60000,
                "total_assets": 300000,
                "total_liabilities": 180000,
                "total_equity": 120000,
            },
            database_path=self.database_path,
        )

        business = db.get_business(
            business_id,
            database_path=self.database_path,
        )
        record = db.get_financial_record(
            record_id,
            database_path=self.database_path,
        )
        self.assertEqual(business["business_name"], "Northstar Trading")
        self.assertEqual(record["reporting_period"], "FY2024")
        self.assertIsNone(record["interest_expense"])

        changed = edit_business_profile(
            business_id,
            "Northstar Distribution",
            "Wholesale",
            "Updated distributor",
            database_path=self.database_path,
        )
        self.assertTrue(changed)

        second_record_id = add_profile_financial_record(
            business_id,
            "FY2025",
            {
                "annual_revenue": 550000,
                "cost_of_goods_sold": 320000,
            },
            database_path=self.database_path,
        )
        updated = edit_profile_financial_record(
            second_record_id,
            "FY2025-Updated",
            {
                "annual_revenue": 575000,
                "cost_of_goods_sold": 325000,
            },
            database_path=self.database_path,
        )
        self.assertTrue(updated)

        records = db.get_financial_records(
            business_id,
            database_path=self.database_path,
        )
        self.assertEqual(len(records), 2)

        deleted_record = delete_profile_financial_record(
            record_id,
            database_path=self.database_path,
        )
        self.assertTrue(deleted_record)
        self.assertIsNone(
            db.get_financial_record(
                record_id,
                database_path=self.database_path,
            )
        )

        deleted_business = delete_profile(
            business_id,
            database_path=self.database_path,
        )
        self.assertTrue(deleted_business)
        self.assertEqual(
            db.get_financial_records(
                business_id,
                database_path=self.database_path,
            ),
            [],
        )

    def test_duplicate_reporting_period_is_rejected(self):
        business_id, _ = create_business_profile(
            "Test Company",
            "Services",
            "FY2025",
            financial_values={"annual_revenue": 100000},
            database_path=self.database_path,
        )

        with self.assertRaises(BusinessProfileValidationError):
            add_profile_financial_record(
                business_id,
                " fy2025 ",
                {"annual_revenue": 110000},
                database_path=self.database_path,
            )

        self.assertTrue(
            reporting_period_exists(
                business_id,
                "FY2025",
                database_path=self.database_path,
            )
        )

    def test_duplicate_is_allowed_when_editing_same_record(self):
        business_id, record_id = create_business_profile(
            "Test Company",
            "Technology",
            "FY2025",
            financial_values=None,
            database_path=self.database_path,
        )

        changed = edit_profile_financial_record(
            record_id,
            "FY2025",
            {"annual_revenue": 125000},
            database_path=self.database_path,
        )

        self.assertTrue(changed)


if __name__ == "__main__":
    unittest.main()
