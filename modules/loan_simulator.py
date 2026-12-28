"""Loan EMI, affordability approximation, and amortization calculations.

The affordability ratio in this module is an EBITDA-based approximation:

Estimated DSCR = EBITDA / (existing annual interest + existing annual
principal repayments + proposed annual EMI payments)

EBITDA is not exact cash flow and does not account for taxes, working-capital
changes, capital expenditure, or timing. This is a planning screen, not a bank
credit approval or guarantee of affordability.
"""

from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database import db
from modules.financial_analysis import calculate_record_metrics


class LoanValidationError(ValueError):
    """Raised when loan or affordability inputs are invalid."""


def validate_loan_inputs(
    loan_amount: object,
    annual_interest_rate: object,
    loan_tenure_months: object,
    processing_fee: object = 0.0,
) -> dict[str, float | int]:
    """Validate and normalize positive/non-negative loan inputs."""
    for label, value in (
        ("Loan amount", loan_amount),
        ("Annual interest rate", annual_interest_rate),
        ("Loan tenure", loan_tenure_months),
        ("Processing fee", processing_fee),
    ):
        if isinstance(value, bool) or value is None:
            raise LoanValidationError(f"{label} must be numeric.")
        try:
            float(value)
        except (TypeError, ValueError) as error:
            raise LoanValidationError(f"{label} must be numeric.") from error

    try:
        principal = float(loan_amount)
        annual_rate = float(annual_interest_rate)
        tenure = int(loan_tenure_months)
        fee = float(processing_fee)
    except (TypeError, ValueError) as error:
        raise LoanValidationError("Loan inputs contain invalid values.") from error

    numeric_values = (principal, annual_rate, float(tenure), fee)
    if any(
        value != value or value in (float("inf"), float("-inf"))
        for value in numeric_values
    ):
        raise LoanValidationError("Loan inputs must be finite numbers.")
    if principal <= 0:
        raise LoanValidationError("Loan amount must be positive.")
    if annual_rate < 0:
        raise LoanValidationError("Annual interest rate cannot be negative.")
    if tenure <= 0:
        raise LoanValidationError("Loan tenure must be positive.")
    if fee < 0:
        raise LoanValidationError("Processing fee cannot be negative.")

    return {
        "loan_amount": principal,
        "annual_interest_rate": annual_rate,
        "loan_tenure_months": tenure,
        "processing_fee": fee,
    }


def calculate_emi(
    loan_amount: object,
    annual_interest_rate: object,
    loan_tenure_months: object,
) -> dict[str, float | int]:
    """Calculate EMI, repayment totals, and interest for a reducing-balance loan."""
    inputs = validate_loan_inputs(
        loan_amount,
        annual_interest_rate,
        loan_tenure_months,
        0.0,
    )
    principal = inputs["loan_amount"]
    annual_rate = inputs["annual_interest_rate"]
    tenure = inputs["loan_tenure_months"]
    monthly_rate = annual_rate / 12.0 / 100.0

    if monthly_rate == 0:
        monthly_emi = principal / tenure
    else:
        growth_factor = (1.0 + monthly_rate) ** tenure
        monthly_emi = (
            principal
            * monthly_rate
            * growth_factor
            / (growth_factor - 1.0)
        )

    total_repayment = monthly_emi * tenure
    total_interest = total_repayment - principal
    return {
        "monthly_emi": monthly_emi,
        "total_repayment": total_repayment,
        "total_interest": total_interest,
        "loan_amount": principal,
        "annual_interest_rate": annual_rate,
        "loan_tenure_months": tenure,
    }


def calculate_loan_totals(
    loan_amount: object,
    annual_interest_rate: object,
    loan_tenure_months: object,
    processing_fee: object = 0.0,
) -> dict[str, float | int]:
    """Calculate EMI and all repayment costs, including processing fee."""
    inputs = validate_loan_inputs(
        loan_amount,
        annual_interest_rate,
        loan_tenure_months,
        processing_fee,
    )
    result = calculate_emi(
        inputs["loan_amount"],
        inputs["annual_interest_rate"],
        inputs["loan_tenure_months"],
    )
    fee = inputs["processing_fee"]
    result["processing_fee"] = fee
    result["total_cost"] = float(result["total_repayment"]) + fee
    return result


