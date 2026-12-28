import os
import tempfile
import unittest
from pathlib import Path

from database.db import (
    DatabaseValidationError,
    add_financial_record,
    create_business,
    delete_business,
    delete_financial_record,
    get_all_businesses,
    get_business,
    get_financial_record,
    get_financial_records,
    initialize_database,
    update_business,
    update_financial_record,
)


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_directory.name) / "test.db"
        initialize_database(self.database_path)

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_database_initialization_creates_tables(self):
        import sqlite3

        connection = sqlite3.connect(self.database_path)
        try:
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
        finally:
            connection.close()

        self.assertIn("businesses", tables)
        self.assertIn("financial_records", tables)

    def test_create_and_retrieve_business(self):
        business_id = create_business(
            "Northstar Manufacturing",
            "Manufacturing",
            "Precision components supplier",
            database_path=self.database_path,
        )

        business = get_business(business_id, database_path=self.database_path)

        self.assertEqual(business["business_name"], "Northstar Manufacturing")
        self.assertEqual(business["industry"], "Manufacturing")
        self.assertEqual(business["business_description"], "Precision components supplier")

    def test_add_and_retrieve_financial_records(self):
        business_id = create_business(
            "Test Retail",
            "Retail",
            database_path=self.database_path,
        )
        record_id = add_financial_record(
            business_id,
            "FY2025",
            database_path=self.database_path,
            annual_revenue=500000,
            cost_of_goods_sold=300000,
            current_assets=120000,
            current_liabilities=60000,
        )

        records = get_financial_records(
            business_id,
            database_path=self.database_path,
        )
        record = get_financial_record(record_id, database_path=self.database_path)

        self.assertEqual(len(records), 1)
        self.assertEqual(record["annual_revenue"], 500000)
        self.assertEqual(record["reporting_period"], "FY2025")

    def test_update_business_details(self):
        business_id = create_business(
            "Old Name",
            "Retail",
            "Old description",
            database_path=self.database_path,
        )

        changed = update_business(
            business_id,
            business_name="New Name",
            industry="Services",
            business_description="Updated description",
            database_path=self.database_path,
        )
        business = get_business(business_id, database_path=self.database_path)

        self.assertTrue(changed)
        self.assertEqual(business["business_name"], "New Name")
        self.assertEqual(business["industry"], "Services")
        self.assertEqual(business["business_description"], "Updated description")

    def test_update_financial_record(self):
        business_id = create_business("Test", "Technology", database_path=self.database_path)
        record_id = add_financial_record(
            business_id,
            "FY2024",
            database_path=self.database_path,
            annual_revenue=100000,
        )

        changed = update_financial_record(
            record_id,
            database_path=self.database_path,
            reporting_period="FY2025",
            annual_revenue=125000,
        )
        record = get_financial_record(record_id, database_path=self.database_path)

        self.assertTrue(changed)
        self.assertEqual(record["reporting_period"], "FY2025")
        self.assertEqual(record["annual_revenue"], 125000)

    def test_delete_financial_record(self):
        business_id = create_business("Test", "Technology", database_path=self.database_path)
        record_id = add_financial_record(
            business_id,
            "FY2025",
            database_path=self.database_path,
        )

        deleted = delete_financial_record(
            record_id,
            database_path=self.database_path,
        )

        self.assertTrue(deleted)
        self.assertIsNone(
            get_financial_record(record_id, database_path=self.database_path)
        )

    def test_delete_business_cascades_financial_records(self):
        business_id = create_business("Test", "Technology", database_path=self.database_path)
        record_id = add_financial_record(
            business_id,
            "FY2025",
            database_path=self.database_path,
            annual_revenue=100000,
        )

        deleted = delete_business(
            business_id,
            database_path=self.database_path,
        )

        self.assertTrue(deleted)
        self.assertIsNone(
            get_business(business_id, database_path=self.database_path)
        )
        self.assertIsNone(
            get_financial_record(record_id, database_path=self.database_path)
        )
        self.assertEqual(
            get_financial_records(business_id, database_path=self.database_path),
            [],
        )

    def test_invalid_business_ids_are_rejected(self):
        with self.assertRaises(DatabaseValidationError):
            get_business(0, database_path=self.database_path)
        with self.assertRaises(DatabaseValidationError):
            add_financial_record(
                999,
                "FY2025",
                database_path=self.database_path,
            )

    def test_missing_required_fields_are_rejected(self):
        with self.assertRaises(DatabaseValidationError):
            create_business("", "Technology", database_path=self.database_path)
        with self.assertRaises(DatabaseValidationError):
            create_business("Test", "", database_path=self.database_path)

        business_id = create_business("Test", "Technology", database_path=self.database_path)
        with self.assertRaises(DatabaseValidationError):
            add_financial_record(
                business_id,
                "",
                database_path=self.database_path,
            )

    def test_optional_financial_values_preserve_null(self):
        business_id = create_business("Test", "Technology", database_path=self.database_path)
        record_id = add_financial_record(
            business_id,
            "FY2025",
            database_path=self.database_path,
            annual_revenue=None,
            cost_of_goods_sold=None,
        )

        record = get_financial_record(record_id, database_path=self.database_path)

        self.assertIsNone(record["annual_revenue"])
        self.assertIsNone(record["cost_of_goods_sold"])

    def test_retrieve_all_businesses(self):
        create_business("First", "Retail", database_path=self.database_path)
        create_business("Second", "Technology", database_path=self.database_path)

        businesses = get_all_businesses(database_path=self.database_path)

        self.assertEqual(len(businesses), 2)


if __name__ == "__main__":
    unittest.main()
