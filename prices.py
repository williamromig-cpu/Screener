"""Historical price helpers."""

from __future__ import annotations

import pandas as pd
import yfinance as yf


def get_daily_close_history(ticker: str, period: str = "10y") -> pd.DataFrame:
    price_data = yf.download(
        ticker,
        period=period,
        interval="1d",
        auto_adjust=False,
        progress=False,
    )

    if price_data.empty:
        return pd.DataFrame(columns=["price_date", "filing_price"])

    price_data = price_data.reset_index()

    if isinstance(price_data.columns, pd.MultiIndex):
        price_data.columns = [col[0] if isinstance(col, tuple) else col for col in price_data.columns]

    price_data["Date"] = pd.to_datetime(price_data["Date"], errors="coerce").dt.tz_localize(None)
    price_data["Date"] = price_data["Date"].astype("datetime64[ns]")

    close_col = "Close"
    if close_col not in price_data.columns:
        close_col = "Adj Close" if "Adj Close" in price_data.columns else None
    if close_col is None:
        return pd.DataFrame(columns=["price_date", "filing_price"])

    prices = price_data[["Date", close_col]].rename(
        columns={"Date": "price_date", close_col: "filing_price"}
    )
    prices = prices.dropna(subset=["price_date", "filing_price"])
    prices["price_date"] = prices["price_date"].astype("datetime64[ns]")
    return prices.sort_values("price_date")


def add_price_on_or_before_date(
    ticker: str,
    history: pd.DataFrame,
    date_col: str,
    output_price_col: str = "filing_price",
    output_date_col: str = "price_date",
) -> pd.DataFrame:
    if history.empty:
        return history

    prices = get_daily_close_history(ticker)
    hist = history.copy()

    if prices.empty:
        hist[output_date_col] = pd.NaT
        hist[output_price_col] = pd.NA
        return hist

    hist[date_col] = pd.to_datetime(hist[date_col], errors="coerce").dt.tz_localize(None)
    hist[date_col] = hist[date_col].astype("datetime64[ns]")
    prices["price_date"] = pd.to_datetime(prices["price_date"], errors="coerce").dt.tz_localize(None)
    prices["price_date"] = prices["price_date"].astype("datetime64[ns]")

    merged = pd.merge_asof(
        hist.sort_values(date_col),
        prices.sort_values("price_date"),
        left_on=date_col,
        right_on="price_date",
        direction="backward",
    )

    if output_date_col != "price_date":
        merged = merged.rename(columns={"price_date": output_date_col})
    if output_price_col != "filing_price":
        merged = merged.rename(columns={"filing_price": output_price_col})

    return merged


def add_filing_date_prices(ticker: str, history: pd.DataFrame) -> pd.DataFrame:
    merged = add_price_on_or_before_date(
        ticker,
        history,
        date_col="assets_filed",
        output_price_col="filing_price",
        output_date_col="price_date",
    )
    if not merged.empty and "nwc_per_share" in merged.columns and "filing_price" in merged.columns:
        merged["nwc_to_filing_price"] = merged["nwc_per_share"] / merged["filing_price"]
    return merged.sort_values("end", ascending=False) if "end" in merged.columns else merged