def generate_amortization_schedule(
    loan_amount: object,
    annual_interest_rate: object,
    loan_tenure_months: object,
) -> list[dict]:
    """Generate a month-by-month reducing-balance amortization schedule."""
    result = calculate_emi(
        loan_amount,
        annual_interest_rate,
        loan_tenure_months,
    )
    principal = float(result["loan_amount"])
    monthly_rate = float(result["annual_interest_rate"]) / 12.0 / 100.0
    tenure = int(result["loan_tenure_months"])
    emi = float(result["monthly_emi"])
    schedule = []
    opening_balance = principal

    for month in range(1, tenure + 1):
        interest_component = opening_balance * monthly_rate
        principal_component = emi - interest_component

        if month == tenure:
            actual_emi = opening_balance + interest_component
            principal_component = opening_balance
        else:
            actual_emi = emi

        if principal_component < 0:
            raise LoanValidationError(
                "EMI is insufficient to cover monthly interest."
            )

        closing_balance = opening_balance - principal_component
        if abs(closing_balance) < 0.01:
            closing_balance = 0.0

        schedule.append(
            {
                "Month": month,
                "Opening Balance": round(opening_balance, 2),
                "EMI": round(actual_emi, 2),
                "Interest Component": round(interest_component, 2),
                "Principal Component": round(principal_component, 2),
                "Closing Balance": round(max(closing_balance, 0.0), 2),
            }
        )
        opening_balance = closing_balance

    return schedule


def calculate_affordability(
    financial_record: dict,
    loan_amount: object,
    annual_interest_rate: object,
    loan_tenure_months: object,
) -> dict:
    """Estimate post-loan DSCR using EBITDA and annual debt obligations."""
    if not isinstance(financial_record, dict):
        raise TypeError("Financial record must be a dictionary.")

    loan = calculate_emi(
        loan_amount,
        annual_interest_rate,
        loan_tenure_months,
    )
    metrics = calculate_record_metrics(financial_record)
    ebitda = metrics["ebitda"]
    existing_interest = financial_record.get("interest_expense")
    existing_principal = financial_record.get(
        "annual_debt_principal_repayments"
    )

    if ebitda is None:
        return {
            "status": "Insufficient data",
            "existing_dscr": None,
            "estimated_post_loan_dscr": None,
            "proposed_annual_emi": float(loan["monthly_emi"]) * 12.0,
            "existing_annual_debt_service": (
                float(existing_interest) + float(existing_principal)
                if existing_interest is not None
                and existing_principal is not None
                else None
            ),
            "combined_annual_debt_service": None,
            "ebitda": None,
            "message": (
                "Affordability cannot be assessed reliably because EBITDA "
                "is unavailable. Required values include revenue, COGS, "
                "operating expenses, and depreciation/amortization."
            ),
        }
    if existing_interest is None or existing_principal is None:
        return {
            "status": "Insufficient data",
            "existing_dscr": None,
            "estimated_post_loan_dscr": None,
            "proposed_annual_emi": float(loan["monthly_emi"]) * 12.0,
            "existing_annual_debt_service": None,
            "combined_annual_debt_service": None,
            "ebitda": ebitda,
            "message": (
                "Affordability cannot be assessed reliably because existing "
                "annual interest expense or principal repayments are missing."
            ),
        }

    existing_interest = float(existing_interest)
    existing_principal = float(existing_principal)
    proposed_annual_emi = float(loan["monthly_emi"]) * 12.0
    existing_debt_service = existing_interest + existing_principal
    combined_debt_service = existing_debt_service + proposed_annual_emi

    existing_dscr = (
        ebitda / existing_debt_service
        if existing_debt_service > 0
        else None
    )
    estimated_post_loan_dscr = (
        ebitda / combined_debt_service
        if combined_debt_service > 0
        else None
    )

    if estimated_post_loan_dscr is None:
        status = "Insufficient data"
        message = (
            "The post-loan debt-service denominator is zero, so DSCR "
            "is not meaningful."
        )
    elif estimated_post_loan_dscr >= 1.25:
        status = "Indicative coverage appears adequate"
        message = (
            "The estimated post-loan DSCR is at or above 1.25x under this "
            "illustrative EBITDA approximation."
        )
    elif estimated_post_loan_dscr >= 1.0:
        status = "Moderate repayment coverage concern"
        message = (
            "The estimated post-loan DSCR is between 1.0x and 1.25x under "
            "this illustrative EBITDA approximation."
        )
    else:
        status = "Limited repayment coverage"
        message = (
            "The estimated post-loan DSCR is below 1.0x under this "
            "illustrative EBITDA approximation."
        )

    return {
        "status": status,
        "existing_dscr": existing_dscr,
        "estimated_post_loan_dscr": estimated_post_loan_dscr,
        "proposed_annual_emi": proposed_annual_emi,
        "existing_annual_debt_service": existing_debt_service,
        "combined_annual_debt_service": combined_debt_service,
        "ebitda": ebitda,
        "message": message
        + " EBITDA is not exact cash available for debt repayment.",
    }


