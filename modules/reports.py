"""In-memory professional PDF report generation for SME CreditLens."""

from io import BytesIO
from pathlib import Path
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing

import streamlit as st

from database import db
from modules.credit_assessment import assess_financial_readiness
from modules.financial_analysis import calculate_record_metrics
from modules.loan_simulator import calculate_affordability, calculate_loan_totals


PRIMARY_COLOR = colors.HexColor("#0F766E")
NAVY_COLOR = colors.HexColor("#17324D")
LIGHT_BLUE = colors.HexColor("#EAF2F8")
LIGHT_GREY = colors.HexColor("#F3F4F6")
BORDER_GREY = colors.HexColor("#CBD5E1")


def format_inr(amount: Optional[float]) -> str:
    """Format a value in INR while preserving unavailable values."""
    if amount is None:
        return "Unavailable"
    return f"INR {amount:,.2f}"


def format_percentage(value: Optional[float]) -> str:
    """Format a percentage while preserving unavailable values."""
    if value is None:
        return "Unavailable"
    return f"{value:.2f}%"


def format_multiple(value: Optional[float]) -> str:
    """Format a ratio while preserving unavailable values."""
    if value is None:
        return "Unavailable"
    return f"{value:.2f}x"


def _esc(value: object) -> str:
    from xml.sax.saxutils import escape

    return escape("" if value is None else str(value))


def _two_column_table(rows: list[tuple[str, str]], widths=(175, 315)) -> Table:
    """Create a readable key/value table."""
    table_rows = []
    for label, value in rows:
        table_rows.append(
            [
                Paragraph(f"<b>{_esc(label)}</b>", _report_styles()["Body"]),
                Paragraph(_esc(value), _report_styles()["Body"]),
            ]
        )
    table = Table(table_rows, colWidths=widths, repeatRows=0)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1F2937")),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _report_styles() -> dict:
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            textColor=NAVY_COLOR,
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            spaceAfter=10,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SectionHeading",
            parent=styles["Heading2"],
            textColor=PRIMARY_COLOR,
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            spaceBefore=10,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ReportBody",
            parent=styles["BodyText"],
            textColor=colors.HexColor("#263238"),
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="SmallNote",
            parent=styles["BodyText"],
            textColor=colors.HexColor("#52616B"),
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            spaceAfter=3,
        )
    )
    return {
        "Title": styles["ReportTitle"],
        "Heading": styles["SectionHeading"],
        "Body": styles["ReportBody"],
        "Small": styles["SmallNote"],
    }


def build_report_sections(
    business: dict,
    record: dict,
    loan_simulation: Optional[dict] = None,
) -> dict:
    """Build report-section values using existing analysis and assessment engines."""
    if not isinstance(business, dict):
        raise TypeError("Business must be a dictionary.")
    if not isinstance(record, dict):
        raise TypeError("Financial record must be a dictionary.")

    metrics = calculate_record_metrics(record)
    assessment = assess_financial_readiness(record)

    affordability = None
    loan_totals = None
    if loan_simulation:
        required_loan_keys = (
            "loan_amount",
            "annual_interest_rate",
            "loan_tenure_months",
        )
        missing_loan_keys = [
            key for key in required_loan_keys if key not in loan_simulation
        ]
        if missing_loan_keys:
            raise ValueError(
                "Loan simulation is missing: " + ", ".join(missing_loan_keys)
            )
        loan_totals = calculate_loan_totals(
            loan_simulation["loan_amount"],
            loan_simulation["annual_interest_rate"],
            loan_simulation["loan_tenure_months"],
            loan_simulation.get("processing_fee", 0.0),
        )
        affordability = calculate_affordability(
            record,
            loan_simulation["loan_amount"],
            loan_simulation["annual_interest_rate"],
            loan_simulation["loan_tenure_months"],
        )

    return {
        "business": business,
        "record": record,
        "metrics": metrics,
        "assessment": assessment,
        "loan_totals": loan_totals,
        "affordability": affordability,
    }


