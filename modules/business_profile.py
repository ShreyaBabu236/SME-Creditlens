"""Streamlit Business Profile interface for SME CreditLens.

This module uses database/db.py for persistence and does not contain SQL or
financial ratio calculations.
"""

from pathlib import Path
from typing import Optional

import streamlit as st

from database import db


COMMON_INDUSTRIES = (
    "Manufacturing",
    "Retail",
    "Wholesale",
    "Services",
    "Construction",
    "Healthcare",
    "Technology",
    "Food & Beverage",
    "Agriculture",
    "Transportation",
    "Professional Services",
    "Other",
)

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

FINANCIAL_LABELS = {
    "annual_revenue": "Annual revenue",
    "cost_of_goods_sold": "Cost of goods sold",
    "operating_expenses": "Operating expenses",
    "depreciation_amortization": "Depreciation and amortization",
    "interest_expense": "Interest expense",
    "tax_expense": "Tax expense",
    "current_assets": "Current assets",
    "current_liabilities": "Current liabilities",
    "total_assets": "Total assets",
    "total_liabilities": "Total liabilities",
    "total_equity": "Total equity",
    "annual_debt_principal_repayments": "Annual debt principal repayments",
}


class BusinessProfileValidationError(ValueError):
    """Raised by business-profile validation helpers."""


def validate_business_details(
    business_name: object,
    industry: object,
    business_description: object = None,
) -> dict[str, Optional[str]]:
    """Validate and normalize business profile details."""
    if not isinstance(business_name, str) or not business_name.strip():
        raise BusinessProfileValidationError("Business name is required.")
    if not isinstance(industry, str) or not industry.strip():
        raise BusinessProfileValidationError("Industry is required.")
    if business_description is not None and not isinstance(business_description, str):
        raise BusinessProfileValidationError("Business description must be text or blank.")

    return {
        "business_name": business_name.strip(),
        "industry": industry.strip(),
        "business_description": (
            business_description.strip()
            if isinstance(business_description, str) and business_description.strip()
            else None
        ),
    }


def validate_financial_values(
    reporting_period: object,
    financial_values: dict[str, object],
) -> dict[str, Optional[float] | str]:
    """Validate reporting period and preserve missing financial values as None."""
    if not isinstance(reporting_period, str) or not reporting_period.strip():
        raise BusinessProfileValidationError("Reporting period is required.")

    unknown_fields = set(financial_values) - set(FINANCIAL_FIELDS)
    if unknown_fields:
        raise BusinessProfileValidationError(
            f"Unknown financial fields: {', '.join(sorted(unknown_fields))}"
        )

    cleaned: dict[str, Optional[float] | str] = {
        "reporting_period": reporting_period.strip()
    }
    for field_name in FINANCIAL_FIELDS:
        value = financial_values.get(field_name)
        if value is None or value == "":
            cleaned[field_name] = None
            continue
        if isinstance(value, bool):
            raise BusinessProfileValidationError(
                f"{FINANCIAL_LABELS[field_name]} must be a number or left blank."
            )
        try:
            number = float(value)
        except (TypeError, ValueError) as error:
            raise BusinessProfileValidationError(
                f"{FINANCIAL_LABELS[field_name]} must be a number or left blank."
            ) from error
        if number != number or number in (float("inf"), float("-inf")):
            raise BusinessProfileValidationError(
                f"{FINANCIAL_LABELS[field_name]} must be a finite number."
            )
        if number < 0:
            raise BusinessProfileValidationError(
                f"{FINANCIAL_LABELS[field_name]} cannot be negative."
            )
        cleaned[field_name] = number

    return cleaned


def get_balance_sheet_warning(
    total_assets: Optional[float],
    total_liabilities: Optional[float],
    total_equity: Optional[float],
    tolerance: float = 0.01,
) -> Optional[str]:
    """Return a warning when the accounting equation differs beyond tolerance."""
    if total_assets is None or total_liabilities is None or total_equity is None:
        return None

    difference = total_assets - (total_liabilities + total_equity)
    relative_tolerance = abs(total_assets) * tolerance
    if abs(difference) <= relative_tolerance:
        return None

    return (
        "Balance sheet warning: total assets do not approximately equal "
        "total liabilities plus total equity "
        f"(difference: {difference:,.2f})."
    )


def reporting_period_exists(
    business_id: int,
    reporting_period: str,
    database_path: Optional[str | Path] = None,
    exclude_record_id: Optional[int] = None,
) -> bool:
    """Check for duplicate reporting periods without overwriting records."""
    normalized_period = reporting_period.strip().casefold()
    records = db.get_financial_records(
        business_id,
        database_path=database_path,
    )
    return any(
        record["record_id"] != exclude_record_id
        and str(record["reporting_period"]).strip().casefold() == normalized_period
        for record in records
    )