def compare_loan_scenarios(
    scenarios: list[dict],
) -> pd.DataFrame:
    """Compare loan scenarios, optionally using financial_record for affordability."""
    if not isinstance(scenarios, list) or not 3 <= len(scenarios):
        raise LoanValidationError("At least three loan scenarios are required.")

    rows = []
    for index, scenario in enumerate(scenarios, start=1):
        if not isinstance(scenario, dict):
            raise LoanValidationError("Each loan scenario must be a dictionary.")
        totals = calculate_loan_totals(
            scenario["loan_amount"],
            scenario["annual_interest_rate"],
            scenario["loan_tenure_months"],
            scenario.get("processing_fee", 0.0),
        )
        affordability = scenario.get("affordability")
        rows.append(
            {
                "Scenario": scenario.get("name", f"Scenario {index}"),
                "Loan Amount": totals["loan_amount"],
                "Annual Interest Rate (%)": totals["annual_interest_rate"],
                "Tenure (months)": totals["loan_tenure_months"],
                "Processing Fee": totals["processing_fee"],
                "Monthly EMI": totals["monthly_emi"],
                "Total Interest": totals["total_interest"],
                "Total Repayment": totals["total_repayment"],
                "Total Cost": totals["total_cost"],
                "Estimated Affordability": (
                    affordability["status"]
                    if affordability is not None
                    and isinstance(affordability, dict)
                    else "Not assessed"
                ),
            }
        )
    return pd.DataFrame(rows)


def format_inr(amount: Optional[float]) -> str:
    """Format a numeric amount using Indian Rupee presentation."""
    if amount is None:
        return "Unavailable"
    return f"₹{amount:,.2f}"


def create_principal_interest_chart(result: dict) -> go.Figure:
    """Create a principal-versus-interest breakdown chart."""
    return go.Figure(
        go.Pie(
            labels=["Principal", "Interest", "Processing Fee"],
            values=[
                result["loan_amount"],
                result["total_interest"],
                result.get("processing_fee", 0.0),
            ],
            hole=0.45,
        )
    ).update_layout(
        title="Loan Cost Composition",
        template="plotly_white",
        height=400,
    )


def create_repayment_composition_chart(result: dict) -> go.Figure:
    """Create a principal and interest stacked repayment composition."""
    figure = go.Figure()
    figure.add_bar(
        name="Principal",
        x=["Total Repayment"],
        y=[result["loan_amount"]],
        marker_color="#2563EB",
    )
    figure.add_bar(
        name="Interest",
        x=["Total Repayment"],
        y=[result["total_interest"]],
        marker_color="#F59E0B",
    )
    figure.update_layout(
        barmode="stack",
        title="Repayment Composition",
        yaxis_title="INR",
        template="plotly_white",
        height=400,
    )
    return figure


