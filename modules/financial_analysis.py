"""Financial performance and ratio analysis for SME CreditLens.

This module retrieves records through database/db.py and calculates values
through utils/calculations.py. It contains no duplicate financial formulas.
"""

import re
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database import db
from utils.calculations import calculate_financial_metrics


METRIC_EXPLANATIONS = {
    "annual_revenue": (
        "Total recognized sales or service revenue for the reporting period.",
        "Higher revenue can indicate stronger scale or demand, but it is not "
        "automatically more profitable; low or declining revenue may reduce capacity.",
    ),
    "gross_profit": (
        "Revenue remaining after cost of goods sold.",
        "A higher value can indicate stronger direct profitability. The amount "
        "depends on scale, while the margin better shows efficiency.",
    ),
    "operating_profit": (
        "EBIT: gross profit less operating expenses and depreciation/amortization.",
        "Higher operating profit shows stronger core operating performance. "
        "Negative or declining EBIT may indicate weak operating efficiency.",
    ),
    "ebitda": (
        "EBIT plus depreciation and amortization.",
        "Higher EBITDA may indicate stronger operating cash-generation potential "
        "before financing and non-cash charges, while lower values warrant review.",
    ),
    "net_profit": (
        "EBIT less interest expense and tax expense.",
        "Positive net profit supports retained earnings, but persistently low or "
        "negative profit can reduce financial flexibility.",
    ),
    "gross_profit_margin": (
        "Gross profit as a percentage of revenue.",
        "A higher margin can reflect better pricing or cost control. A low margin "
        "is context-sensitive and should be compared with industry peers.",
    ),
    "operating_profit_margin": (
        "Operating profit as a percentage of revenue.",
        "Higher margins may indicate better operating efficiency. Low or negative "
        "margins may show that operating costs leave insufficient profit.",
    ),
    "net_profit_margin": (
        "Net profit as a percentage of revenue.",
        "Higher margins can indicate stronger overall profitability after interest "
        "and tax. Low margins may leave limited room for debt or reinvestment.",
    ),
    "current_ratio": (
        "Current assets divided by current liabilities.",
        "A higher ratio generally indicates stronger short-term coverage, while "
        "a low ratio may indicate liquidity pressure. Excessively high values "
        "may also suggest underused assets.",
    ),
    "debt_to_equity_ratio": (
        "Total liabilities divided by total equity.",
        "Higher values indicate greater reliance on liabilities rather than owner "
        "funding. The acceptable range differs substantially by industry.",
    ),
    "interest_coverage_ratio": (
        "EBIT divided by interest expense.",
        "Higher coverage indicates more EBIT available for interest obligations. "
        "Low or unavailable coverage can indicate elevated interest sensitivity.",
    ),
    "dscr": (
        "EBITDA divided by interest expense plus principal repayments.",
        "Higher DSCR indicates more cash-generation coverage for debt service. "
        "Low DSCR may indicate limited repayment headroom, subject to industry "
        "and cash-flow context.",
    ),
    "working_capital": (
        "Current assets minus current liabilities.",
        "Positive working capital may support near-term operations. Negative "
        "working capital is not inherently impossible, but may warrant context.",
    ),
}


def map_record_to_calculation_inputs(record: dict) -> dict:
    """Map database financial-record names to calculation-engine input names."""
    return {
        "annual_revenue": record.get("annual_revenue"),
        "cost_of_goods_sold": record.get("cost_of_goods_sold"),
        "operating_expenses": record.get("operating_expenses"),
        "depreciation_and_amortization": record.get(
            "depreciation_amortization"
        ),
        "interest_expense": record.get("interest_expense"),
        "tax_expense": record.get("tax_expense"),
        "current_assets": record.get("current_assets"),
        "current_liabilities": record.get("current_liabilities"),
        "total_assets": record.get("total_assets"),
        "total_liabilities": record.get("total_liabilities"),
        "total_equity": record.get("total_equity"),
        "annual_debt_principal_repayments": record.get(
            "annual_debt_principal_repayments"
        ),
    }


def calculate_record_metrics(record: dict) -> dict:
    """Integrate one database record with the existing calculation engine."""
    if not isinstance(record, dict):
        raise TypeError("Financial record must be a dictionary.")

    inputs = map_record_to_calculation_inputs(record)
    return calculate_financial_metrics(inputs)


