"""SEC EDGAR data access helpers."""

from __future__ import annotations

import pandas as pd
import requests

HEADERS = {
    "User-Agent": "StraitSoundResearch/1.0 williamromig@example.com"
}


def get_ticker_cik_map() -> pd.DataFrame:
    url = "https://www.sec.gov/files/company_tickers.json"
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    records = []
    for item in response.json().values():
        records.append(
            {
                "ticker": item["ticker"].upper(),
                "company_name": item["title"],
                "cik": str(item["cik_str"]).zfill(10),
            }
        )
    return pd.DataFrame(records)


def get_cik_from_ticker(ticker: str) -> tuple[str, str]:
    tickers = get_ticker_cik_map()
    match = tickers[tickers["ticker"] == ticker.upper()]
    if match.empty:
        raise ValueError(f"Could not find SEC CIK for ticker {ticker}.")
    row = match.iloc[0]
    return row["cik"], row["company_name"]


def get_company_facts(cik: str) -> dict:
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.json()


def get_fact_history(
    company_facts: dict,
    concept: str,
    taxonomy: str = "us-gaap",
    unit: str = "USD",
    forms: tuple[str, ...] = ("10-K", "10-Q"),
) -> pd.DataFrame:
    try:
        facts = company_facts["facts"][taxonomy][concept]["units"][unit]
    except KeyError:
        return pd.DataFrame()

    df = pd.DataFrame(facts)
    if df.empty:
        return df

    required = {"end", "val", "form", "filed", "accn"}
    if not required.issubset(df.columns):
        return pd.DataFrame()

    df = df[df["form"].isin(forms)].copy()
    if df.empty:
        return df

    if "start" not in df.columns:
        df["start"] = pd.NaT
    if "fy" not in df.columns:
        df["fy"] = pd.NA
    if "fp" not in df.columns:
        df["fp"] = pd.NA

    df["end"] = pd.to_datetime(df["end"], errors="coerce").astype("datetime64[ns]")
    df["start"] = pd.to_datetime(df["start"], errors="coerce").astype("datetime64[ns]")
    df["filed"] = pd.to_datetime(df["filed"], errors="coerce").astype("datetime64[ns]")
    df = df.dropna(subset=["end", "filed"])
    df["concept"] = concept
    df["taxonomy"] = taxonomy

    return df[["end", "start", "val", "form", "fy", "fp", "filed", "accn", "concept", "taxonomy"]].sort_values(
        ["end", "filed"], ascending=[False, False]
    )


def first_available_fact_history(
    company_facts: dict,
    candidates: list[tuple[str, str, str]],
    forms: tuple[str, ...] = ("10-K", "10-Q"),
) -> pd.DataFrame:
    """Return the first non-empty fact history from candidate taxonomy/concept/unit tuples."""
    for taxonomy, concept, unit in candidates:
        df = get_fact_history(company_facts, concept, taxonomy=taxonomy, unit=unit, forms=forms)
        if not df.empty:
            return df
    return pd.DataFrame()


def get_shares_history(company_facts: dict) -> pd.DataFrame:
    candidates = [
        ("dei", "EntityCommonStockSharesOutstanding", "shares"),
        ("us-gaap", "CommonStockSharesOutstanding", "shares"),
    ]
    for taxonomy, concept, unit in candidates:
        df = get_fact_history(company_facts, concept, taxonomy=taxonomy, unit=unit)
        if not df.empty:
            df = df.rename(columns={"val": "shares_outstanding"})
            df["shares_concept"] = concept
            return df[["end", "shares_outstanding", "form", "filed", "accn", "shares_concept"]]
    return pd.DataFrame()