def _header_footer(canvas, document) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(BORDER_GREY)
    canvas.setLineWidth(0.5)
    canvas.line(document.leftMargin, height - 35, width - document.rightMargin, height - 35)
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(NAVY_COLOR)
    canvas.drawString(document.leftMargin, height - 25, "SME CreditLens")
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#52616B"))
    canvas.drawRightString(
        width - document.rightMargin,
        height - 25,
        "Financial Analysis Report",
    )
    canvas.line(document.leftMargin, 35, width - document.rightMargin, 35)
    canvas.drawString(document.leftMargin, 22, "Educational analytical report - not a credit approval")
    canvas.drawRightString(
        width - document.rightMargin,
        22,
        f"Page {document.page}",
    )
    canvas.restoreState()


def _create_revenue_chart(record: dict, metrics: dict) -> Optional[Drawing]:
    revenue = record.get("annual_revenue")
    gross_profit = metrics.get("gross_profit")
    expense_fields = (
        "cost_of_goods_sold",
        "operating_expenses",
        "depreciation_amortization",
        "interest_expense",
        "tax_expense",
    )
    expenses = [
        record.get(field)
        for field in expense_fields
        if record.get(field) is not None
    ]
    net_profit = metrics.get("net_profit")
    if revenue is None and gross_profit is None and net_profit is None and not expenses:
        return None

    labels = []
    values = []
    if revenue is not None:
        labels.append("Revenue")
        values.append(revenue)
    if expenses:
        labels.append("Expenses")
        values.append(sum(expenses))
    if gross_profit is not None:
        labels.append("Gross Profit")
        values.append(gross_profit)
    if net_profit is not None:
        labels.append("Net Profit")
        values.append(net_profit)

    drawing = Drawing(480, 220)
    chart = VerticalBarChart()
    chart.x = 45
    chart.y = 35
    chart.height = 150
    chart.width = 410
    chart.data = [values]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.angle = 25
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.labels.fontSize = 7
    chart.bars[0].fillColor = PRIMARY_COLOR
    chart.bars[0].strokeColor = PRIMARY_COLOR
    drawing.add(chart)
    return drawing


def _create_ratio_chart(metrics: dict) -> Optional[Drawing]:
    entries = (
        ("gross_profit_margin", "Gross Margin"),
        ("operating_profit_margin", "Operating Margin"),
        ("net_profit_margin", "Net Margin"),
        ("current_ratio", "Current Ratio"),
        ("debt_to_equity_ratio", "Debt/Equity"),
        ("interest_coverage_ratio", "Interest Cover"),
        ("dscr", "DSCR"),
    )
    labels = []
    values = []
    for field_name, label in entries:
        value = metrics.get(field_name)
        if value is not None:
            labels.append(label)
            values.append(value)
    if not values:
        return None

    drawing = Drawing(480, 260)
    chart = HorizontalBarChart()
    chart.x = 115
    chart.y = 35
    chart.height = 195
    chart.width = 330
    chart.data = [values]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.labels.fontSize = 7
    chart.bars[0].fillColor = colors.HexColor("#2563EB")
    chart.bars[0].strokeColor = colors.HexColor("#2563EB")
    drawing.add(chart)
    return drawing


def _create_loan_breakdown_chart(loan_totals: dict) -> Drawing:
    drawing = Drawing(480, 230)
    pie = Pie()
    pie.x = 150
    pie.y = 25
    pie.width = 180
    pie.height = 180
    pie.data = [
        loan_totals["loan_amount"],
        loan_totals["total_interest"],
        loan_totals.get("processing_fee", 0.0),
    ]
    pie.labels = ["Principal", "Interest", "Processing fee"]
    pie.slices.strokeWidth = 0.5
    pie.slices[0].fillColor = colors.HexColor("#2563EB")
    pie.slices[1].fillColor = colors.HexColor("#F59E0B")
    pie.slices[2].fillColor = colors.HexColor("#7C3AED")
    drawing.add(pie)
    return drawing


