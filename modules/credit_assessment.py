"""Transparent, rule-based financial readiness assessment.

This module uses the existing database and calculation modules. It does not
produce bank credit approvals, scores, or machine-learning predictions.

All thresholds in ASSESSMENT_THRESHOLDS are illustrative screening ranges,
not universal lending standards. Industry and business context may require
different interpretations.
"""

from pathlib import Path
from typing import Optional

import streamlit as st

from database import db
from modules.financial_analysis import calculate_record_metrics


ASSESSMENT_THRESHOLDS = {
    "current_ratio_moderate": 1.5,
    "current_ratio_low": 1.0,
    "net_profit_margin_moderate": 5.0,
    "debt_to_equity_moderate": 2.0,
    "debt_to_equity_high": 3.0,
    "interest_coverage_moderate": 2.5,
    "interest_coverage_low": 1.5,
    "dscr_moderate": 1.25,
    "dscr_low": 1.0,
    "balance_sheet_relative_tolerance": 0.01,
}

FINANCIAL_FIELD_LABELS = {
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

ESSENTIAL_INFORMATION_FIELDS = (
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


def _finding(
    category: str,
    severity: str,
    title: str,
    explanation: str,
) -> dict:
    """Create a structured assessment finding."""
    return {
        "category": category,
        "severity": severity,
        "title": title,
        "explanation": explanation,
    }


def apply_simulated_values(
    saved_record: dict,
    simulated_values: dict,
) -> dict:
    """Copy a saved record and apply what-if values without changing saved data."""
    if not isinstance(saved_record, dict):
        raise TypeError("Saved financial record must be a dictionary.")
    if not isinstance(simulated_values, dict):
        raise TypeError("Simulated values must be a dictionary.")

    simulated_record = dict(saved_record)
    allowed_fields = set(FINANCIAL_FIELD_LABELS)
    unknown_fields = set(simulated_values) - allowed_fields
    if unknown_fields:
        raise ValueError(
            f"Unknown simulated fields: {', '.join(sorted(unknown_fields))}"
        )

    for field_name, value in simulated_values.items():
        if value is None:
            simulated_record[field_name] = None
            continue
        if isinstance(value, bool):
            raise ValueError(
                f"{FINANCIAL_FIELD_LABELS[field_name]} must be numeric or NULL."
            )
        try:
            number = float(value)
        except (TypeError, ValueError) as error:
            raise ValueError(
                f"{FINANCIAL_FIELD_LABELS[field_name]} must be numeric or NULL."
            ) from error
        if number != number or number in (float("inf"), float("-inf")):
            raise ValueError(
                f"{FINANCIAL_FIELD_LABELS[field_name]} must be finite."
            )
        if number < 0:
            raise ValueError(
                f"{FINANCIAL_FIELD_LABELS[field_name]} cannot be negative."
            )
        simulated_record[field_name] = number
    return simulated_record


def _missing_information(record: dict) -> list[str]:
    missing = []
    for field_name in ESSENTIAL_INFORMATION_FIELDS:
        value = record.get(field_name)
        if value is None or value == "":
            missing.append(FINANCIAL_FIELD_LABELS[field_name])
    return missing


def assess_financial_readiness(
    record: dict,
    thresholds: Optional[dict] = None,
) -> dict:
    """Run documented, rule-based financial readiness screening.

    Args:
        record: Financial record using database column names.
        thresholds: Optional overrides for illustrative screening thresholds.

    Returns:
        A structured dictionary containing category, strengths, weaknesses,
        risk indicators, missing information, and inconsistent data findings.
    """
    if not isinstance(record, dict):
        raise TypeError("Financial record must be a dictionary.")

    rules = dict(ASSESSMENT_THRESHOLDS)
    if thresholds:
        rules.update(thresholds)

    metrics = calculate_record_metrics(record)
    missing = _missing_information(record)
    invalid_values = []
    for field_name in ESSENTIAL_INFORMATION_FIELDS:
        value = record.get(field_name)
        if value is not None:
            if isinstance(value, bool):
                invalid_values.append(
                    f"{FINANCIAL_FIELD_LABELS[field_name]} is not a valid number."
                )
            elif not isinstance(value, (int, float)):
                invalid_values.append(
                    f"{FINANCIAL_FIELD_LABELS[field_name]} is not a valid number."
                )
            elif value < 0:
                invalid_values.append(
                    f"{FINANCIAL_FIELD_LABELS[field_name]} is negative."
                )

    strengths = []
    weaknesses = []
    risk_indicators = []

    current_ratio = metrics["current_ratio"]
    working_capital = metrics["working_capital"]
    if current_ratio is not None:
        if working_capital is not None and working_capital < 0:
            finding = _finding(
                "Liquidity",
                "high",
                "Short-term liabilities exceed current assets",
                (
                    f"Working capital is {working_capital:,.2f} and the current "
                    f"ratio is {current_ratio:.2f}x. This means current liabilities "
                    "exceed liquid current assets available to cover near-term obligations."
                ),
            )
            weaknesses.append(finding)
            risk_indicators.append(finding)
        elif current_ratio < rules["current_ratio_low"]:
            finding = _finding(
                "Liquidity",
                "high",
                "Low current ratio",
                (
                    f"The current ratio is {current_ratio:.2f}x, below the "
                    f"illustrative {rules['current_ratio_low']:.2f}x low-liquidity "
                    "screen. It indicates limited current asset coverage."
                ),
            )
            weaknesses.append(finding)
            risk_indicators.append(finding)
        elif current_ratio < rules["current_ratio_moderate"]:
            finding = _finding(
                "Liquidity",
                "moderate",
                "Moderate short-term coverage",
                (
                    f"The current ratio is {current_ratio:.2f}x, below the "
                    f"illustrative {rules['current_ratio_moderate']:.2f}x "
                    "moderate-coverage screen."
                ),
            )
            weaknesses.append(finding)
            risk_indicators.append(finding)
        else:
            strengths.append(
                _finding(
                    "Liquidity",
                    "strength",
                    "Strong current-asset coverage",
                    (
                        f"The current ratio is {current_ratio:.2f}x and working "
                        f"capital is {working_capital:,.2f}, both indicating "
                        "that current assets appear sufficient to cover current liabilities."
                    ),
                )
            )
    elif "Current assets" not in missing and "Current liabilities" not in missing:
        risk_indicators.append(
            _finding(
                "Liquidity",
                "moderate",
                "Liquidity ratio unavailable",
                "The current ratio could not be calculated because the current-liability denominator is unavailable or zero.",
            )
        )

    net_profit = metrics["net_profit"]
    net_profit_margin = metrics["net_profit_margin"]
    if net_profit is not None and net_profit < 0:
        finding = _finding(
            "Profitability",
            "high",
            "Negative net profitability",
            (
                f"Net profit is {net_profit:,.2f}, so after interest and tax "
                "expense the business reported a loss."
            ),
        )
        weaknesses.append(finding)
        risk_indicators.append(finding)
    elif (
        net_profit_margin is not None
        and net_profit_margin < rules["net_profit_margin_moderate"]
    ):
        finding = _finding(
            "Profitability",
            "moderate",
            "Low net profit margin",
            (
                f"The net profit margin is {net_profit_margin:.2f}% and is below "
                f"the illustrative {rules['net_profit_margin_moderate']:.2f}% "
                "screen. This leaves limited retained profit from revenue."
            ),
        )
        weaknesses.append(finding)
        risk_indicators.append(finding)
    elif net_profit is not None and net_profit_margin is not None:
        strengths.append(
            _finding(
                "Profitability",
                "strength",
                "Positive profitability",
                (
                    f"Net profit is {net_profit:,.2f} and the net profit margin "
                    f"is {net_profit_margin:.2f}%, indicating positive profitability "
                    "after interest and tax."
                ),
            )
        )

    total_equity = record.get("total_equity")
    debt_to_equity = metrics["debt_to_equity_ratio"]
    if total_equity is not None and total_equity < 0:
        finding = _finding(
            "Leverage",
            "high",
            "Negative equity",
            (
                f"Total equity is {total_equity:,.2f}. Negative equity indicates "
                "liabilities exceed assets and makes a normal debt-to-equity "
                "interpretation unreliable."
            ),
        )
        weaknesses.append(finding)
        risk_indicators.append(finding)
    elif total_equity == 0:
        finding = _finding(
            "Leverage",
            "high",
            "Zero equity",
            (
                "Total equity is zero, so the debt-to-equity ratio is unavailable "
                "and a zero denominator cannot demonstrate financial capacity."
            ),
        )
        weaknesses.append(finding)
        risk_indicators.append(finding)
    elif debt_to_equity is not None:
        if debt_to_equity > rules["debt_to_equity_high"]:
            finding = _finding(
                "Leverage",
                "high",
                "High liabilities relative to equity",
                (
                    f"The debt-to-equity ratio is {debt_to_equity:.2f}x, above "
                    f"the illustrative {rules['debt_to_equity_high']:.2f}x screen."
                ),
            )
            weaknesses.append(finding)
            risk_indicators.append(finding)
        elif debt_to_equity > rules["debt_to_equity_moderate"]:
            finding = _finding(
                "Leverage",
                "moderate",
                "Elevated liabilities relative to equity",
                (
                    f"The debt-to-equity ratio is {debt_to_equity:.2f}x, above "
                    f"the illustrative {rules['debt_to_equity_moderate']:.2f}x screen."
                ),
            )
            weaknesses.append(finding)
            risk_indicators.append(finding)
        else:
            strengths.append(
                _finding(
                    "Leverage",
                    "strength",
                    "Liabilities appear supported by equity",
                    (
                        f"The debt-to-equity ratio is {debt_to_equity:.2f}x, not "
                        "above the illustrative elevated-leverage screens."
                    ),
                )
            )

    interest_coverage = metrics["interest_coverage_ratio"]
    if interest_coverage is not None:
        if interest_coverage < rules["interest_coverage_low"]:
            finding = _finding(
                "Interest repayment",
                "high",
                "Poor interest coverage",
                (
                    f"Interest coverage is {interest_coverage:.2f}x, below the "
                    f"illustrative {rules['interest_coverage_low']:.2f}x screen. "
                    "EBIT provides limited earnings coverage for interest expense."
                ),
            )
            weaknesses.append(finding)
            risk_indicators.append(finding)
        elif interest_coverage < rules["interest_coverage_moderate"]:
            finding = _finding(
                "Interest repayment",
                "moderate",
                "Moderate interest coverage",
                (
                    f"Interest coverage is {interest_coverage:.2f}x, below the "
                    f"illustrative {rules['interest_coverage_moderate']:.2f}x screen."
                ),
            )
            weaknesses.append(finding)
            risk_indicators.append(finding)
        else:
            strengths.append(
                _finding(
                    "Interest repayment",
                    "strength",
                    "Interest appears covered by operating earnings",
                    (
                        f"Interest coverage is {interest_coverage:.2f}x, above "
                        "the illustrative moderate and low concern screens."
                    ),
                )
            )
    elif (
        record.get("interest_expense") is not None
        and record.get("interest_expense") == 0
    ):
        strengths.append(
            _finding(
                "Interest repayment",
                "strength",
                "No recorded interest expense",
                "Interest expense is zero, so the interest coverage denominator is unavailable and no interest repayment is recorded.",
            )
        )

    dscr = metrics["dscr"]
    if dscr is not None:
        if dscr < rules["dscr_low"]:
            finding = _finding(
                "Debt servicing",
                "high",
                "Poor debt-service coverage",
                (
                    f"DSCR is {dscr:.2f}x, below the illustrative "
                    f"{rules['dscr_low']:.2f}x screen. EBITDA is below the "
                    "combined interest and principal obligation."
                ),
            )
            weaknesses.append(finding)
            risk_indicators.append(finding)
        elif dscr < rules["dscr_moderate"]:
            finding = _finding(
                "Debt servicing",
                "moderate",
                "Moderate debt-service coverage",
                (
                    f"DSCR is {dscr:.2f}x, below the illustrative "
                    f"{rules['dscr_moderate']:.2f}x screen."
                ),
            )
            weaknesses.append(finding)
            risk_indicators.append(finding)
        else:
            strengths.append(
                _finding(
                    "Debt servicing",
                    "strength",
                    "Debt service appears covered",
                    (
                        f"DSCR is {dscr:.2f}x, above the illustrative "
                        "1.25x moderate-coverage screen."
                    ),
                )
            )
    elif (
        record.get("interest_expense") is not None
        and record.get("annual_debt_principal_repayments") is not None
        and (
            record["interest_expense"]
            + record["annual_debt_principal_repayments"]
            == 0
        )
    ):
        risk_indicators.append(
            _finding(
                "Debt servicing",
                "data",
                "No debt-service obligation recorded",
                "Interest and principal repayments are both zero, so DSCR is not meaningful as a coverage ratio.",
            )
        )

    data_quality_findings = []
    if missing:
        data_quality_findings.append(
            _finding(
                "Financial data quality",
                "missing",
                "Missing financial information",
                "Missing values: " + ", ".join(missing) + ".",
            )
        )
    if invalid_values:
        data_quality_findings.extend(
            _finding(
                "Financial data quality",
                "invalid",
                "Invalid financial information",
                message,
            )
            for message in invalid_values
        )

    total_assets = record.get("total_assets")
    total_liabilities = record.get("total_liabilities")
    if (
        total_assets is not None
        and total_liabilities is not None
        and total_equity is not None
    ):
        difference = total_assets - (total_liabilities + total_equity)
        tolerance = abs(total_assets) * rules[
            "balance_sheet_relative_tolerance"
        ]
        if abs(difference) > tolerance:
            data_quality_findings.append(
                _finding(
                    "Financial data quality",
                    "inconsistent",
                    "Inconsistent balance-sheet totals",
                    (
                        f"Total assets are {total_assets:,.2f}, while total "
                        f"liabilities plus total equity equal "
                        f"{total_liabilities + total_equity:,.2f}; difference "
                        f"is {difference:,.2f} beyond the illustrative "
                        "1% relative tolerance."
                    ),
                )
            )

    if missing or invalid_values or metrics["errors"]:
        category = "Insufficient data"
    else:
        high_or_inconsistent = any(
            finding["severity"] == "high"
            or finding["severity"] == "inconsistent"
            or finding["severity"] == "invalid"
            for finding in [
                *weaknesses,
                *risk_indicators,
                *data_quality_findings,
            ]
        )
        concern_count = sum(
            finding["severity"] in ("moderate", "high")
            for finding in weaknesses
        )
        if high_or_inconsistent or concern_count >= 3:
            category = "Significant financial concerns"
        elif concern_count > 0:
            category = "Moderate financial concerns"
        else:
            category = "Strong financial indicators"

    return {
        "category": category,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "risk_indicators": risk_indicators,
        "missing_information": missing,
        "data_quality": data_quality_findings,
        "metrics": metrics,
        "record": record,
    }


def render_credit_assessment(
    database_path: Optional[str | Path] = None,
    selected_business_id: Optional[int] = None,
    selected_record_id: Optional[int] = None,
) -> None:
    """Render the rule-based Creditworthiness Assessment section."""
    db.initialize_database(database_path)
    st.title("Creditworthiness Assessment")
    st.caption(
        "Rule-based financial screening only; this is not a bank credit approval."
    )

    businesses = db.get_all_businesses(database_path=database_path)
    if not businesses:
        st.info("No businesses are saved. Add a business in Business Profile.")
        return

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
        key="credit_business",
    )
    business_id = business_labels[selected_business_label]
    st.session_state["selected_business_id"] = business_id
    records = db.get_financial_records(
        business_id,
        database_path=database_path,
    )
    if not records:
        st.info("This business has no financial records.")
        return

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
        key="credit_record",
    )
    record_id = record_labels[selected_record_label]
    st.session_state["selected_record_id"] = record_id
    record = db.get_financial_record(
        record_id,
        database_path=database_path,
    )
    if record is None:
        st.warning("The selected financial record is no longer available.")
        return

    assessment = assess_financial_readiness(record)
    st.subheader("Overall financial readiness")
    category = assessment["category"]
    if category == "Strong financial indicators":
        st.success(category)
    elif category == "Moderate financial concerns":
        st.warning(category)
    elif category == "Significant financial concerns":
        st.error(category)
    else:
        st.info(category)

    st.caption(
        "Screening categories use configurable illustrative rules and are not "
        "predictive or universal lender standards."
    )

    result_columns = st.columns(2)
    with result_columns[0]:
        st.subheader("Financial strengths")
        if assessment["strengths"]:
            for finding in assessment["strengths"]:
                st.success(f"**{finding['title']}** — {finding['explanation']}")
        else:
            st.info("No strengths were identified from the available information.")

    with result_columns[1]:
        st.subheader("Financial weaknesses")
        if assessment["weaknesses"]:
            for finding in assessment["weaknesses"]:
                st.warning(f"**{finding['title']}** — {finding['explanation']}")
        else:
            st.info("No financial weaknesses were identified under the screening rules.")

    st.subheader("Potential credit risk indicators")
    if assessment["risk_indicators"]:
        for finding in assessment["risk_indicators"]:
            st.write(f"- **{finding['title']}:** {finding['explanation']}")
    else:
        st.write("No current risk indicators were triggered.")

    st.subheader("Missing information")
    if assessment["missing_information"]:
        for field_name in assessment["missing_information"]:
            st.write(f"- {field_name}")
    else:
        st.write("No essential information fields are missing.")

    st.subheader("Data quality")
    if assessment["data_quality"]:
        for finding in assessment["data_quality"]:
            st.write(f"- **{finding['title']}:** {finding['explanation']}")
    else:
        st.write("No missing, invalid, or inconsistent data findings were identified.")

    st.divider()
    st.subheader("What-if analysis")
    st.caption(
        "Simulated values are temporary and do not modify the saved financial record."
    )
    what_if_fields = (
        "current_assets",
        "current_liabilities",
        "annual_revenue",
        "operating_expenses",
        "interest_expense",
        "annual_debt_principal_repayments",
    )
    simulated_values = {}
    what_if_columns = st.columns(3)
    for index, field_name in enumerate(what_if_fields):
        with what_if_columns[index % 3]:
            current_value = record.get(field_name)
            value = st.number_input(
                FINANCIAL_FIELD_LABELS[field_name],
                min_value=0.0,
                value=(
                    float(current_value)
                    if current_value is not None
                    else 0.0
                ),
                step=1000.0,
                format="%.2f",
                key=f"what_if_{record_id}_{field_name}",
            )
            simulated_values[field_name] = value

    if st.button("Compare simulated assessment", key="run_what_if"):
        try:
            simulated_record = apply_simulated_values(record, simulated_values)
            simulated_assessment = assess_financial_readiness(simulated_record)
            st.write("**Saved assessment:** " + assessment["category"])
            if simulated_assessment["category"] == assessment["category"]:
                st.info(
                    "**Simulated assessment:** "
                    + simulated_assessment["category"]
                    + " (unchanged)"
                )
            else:
                st.warning(
                    "**Simulated assessment:** "
                    + simulated_assessment["category"]
                )
            st.caption("No saved values were changed.")
        except (TypeError, ValueError) as error:
            st.error(str(error))
