"""SQLite database setup and operations for SME CreditLens.

This module contains no UI or financial-calculation logic. Optional financial
fields are stored as SQL NULL unless a caller explicitly supplies a value.
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Mapping, Optional
import sqlite3


PROJECT_DATABASE_FOLDER = Path(__file__).resolve().parent
DEFAULT_DATABASE_PATH = PROJECT_DATABASE_FOLDER / "sme_creditlens.db"
DB_PATH = DEFAULT_DATABASE_PATH


class DatabaseValidationError(ValueError):
    """Raised when required or invalid database input is supplied."""


def _database_path(database_path: Optional[str | Path] = None) -> Path:
    path = Path(database_path) if database_path is not None else DEFAULT_DATABASE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def get_database_connection(
    database_path: Optional[str | Path] = None,
) -> Iterator[sqlite3.Connection]:
    """Open a SQLite connection with foreign keys enabled and safe transactions."""
    path = _database_path(database_path)
    connection: Optional[sqlite3.Connection] = None
    try:
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
    except sqlite3.Error as error:
        raise sqlite3.DatabaseError(f"Database operation failed: {error}") from error
    finally:
        if connection is not None:
            connection.close()


def initialize_database(database_path: Optional[str | Path] = None) -> None:
    """Create the persistent SME CreditLens database and required tables."""
    with get_database_connection(database_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS businesses (
                business_id INTEGER PRIMARY KEY AUTOINCREMENT,
                business_name TEXT NOT NULL,
                industry TEXT NOT NULL,
                business_description TEXT,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS financial_records (
                record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                business_id INTEGER NOT NULL,
                reporting_period TEXT NOT NULL,
                annual_revenue REAL,
                cost_of_goods_sold REAL,
                operating_expenses REAL,
                depreciation_amortization REAL,
                interest_expense REAL,
                tax_expense REAL,
                current_assets REAL,
                current_liabilities REAL,
                total_assets REAL,
                total_liabilities REAL,
                total_equity REAL,
                annual_debt_principal_repayments REAL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (business_id)
                    REFERENCES businesses (business_id)
                    ON DELETE CASCADE
            );
            """
        )


def _required_text(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DatabaseValidationError(f"{field_name} is required")
    return value.strip()


def _validate_optional_financial_value(value: object, field_name: str) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool):
        raise DatabaseValidationError(f"{field_name} must be a number or NULL")
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise DatabaseValidationError(
            f"{field_name} must be a number or NULL"
        ) from error
    if number != number or number in (float("inf"), float("-inf")):
        raise DatabaseValidationError(f"{field_name} must be finite or NULL")
    return number


