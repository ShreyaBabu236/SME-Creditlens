"""Main Streamlit entry point for SME CreditLens."""

from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database import db
from modules.business_profile import render_business_profile
from modules.financial_analysis import (
    calculate_record_metrics,
    render_financial_analysis,
)
from modules.credit_assessment import render_credit_assessment
from modules.loan_simulator import render_loan_simulator
from modules.reports import render_reports


PROJECT_ROOT = Path(__file__).resolve().parent

NAVIGATION_ITEMS = (
    "Dashboard",
    "Business Profile",
    "Financial Analysis",
    "Credit Assessment",
    "Loan Simulator",
    "Financial Reports",
)


def format_inr(amount: Optional[float]) -> str:
    """Format an actual financial value in INR."""
    if amount is None:
        return "Unavailable"
    return f"₹{amount:,.2f}"


def load_dashboard_metrics(database_path: Optional[str | Path] = None) -> dict:
    """Load actual dashboard metrics from SQLite without inventing sample data."""
    businesses = db.get_all_businesses(database_path=database_path)
    records_by_business = {}
    all_records = []

    for business in businesses:
        records = db.get_financial_records(
            business["business_id"],
            database_path=database_path,
        )
        records_by_business[business["business_id"]] = records
        for record in records:
            all_records.append(
                {
                    **record,
                    "business_name": business["business_name"],
                    "industry": business["industry"],
                }
            )

    businesses_with_records = sum(
        1 for records in records_by_business.values() if records
    )
    latest_revenue = None
    latest_net_profit = None
    latest_record_label = None

    if all_records:
        latest_record = max(
            all_records,
            key=lambda item: (
                str(item.get("created_at", "")),
                int(item.get("record_id", 0)),
            ),
        )
        latest_revenue = latest_record.get("annual_revenue")
        metrics = calculate_record_metrics(latest_record)
        latest_net_profit = metrics["net_profit"]
        latest_record_label = (
            f"{latest_record['business_name']} - "
            f"{latest_record['reporting_period']}"
        )

    history_rows = []
    for record in all_records:
        metrics = calculate_record_metrics(record)
        if (
            record.get("annual_revenue") is not None
            or metrics["net_profit"] is not None
        ):
            history_rows.append(
                {
                    "Business": record["business_name"],
                    "Reporting period": record["reporting_period"],
                    "Created at": record.get("created_at"),
                    "Annual Revenue": record.get("annual_revenue"),
                    "Net Profit": metrics["net_profit"],
                }
            )

    return {
        "businesses": businesses,
        "records_by_business": records_by_business,
        "all_records": all_records,
        "business_count": len(businesses),
        "financial_record_count": len(all_records),
        "businesses_with_records": businesses_with_records,
        "latest_revenue": latest_revenue,
        "latest_net_profit": latest_net_profit,
        "latest_record_label": latest_record_label,
        "history": pd.DataFrame(history_rows),
    }


