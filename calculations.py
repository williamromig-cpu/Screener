"""Financial calculation helpers."""

from __future__ import annotations


def net_working_capital(current_assets: float, current_liabilities: float) -> float:
    return float(current_assets or 0) - float(current_liabilities or 0)


def nwc_per_share(current_assets: float, current_liabilities: float, shares_outstanding: float) -> float:
    shares = float(shares_outstanding or 0)
    if shares <= 0:
        return 0.0
    return net_working_capital(current_assets, current_liabilities) / shares


def fcfe(
    cash_flow_from_operations: float,
    capital_expenditures: float,
    debt_issued: float = 0,
    debt_repaid: float = 0,
) -> float:
    """Free cash flow to equity: CFO - CapEx + net borrowing.

    SEC capex outflow concepts are usually reported as positive values, so this
    function subtracts capital_expenditures.
    """
    cfo = float(cash_flow_from_operations or 0)
    capex = abs(float(capital_expenditures or 0))
    issued = float(debt_issued or 0)
    repaid = abs(float(debt_repaid or 0))
    return cfo - capex + issued - repaid


def per_share(value: float, shares_outstanding: float) -> float:
    shares = float(shares_outstanding or 0)
    if shares <= 0:
        return 0.0
    return float(value or 0) / shares


def ratio(numerator: float, denominator: float) -> float:
    denom = float(denominator or 0)
    if denom <= 0:
        return 0.0
    return float(numerator or 0) / denom