def create_scenario_emi_chart(comparison: pd.DataFrame) -> go.Figure:
    """Create a monthly EMI comparison across loan scenarios."""
    figure = go.Figure(
        go.Bar(
            x=comparison["Scenario"],
            y=comparison["Monthly EMI"],
            text=comparison["Monthly EMI"].map(
                lambda value: format_inr(float(value))
            ),
            textposition="outside",
            marker_color="#0F766E",
        )
    )
    figure.update_layout(
        title="Monthly EMI Comparison",
        yaxis_title="INR",
        template="plotly_white",
        height=400,
    )
    return figure


def render_loan_simulator(
    database_path: Optional[str | Path] = None,
    selected_business_id: Optional[int] = None,
    selected_record_id: Optional[int] = None,
) -> None:
    """Render the Loan Simulator Streamlit interface."""
    db.initialize_database(database_path)
    st.title("Loan Simulator")
    st.caption(
        "Estimate reducing-balance EMIs and debt-service coverage using "
        "transparent arithmetic."
    )

    st.subheader("Loan inputs")
    loan_columns = st.columns(4)
    with loan_columns[0]:
        loan_amount = st.number_input(
            "Proposed loan amount (INR)",
            min_value=0.0,
            value=1000000.0,
            step=50000.0,
            format="%.2f",
        )
    with loan_columns[1]:
        annual_rate = st.number_input(
            "Annual interest rate (%)",
            min_value=0.0,
            value=12.0,
            step=0.25,
            format="%.2f",
        )
    with loan_columns[2]:
        tenure = st.number_input(
            "Loan tenure (months)",
            min_value=1,
            value=36,
            step=1,
        )
    with loan_columns[3]:
        fee = st.number_input(
            "Processing fee (INR)",
            min_value=0.0,
            value=0.0,
            step=1000.0,
            format="%.2f",
        )

    try:
        loan_totals = calculate_loan_totals(
            loan_amount,
            annual_rate,
            tenure,
            fee,
        )
    except LoanValidationError as error:
        st.error(str(error))
        return

    metric_columns = st.columns(4)
    metric_columns[0].metric(
        "Monthly EMI",
        format_inr(float(loan_totals["monthly_emi"])),
    )
    metric_columns[1].metric(
        "Total interest",
        format_inr(float(loan_totals["total_interest"])),
    )
    metric_columns[2].metric(
        "Total repayment",
        format_inr(float(loan_totals["total_repayment"])),
    )
    metric_columns[3].metric(
        "Total cost incl. fee",
        format_inr(float(loan_totals["total_cost"])),
    )

    chart_columns = st.columns(2)
    chart_columns[0].plotly_chart(
        create_principal_interest_chart(loan_totals),
        width="stretch",
    )
    chart_columns[1].plotly_chart(
        create_repayment_composition_chart(loan_totals),
        width="stretch",
    )

    st.divider()
    st.subheader("Repayment affordability")
    businesses = db.get_all_businesses(database_path=database_path)
    if not businesses:
        st.info("No businesses are saved. Add a business in Business Profile.")
    else:
        business_labels = {
            f"{business['business_name']} ({business['business_id']})":
            business["business_id"]
            for business in businesses
        }
        business_ids = list(business_labels.values())
        business_index = (
            business_ids.index(selected_business_id)
            if selected_business_id in business_ids
            else 0
        )
        selected_business_label = st.selectbox(
            "Select a business",
            list(business_labels),
            index=business_index,
            key="loan_business",
        )
        business_id = business_labels[selected_business_label]
        st.session_state["selected_business_id"] = business_id
        records = db.get_financial_records(
            business_id,
            database_path=database_path,
        )
        if not records:
            st.info("This business has no financial records.")
        else:
            record_labels = {
                f"{record['reporting_period']} (record ID {record['record_id']})":
                record["record_id"]
                for record in records
            }
            record_ids = list(record_labels.values())
            record_index = (
                record_ids.index(selected_record_id)
                if selected_record_id in record_ids
                else 0
            )
            selected_record_label = st.selectbox(
                "Select reporting period",
                list(record_labels),
                index=record_index,
                key="loan_record",
            )
            record_id = record_labels[selected_record_label]
            st.session_state["selected_record_id"] = record_id
            record = db.get_financial_record(
                record_id,
                database_path=database_path,
            )
            if record is None:
                st.warning("The selected financial record is unavailable.")
            else:
                affordability = calculate_affordability(
                    record,
                    loan_totals["loan_amount"],
                    loan_totals["annual_interest_rate"],
                    loan_totals["loan_tenure_months"],
                )
                st.write(
                    "**Estimated affordability:** "
                    + affordability["status"]
                )
                st.caption(
                    "This is an EBITDA-based approximation, not exact cash flow "
                    "or a bank approval."
                )
                affordability_columns = st.columns(4)
                affordability_columns[0].metric(
                    "Proposed annual EMI",
                    format_inr(affordability["proposed_annual_emi"]),
                )
                affordability_columns[1].metric(
                    "Existing annual debt service",
                    format_inr(affordability["existing_annual_debt_service"]),
                )
                affordability_columns[2].metric(
                    "Combined annual debt service",
                    format_inr(affordability["combined_annual_debt_service"]),
                )
                affordability_columns[3].metric(
                    "Estimated post-loan DSCR",
                    (
                        f"{affordability['estimated_post_loan_dscr']:.2f}x"
                        if affordability["estimated_post_loan_dscr"] is not None
                        else "Unavailable"
                    ),
                )
                st.write(affordability["message"])

    st.divider()
    st.subheader("Loan scenario comparison")
    scenario_columns = st.columns(3)
    scenario_values = []
    for index, column in enumerate(scenario_columns, start=1):
        with column:
            st.markdown(f"**Scenario {index}**")
            scenario_amount = st.number_input(
                f"Amount {index}",
                min_value=0.0,
                value=(
                    float(loan_totals["loan_amount"])
                    * (0.8 if index == 1 else 1.0 if index == 2 else 1.2)
                ),
                step=50000.0,
                format="%.2f",
                key=f"scenario_amount_{index}",
            )
            scenario_rate = st.number_input(
                f"Rate {index} (%)",
                min_value=0.0,
                value=float(loan_totals["annual_interest_rate"]),
                step=0.25,
                format="%.2f",
                key=f"scenario_rate_{index}",
            )
            scenario_tenure = st.number_input(
                f"Tenure {index} (months)",
                min_value=1,
                value=int(loan_totals["loan_tenure_months"]),
                step=1,
                key=f"scenario_tenure_{index}",
            )
            scenario_values.append(
                {
                    "name": f"Scenario {index}",
                    "loan_amount": scenario_amount,
                    "annual_interest_rate": scenario_rate,
                    "loan_tenure_months": scenario_tenure,
                    "processing_fee": 0.0,
                }
            )

    try:
        comparison = compare_loan_scenarios(scenario_values)
        st.dataframe(
            comparison,
            width="stretch",
            hide_index=True,
        )
        st.plotly_chart(
            create_scenario_emi_chart(comparison),
            width="stretch",
        )
    except LoanValidationError as error:
        st.error(str(error))

    st.divider()
    st.subheader("Amortization schedule")
    schedule = generate_amortization_schedule(
        loan_totals["loan_amount"],
        loan_totals["annual_interest_rate"],
        loan_totals["loan_tenure_months"],
    )
    st.dataframe(
        pd.DataFrame(schedule),
        width="stretch",
        hide_index=True,
    )
