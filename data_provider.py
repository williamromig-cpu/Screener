"""Build research datasets by combining SEC EDGAR and price data."""

from __future__ import annotations

import pandas as pd

from modules.calculations import fcfe, net_working_capital, nwc_per_share, per_share
from modules.prices import add_filing_date_prices, add_price_on_or_before_date
from modules.sec_edgar import (
    first_available_fact_history,
    get_cik_from_ticker,
    get_company_facts,
    get_fact_history,
    get_shares_history,
)


def _latest_by_period(df: pd.DataFrame, value_col: str) -> pd.DataFrame:
    if df.empty:
        return df
    sort_cols = ["end", "filed"]
    df = df.sort_values(sort_cols, ascending=[False, False]).copy()
    return df.drop_duplicates(subset=["end", "form"], keep="first").rename(columns={"val": value_col})


def build_nwc_history(ticker: str) -> dict:
    ticker = ticker.upper().strip()
    cik, company_name = get_cik_from_ticker(ticker)
    facts = get_company_facts(cik)

    assets = get_fact_history(facts, "AssetsCurrent")
    liabilities = get_fact_history(facts, "LiabilitiesCurrent")
    shares = get_shares_history(facts)

    if assets.empty:
        raise ValueError("No SEC AssetsCurrent data found.")
    if liabilities.empty:
        raise ValueError("No SEC LiabilitiesCurrent data found.")
    if shares.empty:
        raise ValueError("No SEC shares outstanding data found.")

    assets = _latest_by_period(assets, "current_assets").rename(
        columns={"form": "assets_form", "filed": "assets_filed", "accn": "assets_accn"}
    )
    liabilities = _latest_by_period(liabilities, "current_liabilities").rename(
        columns={"form": "liabilities_form", "filed": "liabilities_filed", "accn": "liabilities_accn"}
    )
    shares = shares.rename(
        columns={"form": "shares_form", "filed": "shares_filed", "accn": "shares_accn"}
    )

    history = pd.merge(assets, liabilities, on="end", how="inner", suffixes=("_assets", "_liabilities"))
    if history.empty:
        raise ValueError("Could not match current assets and current liabilities by period.")

    history = pd.merge_asof(
        history.sort_values("end"),
        shares.sort_values("end"),
        on="end",
        direction="nearest",
        tolerance=pd.Timedelta(days=45),
    )

    history = history.dropna(subset=["shares_outstanding"]).copy()
    if history.empty:
        raise ValueError("Could not match shares outstanding to filing periods.")

    history["net_working_capital"] = history.apply(
        lambda row: net_working_capital(row["current_assets"], row["current_liabilities"]),
        axis=1,
    )
    history["nwc_per_share"] = history.apply(
        lambda row: nwc_per_share(row["current_assets"], row["current_liabilities"], row["shares_outstanding"]),
        axis=1,
    )

    history = add_filing_date_prices(ticker, history)
    history = history.sort_values("end", ascending=False)

    return {"ticker": ticker, "company_name": company_name, "cik": cik, "history": history}


def build_fcfe_history(ticker: str) -> dict:
    ticker = ticker.upper().strip()
    cik, company_name = get_cik_from_ticker(ticker)
    facts = get_company_facts(cik)

    cfo = first_available_fact_history(
        facts,
        [
            ("us-gaap", "NetCashProvidedByUsedInOperatingActivities", "USD"),
            ("us-gaap", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations", "USD"),
        ],
    )
    capex = first_available_fact_history(
        facts,
        [
            ("us-gaap", "PaymentsToAcquirePropertyPlantAndEquipment", "USD"),
            ("us-gaap", "PaymentsToAcquireProductiveAssets", "USD"),
            ("us-gaap", "CapitalExpendituresIncurredButNotYetPaid", "USD"),
        ],
    )
    debt_issued = first_available_fact_history(
        facts,
        [
            ("us-gaap", "ProceedsFromIssuanceOfDebt", "USD"),
            ("us-gaap", "ProceedsFromBorrowings", "USD"),
            ("us-gaap", "ProceedsFromLongTermDebt", "USD"),
        ],
    )
    debt_repaid = first_available_fact_history(
        facts,
        [
            ("us-gaap", "RepaymentsOfDebt", "USD"),
            ("us-gaap", "RepaymentsOfBorrowings", "USD"),
            ("us-gaap", "RepaymentsOfLongTermDebt", "USD"),
        ],
    )
    shares = get_shares_history(facts)

    if cfo.empty:
        raise ValueError("No SEC operating cash flow data found.")
    if capex.empty:
        raise ValueError("No SEC capital expenditure data found.")
    if shares.empty:
        raise ValueError("No SEC shares outstanding data found.")

    cfo = _latest_by_period(cfo, "cash_flow_from_operations").rename(
        columns={"form": "cfo_form", "filed": "cfo_filed", "accn": "cfo_accn", "concept": "cfo_concept"}
    )
    capex = _latest_by_period(capex, "capital_expenditures").rename(
        columns={"form": "capex_form", "filed": "capex_filed", "accn": "capex_accn", "concept": "capex_concept"}
    )

    history = pd.merge(cfo, capex, on="end", how="inner", suffixes=("_cfo", "_capex"))
    if history.empty:
        raise ValueError("Could not match operating cash flow and capex by period.")

    if debt_issued.empty:
        history["debt_issued"] = 0.0
        history["debt_issued_concept"] = "Not reported / assumed 0"
    else:
        debt_issued = _latest_by_period(debt_issued, "debt_issued").rename(columns={"concept": "debt_issued_concept"})
        history = pd.merge(history, debt_issued[["end", "debt_issued", "debt_issued_concept"]], on="end", how="left")
        history["debt_issued"] = history["debt_issued"].fillna(0.0)
        history["debt_issued_concept"] = history["debt_issued_concept"].fillna("Not reported / assumed 0")

    if debt_repaid.empty:
        history["debt_repaid"] = 0.0
        history["debt_repaid_concept"] = "Not reported / assumed 0"
    else:
        debt_repaid = _latest_by_period(debt_repaid, "debt_repaid").rename(columns={"concept": "debt_repaid_concept"})
        history = pd.merge(history, debt_repaid[["end", "debt_repaid", "debt_repaid_concept"]], on="end", how="left")
        history["debt_repaid"] = history["debt_repaid"].fillna(0.0)
        history["debt_repaid_concept"] = history["debt_repaid_concept"].fillna("Not reported / assumed 0")

    history = pd.merge_asof(
        history.sort_values("end"),
        shares.sort_values("end"),
        on="end",
        direction="nearest",
        tolerance=pd.Timedelta(days=45),
    )
    history = history.dropna(subset=["shares_outstanding"]).copy()
    if history.empty:
        raise ValueError("Could not match shares outstanding to FCFE periods.")

    history["fcfe"] = history.apply(
        lambda row: fcfe(
            row["cash_flow_from_operations"],
            row["capital_expenditures"],
            row["debt_issued"],
            row["debt_repaid"],
        ),
        axis=1,
    )
    history["fcfe_per_share"] = history.apply(
        lambda row: per_share(row["fcfe"], row["shares_outstanding"]),
        axis=1,
    )

    history = add_price_on_or_before_date(
        ticker,
        history,
        date_col="cfo_filed",
        output_price_col="filing_price",
        output_date_col="price_date",
    )
    history["fcfe_yield_at_filing_price"] = history["fcfe_per_share"] / history["filing_price"]
    history = history.sort_values("end", ascending=False)

    return {"ticker": ticker, "company_name": company_name, "cik": cik, "history": history}