def generate_pdf_report(
    business: dict,
    record: dict,
    loan_simulation: Optional[dict] = None,
    generated_at=None,
) -> bytes:
    """Generate a professional PDF report entirely in memory."""
    section_data = build_report_sections(
        business,
        record,
        loan_simulation,
    )
    metrics = section_data["metrics"]
    assessment = section_data["assessment"]
    loan_totals = section_data["loan_totals"]
    affordability = section_data["affordability"]

    if generated_at is None:
        from datetime import datetime

        generated_at = datetime.now()

    buffer = BytesIO()
    styles = _report_styles()

    def on_page(canvas, document):
        _header_footer(canvas, document)

    frame = Frame(
        42,
        48,
        A4[0] - 84,
        A4[1] - 96,
        id="report_frame",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    document = BaseDocTemplate(
        buffer,
        pagesize=A4,
        pageCompression=0,
        pageTemplates=[
            PageTemplate(
                id="corporate",
                frames=[frame],
                onPage=on_page,
            )
        ],
        title=f"SME CreditLens Report - {_esc(business.get('business_name', 'Business'))}",
        author="SME CreditLens",
        subject="Financial analysis and loan readiness report",
    )

    story = []
    story.append(
        Paragraph("SME CreditLens - Financial Report", styles["Title"])
    )
    story.append(
        Paragraph(
            "An analytical SME financial-readiness report",
            styles["Small"],
        )
    )
    story.append(Spacer(1, 10))

    story.append(Paragraph("Business Information", styles["Heading"]))
    business_rows = [
        ("Business name", business.get("business_name", "Unavailable")),
        ("Industry", business.get("industry", "Unavailable")),
        (
            "Business description",
            business.get("business_description") or "Not provided",
        ),
        ("Reporting period", record.get("reporting_period", "Unavailable")),
        ("Report generation date", generated_at.strftime("%d %B %Y")),
    ]
    story.append(_two_column_table(business_rows))

    story.append(Paragraph("Financial Summary", styles["Heading"]))
    financial_summary = [
        ("Annual revenue", format_inr(record.get("annual_revenue"))),
        ("Gross profit", format_inr(metrics["gross_profit"])),
        ("Operating profit (EBIT)", format_inr(metrics["operating_profit"])),
        ("EBITDA", format_inr(metrics["ebitda"])),
        ("Net profit", format_inr(metrics["net_profit"])),
        ("Working capital", format_inr(metrics["working_capital"])),
    ]
    story.append(_two_column_table(financial_summary))

    story.append(Paragraph("Financial Ratio Analysis", styles["Heading"]))
    ratio_explanations = (
        (
            "Gross profit margin",
            format_percentage(metrics["gross_profit_margin"]),
            "Gross profit as a percentage of revenue.",
        ),
        (
            "Operating profit margin",
            format_percentage(metrics["operating_profit_margin"]),
            "Operating earnings as a percentage of revenue.",
        ),
        (
            "Net profit margin",
            format_percentage(metrics["net_profit_margin"]),
            "Profit after interest and tax as a percentage of revenue.",
        ),
        (
            "Current ratio",
            format_multiple(metrics["current_ratio"]),
            "Current assets divided by current liabilities.",
        ),
        (
            "Debt-to-equity ratio",
            format_multiple(metrics["debt_to_equity_ratio"]),
            "Total liabilities divided by total equity.",
        ),
        (
            "Interest coverage ratio",
            format_multiple(metrics["interest_coverage_ratio"]),
            "EBIT divided by interest expense.",
        ),
        (
            "DSCR",
            format_multiple(metrics["dscr"]),
            "EBITDA divided by interest and principal obligations.",
        ),
    )
    ratio_rows = [
        [
            Paragraph(f"<b>{_esc(label)}</b>", styles["Body"]),
            Paragraph(_esc(value), styles["Body"]),
            Paragraph(_esc(explanation), styles["Small"]),
        ]
        for label, value, explanation in ratio_explanations
    ]
    ratio_table = Table(
        ratio_rows,
        colWidths=[150, 85, 255],
        repeatRows=0,
    )
    ratio_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(ratio_table)

    story.append(Paragraph("Creditworthiness Assessment", styles["Heading"]))
    story.append(
        _two_column_table(
            [("Overall financial readiness", assessment["category"])],
        )
    )

    for heading, key in (
        ("Financial strengths", "strengths"),
        ("Financial weaknesses", "weaknesses"),
        ("Potential risk indicators", "risk_indicators"),
    ):
        story.append(Paragraph(heading, styles["Heading"]))
        findings = assessment[key]
        if not findings:
            story.append(
                Paragraph(
                    "No findings were identified from the available information.",
                    styles["Body"],
                )
            )
        else:
            for finding in findings:
                story.append(
                    Paragraph(
                        f"<b>{_esc(finding['title'])}:</b> "
                        f"{_esc(finding['explanation'])}",
                        styles["Body"],
                    )
                )

    story.append(Paragraph("Missing Financial Information", styles["Heading"]))
    if assessment["missing_information"]:
        story.append(
            Paragraph(
                ", ".join(
                    _esc(field)
                    for field in assessment["missing_information"]
                ),
                styles["Body"],
            )
        )
    else:
        story.append(
            Paragraph("No essential information fields are missing.", styles["Body"])
        )

    if assessment["data_quality"]:
        story.append(Paragraph("Data Quality Findings", styles["Heading"]))
        for finding in assessment["data_quality"]:
            story.append(
                Paragraph(
                    f"<b>{_esc(finding['title'])}:</b> "
                    f"{_esc(finding['explanation'])}",
                    styles["Body"],
                )
            )

    story.append(PageBreak())
    story.append(Paragraph("Financial Visualizations", styles["Heading"]))
    revenue_chart = _create_revenue_chart(record, metrics)
    if revenue_chart is not None:
        story.append(revenue_chart)
        story.append(
            Paragraph(
                "Revenue, expenses, gross profit and net profit are shown in reported "
                "currency units. Missing values are not treated as zero.",
                styles["Small"],
            )
        )
    else:
        story.append(
            Paragraph(
                "A revenue and profit visualization is unavailable because "
                "the required values are missing.",
                styles["Small"],
            )
        )

    ratio_chart = _create_ratio_chart(metrics)
    if ratio_chart is not None:
        story.append(Spacer(1, 8))
        story.append(ratio_chart)
        story.append(
            Paragraph(
                "Ratio units differ: margins are percentages and other ratios "
                "are multiples. The chart is informational and has no universal target.",
                styles["Small"],
            )
        )

    if loan_totals is not None:
        story.append(PageBreak())
        story.append(Paragraph("Loan Simulation", styles["Heading"]))
        loan_rows = [
            ("Loan amount", format_inr(loan_totals["loan_amount"])),
            (
                "Annual interest rate",
                f"{loan_totals['annual_interest_rate']:.2f}%",
            ),
            ("Tenure", f"{loan_totals['loan_tenure_months']} months"),
            ("Monthly EMI", format_inr(loan_totals["monthly_emi"])),
            ("Total repayment", format_inr(loan_totals["total_repayment"])),
            ("Total interest", format_inr(loan_totals["total_interest"])),
            (
                "Processing fee",
                format_inr(loan_totals.get("processing_fee", 0.0)),
            ),
        ]
        if affordability is not None:
            loan_rows.extend(
                [
                    (
                        "Estimated post-loan DSCR",
                        (
                            format_multiple(
                                affordability["estimated_post_loan_dscr"]
                            )
                            + " (approximation)"
                        ),
                    ),
                    ("Affordability status", affordability["status"]),
                ]
            )
        story.append(_two_column_table(loan_rows))
        if affordability is not None:
            story.append(
                Paragraph(
                    "The estimated DSCR uses EBITDA as an approximate cash-generating "
                    "indicator. EBITDA is not exact cash available for debt repayment "
                    "and does not account for working-capital changes or capital expenditure.",
                    styles["Small"],
                )
            )
        story.append(_create_loan_breakdown_chart(loan_totals))
    else:
        story.append(Paragraph("Loan Simulation", styles["Heading"]))
        story.append(
            Paragraph(
                "No loan simulation was performed for this report.",
                styles["Body"],
            )
        )

    story.append(PageBreak())
    story.append(Paragraph("Disclaimer", styles["Heading"]))
    disclaimer = (
        "This is an analytical and educational report based on user-provided "
        "financial information. It is not a bank credit approval or loan sanction. "
        "Assessment results depend on the accuracy and completeness of supplied data. "
        "Financial indicators, illustrative thresholds and DSCR approximations do "
        "not replace a detailed professional credit evaluation."
    )
    story.append(Paragraph(disclaimer, styles["Body"]))

    document.build(story)
    return buffer.getvalue()


def generate_report_for_selection(
    business_id: int,
    record_id: int,
    loan_simulation: Optional[dict] = None,
    database_path: Optional[str | Path] = None,
    generated_at=None,
) -> bytes:
    """Retrieve selected database records and generate a PDF report."""
    business = db.get_business(business_id, database_path=database_path)
    record = db.get_financial_record(record_id, database_path=database_path)
    if business is None:
        raise db.DatabaseValidationError("The selected business does not exist.")
    if record is None:
        raise db.DatabaseValidationError("The selected financial record does not exist.")
    if record["business_id"] != business_id:
        raise db.DatabaseValidationError(
            "The financial record does not belong to the selected business."
        )
    return generate_pdf_report(
        business,
        record,
        loan_simulation=loan_simulation,
        generated_at=generated_at,
    )


def render_reports(
    database_path: Optional[str | Path] = None,
    selected_business_id: Optional[int] = None,
    selected_record_id: Optional[int] = None,
) -> None:
    """Render PDF report selection and download through Streamlit."""
    db.initialize_database(database_path)
    st.title("Financial Reports")
    st.caption("Generate a downloadable PDF for a saved business and reporting period.")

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
        key="report_business",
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
        key="report_record",
    )
    record_id = record_labels[selected_record_label]
    st.session_state["selected_record_id"] = record_id

    include_loan = st.checkbox(
        "Include a loan simulation",
        value=False,
    )
    loan_simulation = None
    if include_loan:
        loan_columns = st.columns(4)
        with loan_columns[0]:
            loan_amount = st.number_input(
                "Loan amount (INR)",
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
                "Tenure (months)",
                min_value=1,
                value=36,
                step=1,
            )
        with loan_columns[3]:
            processing_fee = st.number_input(
                "Processing fee (INR)",
                min_value=0.0,
                value=0.0,
                step=1000.0,
                format="%.2f",
            )
        loan_simulation = {
            "loan_amount": loan_amount,
            "annual_interest_rate": annual_rate,
            "loan_tenure_months": tenure,
            "processing_fee": processing_fee,
        }

    if st.button("Generate PDF report", type="primary"):
        try:
            pdf_bytes = generate_report_for_selection(
                business_id,
                record_id,
                loan_simulation=loan_simulation,
                database_path=database_path,
            )
            business_name = db.get_business(
                business_id,
                database_path=database_path,
            )["business_name"]
            safe_name = "".join(
                character
                if character.isalnum() or character in ("-", "_")
                else "_"
                for character in business_name
            )
            st.session_state["generated_report_pdf"] = pdf_bytes
            st.session_state["generated_report_filename"] = (
                f"SME_CreditLens_{safe_name}.pdf"
            )
            st.session_state["generated_report_selection"] = (
                business_id,
                record_id,
            )
            st.success("PDF report generated successfully.")
        except (ValueError, db.DatabaseValidationError) as error:
            st.error(str(error))
        except Exception as error:
            st.error(f"Unable to generate report: {error}")

    selection = st.session_state.get("generated_report_selection")
    if selection == (business_id, record_id):
        st.download_button(
            "Download PDF report",
            data=st.session_state["generated_report_pdf"],
            file_name=st.session_state["generated_report_filename"],
            mime="application/pdf",
            key=f"download_pdf_{business_id}_{record_id}",
        )
