# SME CreditLens – SME Creditworthiness & Loan Readiness Analyzer

**SME CreditLens** is a Python-based financial analysis application designed to help small and medium-sized enterprises understand their financial health, evaluate creditworthiness indicators, and explore loan repayment feasibility.

The application brings together financial statement analysis, transparent rule-based credit assessment, loan simulation, historical performance tracking, and PDF reporting in one integrated platform.

Rather than treating creditworthiness as a black-box score, SME CreditLens presents the financial indicators behind its assessments, helping users understand the strengths, weaknesses, and potential risks in a business's financial position.

## Key Features

### 1. Business Profile Management
- Create and manage business profiles.
- Record financial information across reporting periods.
- Edit and delete business and financial records.
- Maintain historical financial data using SQLite.

### 2. Financial Analysis
- Calculate key financial metrics and ratios.
- Analyze revenue, expenses, profitability, and liquidity.
- Evaluate working capital and debt levels.
- Visualize financial performance through interactive charts.
- Compare financial performance across reporting periods.

### 3. Explainable Creditworthiness Assessment
- Evaluate liquidity, profitability, leverage, and debt-servicing indicators.
- Identify financial strengths and potential risk factors.
- Highlight missing or inconsistent financial information.
- Generate transparent, rule-based assessment categories.
- Perform what-if analysis without modifying saved financial records.

### 4. Loan Repayment Simulator
- Calculate Equated Monthly Installments (EMI).
- Estimate total interest and repayment costs.
- Account for processing fees.
- Compare multiple loan scenarios.
- Generate amortization schedules.
- Estimate post-loan debt service coverage using an explicitly labelled EBITDA-based approximation.

### 5. Financial Reporting
- Generate downloadable PDF reports.
- Include financial summaries, ratios, and assessment findings.
- Incorporate loan simulation results where available.
- Present financial information in a structured report.

### 6. Integrated Dashboard
- View business financial summaries.
- Track revenue and net-profit trends.
- Navigate between all application modules.
- Access recent activity and historical financial information.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application logic |
| Streamlit | Interactive user interface |
| SQLite | Persistent data storage |
| Pandas | Financial data handling |
| NumPy | Numerical calculations |
| Plotly | Interactive visualizations |
| ReportLab | PDF report generation |
| Pytest | Automated testing |

## Financial Metrics

The application calculates several financial indicators, including:

- Gross Profit and Gross Profit Margin
- EBITDA and EBIT
- Net Profit and Net Profit Margin
- Current Ratio
- Working Capital
- Debt-to-Equity Ratio
- Interest Coverage Ratio
- Debt Service Coverage Ratio (DSCR) approximation

The calculations are designed to handle missing values and zero denominators without silently treating unavailable financial information as zero.

## Project Structure

```text
SME-CreditLens/
│
├── app.py
│
├── database/
│   └── db.py
│
├── modules/
│   ├── business_profile.py
│   ├── financial_analysis.py
│   ├── credit_assessment.py
│   ├── loan_simulator.py
│   └── reports.py
│
├── utils/
│   └── calculations.py
│
├── tests/
│   ├── test_calculations.py
│   ├── test_database.py
│   ├── test_business_profile.py
│   ├── test_financial_analysis.py
│   ├── test_credit_assessment.py
│   ├── test_loan_simulator.py
│   ├── test_reports.py
│   └── integration tests
│
├── data/
│   └── sample_businesses.csv
│
├── requirements.txt
└── README.md
```

## Installation and Setup

### Prerequisites
- Python 3.10 or later
- pip

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/SME-CreditLens.git
cd SME-CreditLens
```

### 2. Create a virtual environment

**Windows:**

```powershell
py -m venv .venv
.venv\Scripts\activate
```

**macOS/Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Run the application

```bash
streamlit run app.py
```

The application will open in your browser, usually at:

```text
http://localhost:8501
```

## Testing

The project includes unit tests for individual modules and integration tests for the application workflow.

Run the complete test suite using:

```bash
python -m pytest -v
```

**Latest verification:** 71 automated tests passed, including 66 existing tests and 5 integration tests. The end-to-end workflow was also manually tested.

## Important Notes and Limitations

- Creditworthiness assessments use transparent, rule-based indicators rather than a trained machine learning model.
- Assessment thresholds are illustrative and are not universal lending standards.
- The application is an educational financial analysis and loan-readiness tool, not a bank-approved credit scoring or loan underwriting system.
- DSCR calculations use an EBITDA-based approximation and should not be interpreted as actual cash flow available for debt servicing.
- Demonstration data is synthetic and should not be interpreted as real business financial information.

## Future Scope

- Incorporate suitable, reliable labelled SME financial datasets for optional predictive credit-risk analysis.
- Expand financial trend analysis and benchmarking.
- Improve report customization and financial insights.

