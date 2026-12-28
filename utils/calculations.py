"""Transparent financial calculation helpers for SME CreditLens.

Assumptions:
- Monetary amounts are supplied as non-negative numeric values.
- Missing values are not assumed to be zero.
- A missing or zero denominator makes a ratio unavailable (``None``).
- Zero numerators with a valid, non-zero denominator produce a ratio of ``0``.
- Percentages are returned as percentage values (for example, 12.5 means 12.5%).

This module uses no machine learning or arbitrary credit scoring.
"""

from numbers import Real
from typing import Any, Mapping, Optional


FINANCIAL_INPUT_NAMES = (
    "annual_revenue",
    "cost_of_goods_sold",
    "operating_expenses",
    "depreciation_and_amortization",
    "interest_expense",
    "tax_expense",
    "current_assets",
    "current_liabilities",
    "total_assets",
    "total_liabilities",
    "total_equity",
    "annual_debt_principal_repayments",
)


def _clean_number(value: Any, field_name: str) -> tuple[Optional[float], Optional[str]]:
    """Return a finite float or a validation error for one financial input."""
    if value is None:
        return None, f"Missing required input: {field_name}"
    if isinstance(value, bool) or not isinstance(value, Real):
        return None, f"Invalid input for {field_name}: expected a number"

    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        return None, f"Invalid input for {field_name}: expected a finite number"
    if number < 0:
        return None, f"Invalid input for {field_name}: values cannot be negative"
    return number, None


def _available_ratio(numerator: Optional[float], denominator: Optional[float]) -> Optional[float]:
    """Calculate a ratio only when both values exist and the denominator is non-zero."""
    if numerator is None or denominator is None or denominator == 0:
        return None
    return numerator / denominator


def calculate_gross_profit(revenue: Optional[float], cogs: Optional[float]) -> Optional[float]:
    """Calculate gross profit as revenue minus cost of goods sold."""
    if revenue is None or cogs is None:
        return None
    return revenue - cogs


def calculate_operating_profit(
    gross_profit: Optional[float],
    operating_expenses: Optional[float],
    depreciation_and_amortization: Optional[float],
) -> Optional[float]:
    """Calculate EBIT, also called operating profit."""
    if (
        gross_profit is None
        or operating_expenses is None
        or depreciation_and_amortization is None
    ):
        return None
    return gross_profit - operating_expenses - depreciation_and_amortization


def calculate_ebitda(
    operating_profit: Optional[float],
    depreciation_and_amortization: Optional[float],
) -> Optional[float]:
    """Calculate EBITDA as EBIT plus depreciation and amortization."""
    if operating_profit is None or depreciation_and_amortization is None:
        return None
    return operating_profit + depreciation_and_amortization


def calculate_net_profit(
    operating_profit: Optional[float],
    interest_expense: Optional[float],
    tax_expense: Optional[float],
) -> Optional[float]:
    """Calculate net profit as EBIT minus interest and tax expense."""
    if operating_profit is None or interest_expense is None or tax_expense is None:
        return None
    return operating_profit - interest_expense - tax_expense


def calculate_financial_metrics(
    financial_inputs: Mapping[str, Any],
) -> dict[str, Optional[float] | list[str]]:
    """Validate inputs and calculate the SME financial metrics.

    Args:
        financial_inputs: Mapping containing the financial input names in
            ``FINANCIAL_INPUT_NAMES``.

    Returns:
        A dictionary of financial results and an ``errors`` list. Calculated
        values are ``None`` when a required input or denominator is unavailable;
        genuine zero values remain ``0`` or ``0.0``.
    """
    if not isinstance(financial_inputs, Mapping):
        return {
            "gross_profit": None,
            "operating_profit": None,
            "ebit": None,
            "ebitda": None,
            "net_profit": None,
            "gross_profit_margin": None,
            "operating_profit_margin": None,
            "net_profit_margin": None,
            "current_ratio": None,
            "working_capital": None,
            "debt_to_equity_ratio": None,
            "interest_coverage_ratio": None,
            "dscr": None,
            "errors": ["Invalid input: expected a mapping of financial values"],
        }

    cleaned: dict[str, Optional[float]] = {}
    errors: list[str] = []

    for field_name in FINANCIAL_INPUT_NAMES:
        value, error = _clean_number(financial_inputs.get(field_name), field_name)
        cleaned[field_name] = value
        if error:
            errors.append(error)

    annual_revenue = cleaned["annual_revenue"]
    cogs = cleaned["cost_of_goods_sold"]
    operating_expenses = cleaned["operating_expenses"]
    depreciation = cleaned["depreciation_and_amortization"]
    interest_expense = cleaned["interest_expense"]
    tax_expense = cleaned["tax_expense"]
    current_assets = cleaned["current_assets"]
    current_liabilities = cleaned["current_liabilities"]
    total_liabilities = cleaned["total_liabilities"]
    total_equity = cleaned["total_equity"]
    annual_debt_repayments = cleaned["annual_debt_principal_repayments"]

    gross_profit = calculate_gross_profit(annual_revenue, cogs)
    operating_profit = calculate_operating_profit(
        gross_profit,
        operating_expenses,
        depreciation,
    )
    ebitda = calculate_ebitda(operating_profit, depreciation)
    net_profit = calculate_net_profit(
        operating_profit,
        interest_expense,
        tax_expense,
    )

    gross_profit_margin = _available_ratio(gross_profit, annual_revenue)
    if gross_profit_margin is not None:
        gross_profit_margin *= 100

    operating_profit_margin = _available_ratio(operating_profit, annual_revenue)
    if operating_profit_margin is not None:
        operating_profit_margin *= 100

    net_profit_margin = _available_ratio(net_profit, annual_revenue)
    if net_profit_margin is not None:
        net_profit_margin *= 100

    current_ratio = _available_ratio(current_assets, current_liabilities)

    working_capital = None
    if current_assets is not None and current_liabilities is not None:
        working_capital = current_assets - current_liabilities

    debt_to_equity_ratio = _available_ratio(total_liabilities, total_equity)
    interest_coverage_ratio = _available_ratio(operating_profit, interest_expense)

    debt_service_obligation = None
    if interest_expense is not None and annual_debt_repayments is not None:
        debt_service_obligation = interest_expense + annual_debt_repayments
    dscr = _available_ratio(ebitda, debt_service_obligation)

    return {
        "gross_profit": gross_profit,
        "operating_profit": operating_profit,
        "ebit": operating_profit,
        "ebitda": ebitda,
        "net_profit": net_profit,
        "gross_profit_margin": gross_profit_margin,
        "operating_profit_margin": operating_profit_margin,
        "net_profit_margin": net_profit_margin,
        "current_ratio": current_ratio,
        "working_capital": working_capital,
        "debt_to_equity_ratio": debt_to_equity_ratio,
        "interest_coverage_ratio": interest_coverage_ratio,
        "dscr": dscr,
        "errors": errors,
    }


def calculate_financials(
    financial_inputs: Mapping[str, Any],
) -> dict[str, Optional[float] | list[str]]:
    """Compatibility-friendly name for the complete financial calculation engine."""
    return calculate_financial_metrics(financial_inputs)