def get_businesses_with_records(
    database_path: Optional[str | Path] = None,
) -> list[dict]:
    """Retrieve businesses that have at least one financial record."""
    businesses = db.get_all_businesses(database_path=database_path)
    return [
        business
        for business in businesses
        if db.get_financial_records(
            business["business_id"],
            database_path=database_path,
        )
    ]


def build_historical_comparison(records: list[dict]) -> pd.DataFrame:
    """Build a comparison table without treating missing values as zero."""
    rows = []
    for record in sorted(
        records,
        key=lambda item: (
            str(item.get("created_at", "")),
            int(item.get("record_id", 0)),
        ),
    ):
        metrics = calculate_record_metrics(record)
        row = {
            "Reporting period": record.get("reporting_period"),
            "Annual Revenue": record.get("annual_revenue"),
            "Gross Profit": metrics["gross_profit"],
            "Operating Profit (EBIT)": metrics["operating_profit"],
            "EBITDA": metrics["ebitda"],
            "Net Profit": metrics["net_profit"],
            "Gross Profit Margin (%)": metrics["gross_profit_margin"],
            "Operating Profit Margin (%)": metrics["operating_profit_margin"],
            "Net Profit Margin (%)": metrics["net_profit_margin"],
            "Current Ratio": metrics["current_ratio"],
            "Debt-to-Equity Ratio": metrics["debt_to_equity_ratio"],
            "Interest Coverage Ratio": metrics["interest_coverage_ratio"],
            "DSCR": metrics["dscr"],
            "Working Capital": metrics["working_capital"],
        }
        rows.append(row)
    return pd.DataFrame(rows)


def _period_kind(reporting_period: object) -> Optional[str]:
    text = str(reporting_period).strip().upper()
    if re.fullmatch(r"FY\s*\d{4}", text):
        return "fy"
    if re.fullmatch(r"\d{4}", text):
        return "year"
    if re.fullmatch(r"Q[1-4]\s*(?:FY\s*)?\d{4}", text):
        return "quarter"
    if re.fullmatch(r"\d{4}-\d{2}", text):
        return "month"
    return None


def get_metric_trends(
    records: list[dict],
) -> dict[str, str]:
    """Identify directional changes only for comparable periods with values."""
    ordered_records = sorted(
        records,
        key=lambda item: (
            str(item.get("created_at", "")),
            int(item.get("record_id", 0)),
        ),
    )
    trend_fields = {
        "Annual Revenue": ("annual_revenue", False),
        "Gross Profit": ("gross_profit", True),
        "Net Profit": ("net_profit", True),
        "Gross Profit Margin": ("gross_profit_margin", True),
        "Operating Profit Margin": ("operating_profit_margin", True),
        "Net Profit Margin": ("net_profit_margin", True),
        "Current Ratio": ("current_ratio", True),
        "Debt-to-Equity Ratio": ("debt_to_equity_ratio", True),
        "Interest Coverage Ratio": ("interest_coverage_ratio", True),
        "DSCR": ("dscr", True),
        "Working Capital": ("working_capital", True),
    }

    trends: dict[str, str] = {}
    for label, (field_name, calculated) in trend_fields.items():
        previous_value: Optional[float] = None
        previous_period_kind: Optional[str] = None
        latest_status = "Not enough comparable data"

        for record in ordered_records:
            period_kind = _period_kind(record.get("reporting_period"))
            if calculated:
                value = calculate_record_metrics(record).get(field_name)
            else:
                value = record.get(field_name)

            if value is None or period_kind is None:
                previous_value = None
                previous_period_kind = None
                continue

            if (
                previous_value is not None
                and previous_period_kind == period_kind
            ):
                if value > previous_value:
                    latest_status = "Improving"
                elif value < previous_value:
                    latest_status = "Declining"
                else:
                    latest_status = "Unchanged"

            previous_value = value
            previous_period_kind = period_kind

        trends[label] = latest_status
    return trends


def format_metric_value(metric_name: str, value: Optional[float]) -> str:
    """Format a metric while preserving unavailable values as explicit text."""
    if value is None:
        return "Unavailable"
    if metric_name in {
        "gross_profit_margin",
        "operating_profit_margin",
        "net_profit_margin",
    }:
        return f"{value:.2f}%"
    if metric_name in {
        "current_ratio",
        "debt_to_equity_ratio",
        "interest_coverage_ratio",
        "dscr",
    }:
        return f"{value:.2f}x"
    return f"{value:,.2f}"