def create_business_profile(
    business_name: str,
    industry: str,
    reporting_period: str,
    business_description: Optional[str] = None,
    financial_values: Optional[dict[str, object]] = None,
    database_path: Optional[str | Path] = None,
) -> tuple[int, int]:
    """Create a business and its first financial record."""
    details = validate_business_details(
        business_name,
        industry,
        business_description,
    )
    financial_record = validate_financial_values(
        reporting_period,
        financial_values or {},
    )

    business_id = db.create_business(
        details["business_name"],
        details["industry"],
        details["business_description"],
        database_path=database_path,
    )
    try:
        record_id = add_profile_financial_record(
            business_id,
            reporting_period=reporting_period,
            financial_values=financial_record,
            database_path=database_path,
        )
    except Exception:
        db.delete_business(business_id, database_path=database_path)
        raise
    return business_id, record_id


def edit_business_profile(
    business_id: int,
    business_name: str,
    industry: str,
    business_description: Optional[str] = None,
    database_path: Optional[str | Path] = None,
) -> bool:
    """Validate and update business details."""
    details = validate_business_details(
        business_name,
        industry,
        business_description,
    )
    return db.update_business(
        business_id,
        business_name=details["business_name"],
        industry=details["industry"],
        business_description=details["business_description"],
        database_path=database_path,
    )


def add_profile_financial_record(
    business_id: int,
    reporting_period: str,
    financial_values: Optional[dict[str, object]] = None,
    database_path: Optional[str | Path] = None,
) -> int:
    """Add a financial record after duplicate-period and balance validation."""
    values = dict(financial_values or {})
    if "reporting_period" in values:
        values.pop("reporting_period")
    cleaned = validate_financial_values(reporting_period, values)

    if reporting_period_exists(
        business_id,
        cleaned["reporting_period"],
        database_path=database_path,
    ):
        raise BusinessProfileValidationError(
            f"A record for reporting period '{cleaned['reporting_period']}' already exists."
        )

    return db.add_financial_record(
        business_id,
        cleaned["reporting_period"],
        database_path=database_path,
        financial_data={
            field_name: cleaned[field_name]
            for field_name in FINANCIAL_FIELDS
        },
    )


def edit_profile_financial_record(
    record_id: int,
    reporting_period: str,
    financial_values: dict[str, object],
    database_path: Optional[str | Path] = None,
) -> bool:
    """Edit a record while preventing duplicate reporting periods."""
    cleaned = validate_financial_values(reporting_period, financial_values)
    record = db.get_financial_record(record_id, database_path=database_path)
    if record is None:
        raise db.DatabaseValidationError("The financial record does not exist.")

    if reporting_period_exists(
        record["business_id"],
        cleaned["reporting_period"],
        database_path=database_path,
        exclude_record_id=record_id,
    ):
        raise BusinessProfileValidationError(
            f"A record for reporting period '{cleaned['reporting_period']}' already exists."
        )

    updates = {"reporting_period": cleaned["reporting_period"]}
    updates.update(
        {field_name: cleaned[field_name] for field_name in FINANCIAL_FIELDS}
    )
    return db.update_financial_record(
        record_id,
        database_path=database_path,
        **updates,
    )


def delete_profile_financial_record(
    record_id: int,
    database_path: Optional[str | Path] = None,
) -> bool:
    """Delete a financial record through the database module."""
    return db.delete_financial_record(record_id, database_path=database_path)


def delete_profile(
    business_id: int,
    database_path: Optional[str | Path] = None,
) -> bool:
    """Delete a business and all associated records through the database module."""
    return db.delete_business(business_id, database_path=database_path)


def _optional_amount_input(
    label: str,
    key: str,
    existing_value: Optional[float] = None,
) -> Optional[float]:
    """Render an optional amount input and preserve blank values as None."""
    return st.number_input(
        label,
        min_value=0.0,
        value=(
            float(existing_value)
            if existing_value is not None
            else None
        ),
        step=1000.0,
        format="%.2f",
        placeholder="Leave blank if unavailable",
        key=key,
    )