def create_business(
    business_name: str,
    industry: str,
    business_description: Optional[str] = None,
    database_path: Optional[str | Path] = None,
) -> int:
    """Create a business and return its new business ID."""
    clean_name = _required_text(business_name, "business_name")
    clean_industry = _required_text(industry, "industry")
    if business_description is not None and not isinstance(business_description, str):
        raise DatabaseValidationError("business_description must be text or NULL")

    with get_database_connection(database_path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO businesses
                (business_name, industry, business_description)
            VALUES (?, ?, ?)
            """,
            (clean_name, clean_industry, business_description),
        )
        return int(cursor.lastrowid)


def get_business(
    business_id: int,
    database_path: Optional[str | Path] = None,
) -> Optional[dict]:
    """Retrieve one business by ID, or return None when it does not exist."""
    if isinstance(business_id, bool) or not isinstance(business_id, int) or business_id <= 0:
        raise DatabaseValidationError("business_id must be a positive integer")

    with get_database_connection(database_path) as connection:
        row = connection.execute(
            "SELECT * FROM businesses WHERE business_id = ?",
            (business_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def get_all_businesses(
    database_path: Optional[str | Path] = None,
) -> list[dict]:
    """Retrieve all businesses ordered by creation time and ID."""
    with get_database_connection(database_path) as connection:
        rows = connection.execute(
            """
            SELECT * FROM businesses
            ORDER BY created_at DESC, business_id DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


_UNSET = object()


def update_business(
    business_id: int,
    business_name: object = _UNSET,
    industry: object = _UNSET,
    business_description: object = _UNSET,
    database_path: Optional[str | Path] = None,
) -> bool:
    """Update supplied business fields and return whether a row was changed."""
    if isinstance(business_id, bool) or not isinstance(business_id, int) or business_id <= 0:
        raise DatabaseValidationError("business_id must be a positive integer")

    updates: list[str] = []
    values: list[object] = []

    if business_name is not _UNSET:
        if business_name is None:
            raise DatabaseValidationError("business_name is required and cannot be NULL")
        updates.append("business_name = ?")
        values.append(_required_text(business_name, "business_name"))
    if industry is not _UNSET:
        if industry is None:
            raise DatabaseValidationError("industry is required and cannot be NULL")
        updates.append("industry = ?")
        values.append(_required_text(industry, "industry"))
    if business_description is not _UNSET:
        if business_description is None:
            updates.append("business_description = ?")
            values.append(None)
            if not updates:
                raise DatabaseValidationError("At least one business detail must be supplied")
        else:
            if not isinstance(business_description, str):
                raise DatabaseValidationError("business_description must be text or NULL")
            updates.append("business_description = ?")
            values.append(business_description)

    if not updates:
        raise DatabaseValidationError("At least one business detail must be supplied")

    updates.append("updated_at = CURRENT_TIMESTAMP")
    values.append(business_id)

    with get_database_connection(database_path) as connection:
        cursor = connection.execute(
            f"""
            UPDATE businesses
            SET {", ".join(updates)}
            WHERE business_id = ?
            """,
            tuple(values),
        )
        return cursor.rowcount > 0


def delete_business(
    business_id: int,
    database_path: Optional[str | Path] = None,
) -> bool:
    """Delete a business; its financial records are deleted by the foreign key."""
    if isinstance(business_id, bool) or not isinstance(business_id, int) or business_id <= 0:
        raise DatabaseValidationError("business_id must be a positive integer")

    with get_database_connection(database_path) as connection:
        cursor = connection.execute(
            "DELETE FROM businesses WHERE business_id = ?",
            (business_id,),
        )
        return cursor.rowcount > 0


FINANCIAL_FIELDS = (
    "annual_revenue",
    "cost_of_goods_sold",
    "operating_expenses",
    "depreciation_amortization",
    "interest_expense",
    "tax_expense",
    "current_assets",
    "current_liabilities",
    "total_assets",
    "total_liabilities",
    "total_equity",
    "annual_debt_principal_repayments",
)


def _validate_financial_record(
    values: Mapping[str, object],
    require_reporting_period: bool = True,
) -> dict[str, Optional[float] | str]:
    cleaned: dict[str, Optional[float] | str] = {}

    if require_reporting_period:
        cleaned["reporting_period"] = _required_text(
            values.get("reporting_period"),
            "reporting_period",
        )

    for field_name in FINANCIAL_FIELDS:
        cleaned[field_name] = _validate_optional_financial_value(
            values.get(field_name),
            field_name,
        )
    return cleaned


def add_financial_record(
    business_id: int,
    reporting_period: str,
    database_path: Optional[str | Path] = None,
    **financial_values: object,
) -> int:
    """Add a financial record for an existing business and return its record ID."""
    if isinstance(business_id, bool) or not isinstance(business_id, int) or business_id <= 0:
        raise DatabaseValidationError("business_id must be a positive integer")

    record_values: dict[str, object] = dict(financial_values)
    financial_data = record_values.pop("financial_data", None)
    if financial_data is not None:
        if not isinstance(financial_data, Mapping):
            raise DatabaseValidationError("financial_data must be a mapping")
        record_values.update(financial_data)
    record_values["reporting_period"] = reporting_period
    cleaned = _validate_financial_record(record_values)

    with get_database_connection(database_path) as connection:
        business = connection.execute(
            "SELECT 1 FROM businesses WHERE business_id = ?",
            (business_id,),
        ).fetchone()
        if business is None:
            raise DatabaseValidationError(
                f"business_id {business_id} does not refer to an existing business"
            )

        columns = ["business_id", "reporting_period", *FINANCIAL_FIELDS]
        placeholders = ", ".join("?" for _ in columns)
        column_names = ", ".join(columns)
        values = (
            business_id,
            cleaned["reporting_period"],
            *(cleaned[field_name] for field_name in FINANCIAL_FIELDS),
        )
        cursor = connection.execute(
            f"""
            INSERT INTO financial_records ({column_names})
            VALUES ({placeholders})
            """,
            values,
        )
        return int(cursor.lastrowid)


def get_financial_records(
    business_id: int,
    database_path: Optional[str | Path] = None,
) -> list[dict]:
    """Retrieve all financial records for a business, newest first."""
    if isinstance(business_id, bool) or not isinstance(business_id, int) or business_id <= 0:
        raise DatabaseValidationError("business_id must be a positive integer")

    with get_database_connection(database_path) as connection:
        rows = connection.execute(
            """
            SELECT * FROM financial_records
            WHERE business_id = ?
            ORDER BY created_at DESC, record_id DESC
            """,
            (business_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_financial_record(
    record_id: int,
    database_path: Optional[str | Path] = None,
) -> Optional[dict]:
    """Retrieve one financial record by record ID."""
    if isinstance(record_id, bool) or not isinstance(record_id, int) or record_id <= 0:
        raise DatabaseValidationError("record_id must be a positive integer")

    with get_database_connection(database_path) as connection:
        row = connection.execute(
            "SELECT * FROM financial_records WHERE record_id = ?",
            (record_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def update_financial_record(
    record_id: int,
    database_path: Optional[str | Path] = None,
    **updates: object,
) -> bool:
    """Update supplied fields on a financial record."""
    if isinstance(record_id, bool) or not isinstance(record_id, int) or record_id <= 0:
        raise DatabaseValidationError("record_id must be a positive integer")
    if not updates:
        raise DatabaseValidationError("At least one financial record field must be supplied")

    allowed_fields = {"reporting_period", *FINANCIAL_FIELDS}
    unknown_fields = set(updates) - allowed_fields
    if unknown_fields:
        names = ", ".join(sorted(unknown_fields))
        raise DatabaseValidationError(f"Unknown financial record fields: {names}")

    set_clauses: list[str] = []
    values: list[object] = []
    if "reporting_period" in updates:
        set_clauses.append("reporting_period = ?")
        values.append(
            _required_text(updates["reporting_period"], "reporting_period")
        )

    for field_name in FINANCIAL_FIELDS:
        if field_name in updates:
            set_clauses.append(f"{field_name} = ?")
            values.append(
                _validate_optional_financial_value(
                    updates[field_name],
                    field_name,
                )
            )

    values.append(record_id)
    with get_database_connection(database_path) as connection:
        cursor = connection.execute(
            f"""
            UPDATE financial_records
            SET {", ".join(set_clauses)}
            WHERE record_id = ?
            """,
            tuple(values),
        )
        return cursor.rowcount > 0


def delete_financial_record(
    record_id: int,
    database_path: Optional[str | Path] = None,
) -> bool:
    """Delete one financial record and return whether it existed."""
    if isinstance(record_id, bool) or not isinstance(record_id, int) or record_id <= 0:
        raise DatabaseValidationError("record_id must be a positive integer")

    with get_database_connection(database_path) as connection:
        cursor = connection.execute(
            "DELETE FROM financial_records WHERE record_id = ?",
            (record_id,),
        )
        return cursor.rowcount > 0


# Retrieve-style aliases make the database API explicit and convenient at call sites.
retrieve_business = get_business
retrieve_all_businesses = get_all_businesses
retrieve_financial_records = get_financial_records
retrieve_financial_record = get_financial_record


# The application database is created automatically when this module is loaded.
# Tests can always supply a temporary database path without touching this file.
initialize_database()