def create_revenue_expenses_profit_chart(record: dict, metrics: dict) -> Optional[go.Figure]:
    """Create a revenue, expense, and profit bar chart when values exist."""
    revenue = record.get("annual_revenue")
    net_profit = metrics.get("net_profit")
    expense_fields = (
        "cost_of_goods_sold",
        "operating_expenses",
        "depreciation_amortization",
        "interest_expense",
        "tax_expense",
    )
    expense_values = [
        record.get(field_name)
        for field_name in expense_fields
        if record.get(field_name) is not None
    ]
    if revenue is None and net_profit is None and not expense_values:
        return None

    labels = []
    values = []
    if revenue is not None:
        labels.append("Annual Revenue")
        values.append(revenue)
    if expense_values:
        labels.append("Available Expenses")
        values.append(sum(expense_values))
    if net_profit is not None:
        labels.append("Net Profit")
        values.append(net_profit)

    figure = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            text=[f"{value:,.2f}" for value in values],
            textposition="outside",
            marker_color=["#3B82F6", "#F59E0B", "#10B981"][:len(values)],
        )
    )
    figure.update_layout(
        title="Revenue, Expenses, and Profit",
        yaxis_title="Amount",
        template="plotly_white",
        height=400,
    )
    return figure


def create_ratio_overview_chart(metrics: dict) -> Optional[go.Figure]:
    """Create a chart containing only available financial ratios."""
    ratio_fields = (
        ("gross_profit_margin", "Gross Profit Margin"),
        ("operating_profit_margin", "Operating Profit Margin"),
        ("net_profit_margin", "Net Profit Margin"),
        ("current_ratio", "Current Ratio"),
        ("debt_to_equity_ratio", "Debt-to-Equity"),
        ("interest_coverage_ratio", "Interest Coverage"),
        ("dscr", "DSCR"),
    )
    labels = []
    values = []
    for field_name, label in ratio_fields:
        value = metrics.get(field_name)
        if value is not None:
            labels.append(label)
            values.append(value)
    if not values:
        return None

    figure = go.Figure(
        go.Bar(
            x=values,
            y=labels,
            orientation="h",
            text=[f"{value:.2f}" for value in values],
            textposition="outside",
            marker_color="#0F766E",
        )
    )
    figure.update_layout(
        title="Available Financial Ratio Overview",
        xaxis_title="Ratio value (percentages and multiples use separate units)",
        template="plotly_white",
        height=420,
    )
    return figure


def create_asset_liability_chart(record: dict) -> Optional[go.Figure]:
    """Create an asset/liability chart only for available balance-sheet values."""
    fields = (
        ("total_assets", "Total Assets"),
        ("total_liabilities", "Total Liabilities"),
        ("total_equity", "Total Equity"),
    )
    labels = []
    values = []
    for field_name, label in fields:
        value = record.get(field_name)
        if value is not None:
            labels.append(label)
            values.append(value)
    if not values:
        return None

    figure = go.Figure(
        go.Bar(
            x=labels,
            y=values,
            text=[f"{value:,.2f}" for value in values],
            textposition="outside",
            marker_color=["#2563EB", "#DC2626", "#7C3AED"][:len(values)],
        )
    )
    figure.update_layout(
        title="Assets, Liabilities, and Equity",
        yaxis_title="Amount",
        template="plotly_white",
        height=400,
    )
    return figure