def _financial_form(
    form_key: str,
    existing_record: Optional[dict] = None,
    submit_label: str = "Save financial record",
) -> tuple[bool, str, dict[str, Optional[float]], Optional[str]]:
    existing_record = existing_record or {}
    with st.form(form_key):
        reporting_period = st.text_input(
            "Reporting period",
            value=str(existing_record.get("reporting_period", "")),
        )

        st.markdown("**Income statement**")
        income_columns = st.columns(3)
        income_fields = (
            ("annual_revenue", "Annual revenue"),
            ("cost_of_goods_sold", "Cost of goods sold"),
            ("operating_expenses", "Operating expenses"),
            ("depreciation_amortization", "Depreciation and amortization"),
            ("interest_expense", "Interest expense"),
            ("tax_expense", "Tax expense"),
        )
        income_values = {}
        for index, (field_name, label) in enumerate(income_fields):
            with income_columns[index % 3]:
                income_values[field_name] = _optional_amount_input(
                    label,
                    f"{form_key}_{field_name}",
                    existing_record.get(field_name),
                )

        st.markdown("**Balance sheet**")
        balance_columns = st.columns(3)
        balance_fields = (
            ("current_assets", "Current assets"),
            ("current_liabilities", "Current liabilities"),
            ("total_assets", "Total assets"),
            ("total_liabilities", "Total liabilities"),
            ("total_equity", "Total equity"),
            (
                "annual_debt_principal_repayments",
                "Annual debt principal repayments",
            ),
        )
        balance_values = {}
        for index, (field_name, label) in enumerate(balance_fields):
            with balance_columns[index % 3]:
                balance_values[field_name] = _optional_amount_input(
                    label,
                    f"{form_key}_{field_name}",
                    existing_record.get(field_name),
                )

        submitted = st.form_submit_button(submit_label)

    values = {**income_values, **balance_values}
    warning = get_balance_sheet_warning(
        values["total_assets"],
        values["total_liabilities"],
        values["total_equity"],
    )
    return submitted, reporting_period.strip(), values, warning