def apply_application_styles() -> None:
    """Apply conservative fintech-style Streamlit CSS."""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 1200px;
        }
        [data-testid="stMetric"] {
            background: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 16px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        [data-testid="stMetricLabel"] {
            color: #52616B;
            font-weight: 600;
        }
        [data-testid="stMetricValue"] {
            color: #17324D;
        }
        section[data-testid="stSidebar"] {
            background: #F8FAFC;
            border-right: 1px solid #E2E8F0;
        }
        .app-description {
            color: #52616B;
            margin-bottom: 1rem;
        }
        .context-card {
            background: #EFF7F6;
            border: 1px solid #CDE5E1;
            border-radius: 8px;
            padding: 10px 12px;
            color: #17324D;
            margin-bottom: 12px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def open_business_profile_navigation() -> None:
    """Set navigation before the sidebar radio is instantiated."""
    st.session_state["navigation"] = "Business Profile"


def render_sidebar_context(database_path: Optional[str | Path] = None) -> None:
    """Maintain shared business and reporting-period selection."""
    st.sidebar.markdown("### SME CreditLens")
    st.sidebar.caption("SME creditworthiness and loan readiness")

    businesses = db.get_all_businesses(database_path=database_path)
    if not businesses:
        st.session_state["selected_business_id"] = None
        st.session_state["selected_record_id"] = None
        st.sidebar.info("No businesses registered.")
        return

    business_labels = {
        f"{business['business_name']} ({business['business_id']})":
        business["business_id"]
        for business in businesses
    }
    selected_business_ids = list(business_labels.values())
    current_business_id = st.session_state.get("selected_business_id")
    if current_business_id not in selected_business_ids:
        current_business_id = selected_business_ids[0]

    selected_business_label = st.sidebar.selectbox(
        "Business context",
        list(business_labels),
        index=list(business_labels.values()).index(current_business_id),
        key="sidebar_business_context",
    )
    selected_business_id = business_labels[selected_business_label]
    st.session_state["selected_business_id"] = selected_business_id

    records = db.get_financial_records(
        selected_business_id,
        database_path=database_path,
    )
    if not records:
        st.session_state["selected_record_id"] = None
        st.sidebar.warning("Selected business has no financial records.")
        st.sidebar.markdown(
            '<div class="context-card">Add a financial record in Business Profile.</div>',
            unsafe_allow_html=True,
        )
        return

    record_labels = {
        f"{record['reporting_period']} (record ID {record['record_id']})":
        record["record_id"]
        for record in records
    }
    record_ids = list(record_labels.values())
    current_record_id = st.session_state.get("selected_record_id")
    if current_record_id not in record_ids:
        current_record_id = record_ids[0]

    selected_record_label = st.sidebar.selectbox(
        "Reporting period",
        list(record_labels),
        index=list(record_labels.values()).index(current_record_id),
        key="sidebar_record_context",
    )
    selected_record_id = record_labels[selected_record_label]
    st.session_state["selected_record_id"] = selected_record_id
    st.sidebar.markdown(
        '<div class="context-card">Business and reporting period selected</div>',
        unsafe_allow_html=True,
    )


def render_dashboard(database_path: Optional[str | Path] = None) -> None:
    """Render the application dashboard using actual SQLite data."""
    st.title("Dashboard")
    st.markdown(
        '<p class="app-description">'
        "Overview of registered businesses and available financial records."
        "</p>",
        unsafe_allow_html=True,
    )

    dashboard = load_dashboard_metrics(database_path)

    metric_columns = st.columns(4)
    metric_columns[0].metric(
        "Registered businesses",
        f"{dashboard['business_count']}",
    )
    metric_columns[1].metric(
        "Financial records",
        f"{dashboard['financial_record_count']}",
    )
    metric_columns[2].metric(
        "Businesses with records",
        f"{dashboard['businesses_with_records']}",
    )
    metric_columns[3].metric(
        "Latest revenue",
        format_inr(dashboard["latest_revenue"]),
        help=dashboard["latest_record_label"],
    )

    if not dashboard["businesses"]:
        st.info(
            "No businesses are registered yet. "
            "Create a business profile to begin financial analysis."
        )
        if st.button(
            "Open Business Profile",
            type="primary",
            on_click=open_business_profile_navigation,
        ):
            pass
        return

    if dashboard["latest_net_profit"] is not None:
        st.metric(
            "Latest net profit",
            format_inr(dashboard["latest_net_profit"]),
            help=dashboard["latest_record_label"],
        )

    history = dashboard["history"]
    if not history.empty:
        st.subheader("Revenue and profit overview")
        chart_columns = st.columns(2)

        revenue_history = history.dropna(subset=["Annual Revenue"])
        if not revenue_history.empty:
            revenue_chart = go.Figure()
            for business_name in revenue_history["Business"].unique():
                business_history = revenue_history[
                    revenue_history["Business"] == business_name
                ].sort_values("Reporting period")
                revenue_chart.add_trace(
                    go.Scatter(
                        x=business_history["Reporting period"],
                        y=business_history["Annual Revenue"],
                        mode="lines+markers",
                        name=business_name,
                    )
                )
            revenue_chart.update_layout(
                title="Revenue by reporting period",
                yaxis_title="INR",
                template="plotly_white",
                height=380,
            )
            chart_columns[0].plotly_chart(
                revenue_chart,
                width="stretch",
            )
        else:
            chart_columns[0].info("Revenue history is unavailable.")

        profit_history = history.dropna(subset=["Net Profit"])
        if not profit_history.empty:
            profit_chart = go.Figure()
            for business_name in profit_history["Business"].unique():
                business_profit = profit_history[
                    profit_history["Business"] == business_name
                ].sort_values("Reporting period")
                profit_chart.add_trace(
                    go.Scatter(
                        x=business_profit["Reporting period"],
                        y=business_profit["Net Profit"],
                        mode="lines+markers",
                        name=business_name,
                    )
                )
            profit_chart.update_layout(
                title="Net profit by reporting period",
                yaxis_title="INR",
                template="plotly_white",
                height=380,
            )
            chart_columns[1].plotly_chart(
                profit_chart,
                width="stretch",
            )
        else:
            chart_columns[1].info("Net profit history is unavailable.")

    st.subheader("Recent business activity")
    all_records = dashboard["all_records"]
    if not all_records:
        st.info("No financial records have been saved.")
    else:
        recent_records = sorted(
            all_records,
            key=lambda item: (
                str(item.get("created_at", "")),
                int(item.get("record_id", 0)),
            ),
            reverse=True,
        )[:10]
        activity_rows = []
        for record in recent_records:
            metrics = calculate_record_metrics(record)
            activity_rows.append(
                {
                    "Business": record["business_name"],
                    "Industry": record["industry"],
                    "Reporting period": record["reporting_period"],
                    "Annual revenue": (
                        format_inr(record.get("annual_revenue"))
                    ),
                    "Net profit": format_inr(metrics["net_profit"]),
                    "Created at": record.get("created_at"),
                }
            )
        st.dataframe(
            activity_rows,
            width="stretch",
            hide_index=True,
        )


def main() -> None:
    """Configure and run the Streamlit application."""
    st.set_page_config(
        page_title="SME CreditLens",
        page_icon="₹",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_application_styles()
    db.initialize_database()

    st.sidebar.title("Navigation")
    render_sidebar_context()

    current_navigation = st.session_state.get("navigation", "Dashboard")
    if current_navigation not in NAVIGATION_ITEMS:
        current_navigation = "Dashboard"

    navigation = st.sidebar.radio(
        "Go to",
        NAVIGATION_ITEMS,
        index=NAVIGATION_ITEMS.index(current_navigation),
        key="navigation",
    )

    selected_business_id = st.session_state.get("selected_business_id")
    selected_record_id = st.session_state.get("selected_record_id")

    if navigation == "Dashboard":
        render_dashboard()
    elif navigation == "Business Profile":
        render_business_profile()
    elif navigation == "Financial Analysis":
        render_financial_analysis(
            selected_business_id=selected_business_id,
            selected_record_id=selected_record_id,
        )
    elif navigation == "Credit Assessment":
        render_credit_assessment(
            selected_business_id=selected_business_id,
            selected_record_id=selected_record_id,
        )
    elif navigation == "Loan Simulator":
        render_loan_simulator(
            selected_business_id=selected_business_id,
            selected_record_id=selected_record_id,
        )
    elif navigation == "Financial Reports":
        render_reports(
            selected_business_id=selected_business_id,
            selected_record_id=selected_record_id,
        )


if __name__ == "__main__":
    main()