def render_financial_analysis(
    database_path: Optional[str | Path] = None,
    selected_business_id: Optional[int] = None,
    selected_record_id: Optional[int] = None,
) -> None:
    """Render the Financial Analysis section in Streamlit."""
    db.initialize_database(database_path)
    st.title("Financial Analysis")
    st.caption(
        "Transparent financial-performance ratios based on saved business records."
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
    selected_label = st.selectbox(
        "Select a business",
        list(business_labels),
        index=business_index,
        key="financial_analysis_business",
    )
    business_id = business_labels[selected_label]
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
        key=f"financial_analysis_record_{business_id}",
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

    metrics = calculate_record_metrics(record)
    st.subheader("Financial performance")
    performance_metrics = (
        ("annual_revenue", "Annual Revenue", record.get("annual_revenue")),
        ("gross_profit", "Gross Profit", metrics["gross_profit"]),
        ("operating_profit", "Operating Profit (EBIT)", metrics["operating_profit"]),
        ("ebitda", "EBITDA", metrics["ebitda"]),
        ("net_profit", "Net Profit", metrics["net_profit"]),
    )
    performance_columns = st.columns(5)
    for column, (field_name, label, value) in zip(
        performance_columns,
        performance_metrics,
    ):
        with column:
            st.metric(label, format_metric_value(field_name, value))

    st.subheader("Financial ratios")
    ratio_metrics = (
        ("gross_profit_margin", "Gross Profit Margin", metrics["gross_profit_margin"]),
        ("operating_profit_margin", "Operating Profit Margin", metrics["operating_profit_margin"]),
        ("net_profit_margin", "Net Profit Margin", metrics["net_profit_margin"]),
        ("current_ratio", "Current Ratio", metrics["current_ratio"]),
        ("debt_to_equity_ratio", "Debt-to-Equity Ratio", metrics["debt_to_equity_ratio"]),
        ("interest_coverage_ratio", "Interest Coverage Ratio", metrics["interest_coverage_ratio"]),
        ("dscr", "DSCR", metrics["dscr"]),
        ("working_capital", "Working Capital", metrics["working_capital"]),
    )
    ratio_columns = st.columns(4)
    for index, (field_name, label, value) in enumerate(ratio_metrics):
        with ratio_columns[index % 4]:
            st.metric(label, format_metric_value(field_name, value))

    st.subheader("Metric explanations")
    for field_name, label, value in [
        *performance_metrics,
        *ratio_metrics,
    ]:
        what_measures, interpretation = METRIC_EXPLANATIONS[field_name]
        with st.expander(label):
            st.write(f"**Value:** {format_metric_value(field_name, value)}")
            st.write(f"**What it measures:** {what_measures}")
            st.write(f"**High or low value:** {interpretation}")

    st.subheader("Financial visualizations")
    revenue_chart = create_revenue_expenses_profit_chart(record, metrics)
    ratio_chart = create_ratio_overview_chart(metrics)
    asset_chart = create_asset_liability_chart(record)
    chart_columns = st.columns(2)
    if revenue_chart:
        chart_columns[0].plotly_chart(revenue_chart, width="stretch")
    else:
        chart_columns[0].info("Revenue, expense, and profit chart unavailable.")
    if ratio_chart:
        chart_columns[1].plotly_chart(ratio_chart, width="stretch")
    else:
        chart_columns[1].info("No ratios are available for the overview chart.")
    if asset_chart:
        st.plotly_chart(asset_chart, width="stretch")
    else:
        st.info("Asset versus liability chart unavailable: balance-sheet values are missing.")

    if len(records) > 1:
        st.subheader("Historical analysis")
        comparison = build_historical_comparison(records)
        st.dataframe(comparison, width="stretch", hide_index=True)

        st.markdown("**Metric direction**")
        trends = get_metric_trends(records)
        trend_rows = [
            {"Metric": metric_name, "Trend": trend}
            for metric_name, trend in trends.items()
        ]
        st.dataframe(trend_rows, width="stretch", hide_index=True)

        st.markdown("**Revenue trend**")
        revenue_history = comparison[
            ["Reporting period", "Annual Revenue"]
        ].dropna(subset=["Annual Revenue"])
        if not revenue_history.empty:
            figure = go.Figure(
                go.Scatter(
                    x=revenue_history["Reporting period"],
                    y=revenue_history["Annual Revenue"],
                    mode="lines+markers",
                    name="Annual Revenue",
                )
            )
            figure.update_layout(
                yaxis_title="Amount",
                template="plotly_white",
                height=400,
            )
            st.plotly_chart(figure, width="stretch")
        else:
            st.info("Revenue trend unavailable: revenue is missing.")

        st.markdown("**Net profit trend**")
        profit_history = comparison[
            ["Reporting period", "Net Profit"]
        ].dropna(subset=["Net Profit"])
        if not profit_history.empty:
            figure = go.Figure(
                go.Scatter(
                    x=profit_history["Reporting period"],
                    y=profit_history["Net Profit"],
                    mode="lines+markers",
                    name="Net Profit",
                    line={"color": "#10B981"},
                )
            )
            figure.update_layout(
                yaxis_title="Amount",
                template="plotly_white",
                height=400,
            )
            st.plotly_chart(figure, width="stretch")
        else:
            st.info("Net profit trend unavailable: required values are missing.")