def render_business_profile(database_path: Optional[str | Path] = None) -> None:
    """Render the Business Profile section in Streamlit."""
    db.initialize_database(database_path)
    st.title("Business Profile")
    st.caption("Create, maintain, and review SME business profiles and financial records.")

    tab_create, tab_manage = st.tabs(["Create profile", "Manage profiles"])

    with tab_create:
        st.subheader("1. Business details")
        with st.form("create_business_profile"):
            business_name = st.text_input("Business name")
            industry_choice = st.selectbox("Industry", COMMON_INDUSTRIES)
            custom_industry = (
                st.text_input("Other industry")
                if industry_choice == "Other"
                else ""
            )
            business_description = st.text_area(
                "Business description",
                placeholder="Briefly describe the business",
            )
            details_submitted = st.form_submit_button("Continue to financial record")

        if details_submitted:
            try:
                details = validate_business_details(
                    business_name,
                    (
                        custom_industry.strip()
                        if industry_choice == "Other"
                        else industry_choice
                    ),
                    business_description,
                )
                st.session_state["new_profile_details"] = details
                st.success("Business details validated.")
            except BusinessProfileValidationError as error:
                st.error(str(error))

        if "new_profile_details" in st.session_state:
            st.subheader("2. First financial record")
            submitted, reporting_period, financial_values, balance_warning = (
                _financial_form(
                    "create_profile_financial",
                    submit_label="Create business profile",
                )
            )
            if submitted:
                details = st.session_state["new_profile_details"]
                if balance_warning:
                    st.warning(balance_warning)
                try:
                    business_id, record_id = create_business_profile(
                        business_name=details["business_name"],
                        industry=details["industry"],
                        reporting_period=reporting_period,
                        business_description=details["business_description"],
                        financial_values=financial_values,
                        database_path=database_path,
                    )
                    st.success(
                        f"Created {details['business_name']} "
                        f"(business ID {business_id}, record ID {record_id})."
                    )
                    del st.session_state["new_profile_details"]
                except (
                    BusinessProfileValidationError,
                    db.DatabaseValidationError,
                ) as error:
                    st.error(str(error))
                except Exception as error:
                    st.error(f"Unable to save the business profile: {error}")

    with tab_manage:
        businesses = db.get_all_businesses(database_path=database_path)
        if not businesses:
            st.info("No saved businesses yet. Create one in the Create profile tab.")
            return

        business_labels = {
            f"{business['business_name']} ({business['business_id']})":
            business["business_id"]
            for business in businesses
        }
        selected_label = st.selectbox("Select a business", list(business_labels))
        selected_business_id = business_labels[selected_label]
        st.session_state["selected_business_id"] = selected_business_id
        business = db.get_business(
            selected_business_id,
            database_path=database_path,
        )
        if business is None:
            st.warning("The selected business is no longer available.")
            return

        st.subheader("Business details")
        industry_choices = list(COMMON_INDUSTRIES)
        current_industry = business["industry"]
        if current_industry not in industry_choices:
            industry_index = industry_choices.index("Other")
        else:
            industry_index = industry_choices.index(current_industry)

        with st.form("edit_business_profile"):
            edited_name = st.text_input(
                "Business name",
                value=business["business_name"],
            )
            edited_industry_choice = st.selectbox(
                "Industry",
                industry_choices,
                index=industry_index,
            )
            if edited_industry_choice == "Other":
                edited_custom_industry = st.text_input(
                    "Other industry",
                    value=(
                        current_industry
                        if current_industry not in COMMON_INDUSTRIES
                        else ""
                    ),
                )
            else:
                edited_custom_industry = ""
            edited_description = st.text_area(
                "Business description",
                value=business["business_description"] or "",
            )
            edit_business_submitted = st.form_submit_button("Save business details")

        if edit_business_submitted:
            edited_industry = (
                edited_custom_industry.strip()
                if edited_industry_choice == "Other"
                else edited_industry_choice
            )
            try:
                edit_business_profile(
                    selected_business_id,
                    edited_name,
                    edited_industry,
                    edited_description,
                    database_path=database_path,
                )
                st.success("Business details updated.")
                st.rerun()
            except (BusinessProfileValidationError, db.DatabaseValidationError) as error:
                st.error(str(error))

        st.divider()
        st.subheader("Add financial record")
        add_submitted, new_period, new_values, balance_warning = _financial_form(
            f"add_record_{selected_business_id}",
            submit_label="Add financial record",
        )
        if add_submitted:
            if balance_warning:
                st.warning(balance_warning)
            try:
                record_id = add_profile_financial_record(
                    selected_business_id,
                    new_period,
                    new_values,
                    database_path=database_path,
                )
                st.success(f"Added financial record ID {record_id}.")
                st.rerun()
            except (BusinessProfileValidationError, db.DatabaseValidationError) as error:
                st.error(str(error))

        st.divider()
        st.subheader("Historical financial records")
        records = db.get_financial_records(
            selected_business_id,
            database_path=database_path,
        )
        if not records:
            st.info("No financial records have been saved for this business.")
        else:
            record_labels = {
                f"{record['reporting_period']} (record ID {record['record_id']})":
                record["record_id"]
                for record in records
            }
            selected_record_label = st.selectbox(
                "Select a financial record",
                list(record_labels),
                key=f"record_selector_{selected_business_id}",
            )
            selected_record_id = record_labels[selected_record_label]
            selected_record = db.get_financial_record(
                selected_record_id,
                database_path=database_path,
            )

            if selected_record:
                st.markdown("**Saved record**")
                display_values = {
                    label: selected_record[field_name]
                    for field_name, label in FINANCIAL_LABELS.items()
                }
                display_values["Reporting period"] = selected_record["reporting_period"]
                st.dataframe(
                    [
                        {"Field": field, "Value": value}
                        for field, value in display_values.items()
                    ],
                    width="stretch",
                    hide_index=True,
                )

                st.markdown("**Edit record**")
                edit_submitted, edit_period, edit_values, edit_warning = (
                    _financial_form(
                        f"edit_record_{selected_record_id}",
                        existing_record=selected_record,
                        submit_label="Update financial record",
                    )
                )
                if edit_submitted:
                    if edit_warning:
                        st.warning(edit_warning)
                    try:
                        edit_profile_financial_record(
                            selected_record_id,
                            edit_period,
                            edit_values,
                            database_path=database_path,
                        )
                        st.success("Financial record updated.")
                        st.rerun()
                    except (
                        BusinessProfileValidationError,
                        db.DatabaseValidationError,
                    ) as error:
                        st.error(str(error))

                st.markdown("**Delete record**")
                with st.expander("Confirm financial record deletion"):
                    confirm_record_delete = st.checkbox(
                        "I confirm deletion of this financial record",
                        key=f"confirm_record_{selected_record_id}",
                    )
                    if st.button(
                        "Delete selected record",
                        key=f"delete_record_{selected_record_id}",
                        type="secondary",
                    ):
                        if confirm_record_delete:
                            delete_profile_financial_record(
                                selected_record_id,
                                database_path=database_path,
                            )
                            st.success("Financial record deleted.")
                            st.rerun()
                        else:
                            st.error("Confirm the deletion before proceeding.")

        st.divider()
        st.markdown("**Delete business**")
        with st.expander("Confirm business deletion"):
            confirm_business_delete = st.checkbox(
                "I understand this also deletes all financial records",
                key=f"confirm_business_{selected_business_id}",
            )
            if st.button(
                "Delete selected business",
                key=f"delete_business_{selected_business_id}",
                type="secondary",
            ):
                if confirm_business_delete:
                    delete_profile(
                        selected_business_id,
                        database_path=database_path,
                    )
                    st.success("Business and associated financial records deleted.")
                    st.rerun()
                else:
                    st.error("Confirm the deletion before proceeding.")
