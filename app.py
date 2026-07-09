from __future__ import annotations

import pandas as pd
import streamlit as st

from modules.calculations import ratio
from modules.data_provider import build_fcfe_history, build_nwc_history

st.set_page_config(
    page_title="Strait & Sound Research Platform",
    page_icon="📈",
    layout="wide",
)

st.title("📈 Strait & Sound Research Platform")
st.subheader("SEC EDGAR Financial History + Filing-Date Stock Prices")

with st.sidebar:
    st.header("Company Lookup")
    ticker = st.text_input("Ticker Symbol", value="CVV").upper().strip()
    manual_price = st.number_input("Current/Manual Stock Price", value=4.00, step=0.01)
    analyze = st.button("Analyze")

if not analyze:
    st.info("Enter a ticker, then click Analyze.")
    st.stop()

try:
    nwc_result = build_nwc_history(ticker)
    fcfe_result = build_fcfe_history(ticker)

    st.write(f"### {nwc_result['company_name']} ({nwc_result['ticker']})")
    st.caption(f"CIK: {nwc_result['cik']}")

    tab_nwc, tab_fcfe = st.tabs(["Net Working Capital", "FCFE"])

    with tab_nwc:
        history = nwc_result["history"].copy()
        period_options = history["end"].dt.strftime("%Y-%m-%d").tolist()
        selected_period = st.selectbox("Select NWC Reporting Period", period_options)
        selected = history[history["end"].dt.strftime("%Y-%m-%d") == selected_period].iloc[0]

        current_ratio = ratio(selected["nwc_per_share"], manual_price)
        filing_ratio = selected.get("nwc_to_filing_price", pd.NA)

        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Manual Price", f"${manual_price:,.2f}")
        col2.metric("Filing-Date Price", f"${selected['filing_price']:,.2f}" if pd.notna(selected.get("filing_price")) else "N/A")
        col3.metric("Net Working Capital", f"${selected['net_working_capital']:,.0f}")
        col4.metric("NWC Per Share", f"${selected['nwc_per_share']:,.2f}")
        col5.metric("NWC / Filing Price", f"{filing_ratio:.2f}x" if pd.notna(filing_ratio) else "N/A")

        st.write("### Historical NWC Table")
        display_cols = [
            "end",
            "assets_form",
            "assets_filed",
            "price_date",
            "filing_price",
            "current_assets",
            "current_liabilities",
            "shares_outstanding",
            "net_working_capital",
            "nwc_per_share",
            "nwc_to_filing_price",
        ]
        st.dataframe(history[[col for col in display_cols if col in history.columns]], use_container_width=True)

        st.write("### NWC Per Share History")
        chart_data = history[["end", "nwc_per_share"]].dropna().sort_values("end")
        st.line_chart(chart_data.set_index("end"))

    with tab_fcfe:
        fcfe_history = fcfe_result["history"].copy()
        period_options = fcfe_history["end"].dt.strftime("%Y-%m-%d").tolist()
        selected_period = st.selectbox("Select FCFE Reporting Period", period_options)
        selected = fcfe_history[fcfe_history["end"].dt.strftime("%Y-%m-%d") == selected_period].iloc[0]

        fcfe_yield_manual = ratio(selected["fcfe_per_share"], manual_price)
        fcfe_yield_filing = selected.get("fcfe_yield_at_filing_price", pd.NA)

        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Manual Price", f"${manual_price:,.2f}")
        col2.metric("Filing-Date Price", f"${selected['filing_price']:,.2f}" if pd.notna(selected.get("filing_price")) else "N/A")
        col3.metric("FCFE", f"${selected['fcfe']:,.0f}")
        col4.metric("FCFE Per Share", f"${selected['fcfe_per_share']:,.2f}")
        col5.metric("FCFE Yield @ Filing", f"{fcfe_yield_filing:.1%}" if pd.notna(fcfe_yield_filing) else "N/A")

        st.write("### Selected FCFE Calculation")
        selected_table = pd.DataFrame(
            {
                "Metric": [
                    "Period End",
                    "Form",
                    "Filed Date",
                    "Price Date Used",
                    "Cash Flow From Operations",
                    "Capital Expenditures",
                    "Debt Issued",
                    "Debt Repaid",
                    "Shares Outstanding",
                    "FCFE",
                    "FCFE Per Share",
                    "FCFE Yield @ Manual Price",
                    "FCFE Yield @ Filing-Date Price",
                ],
                "Value": [
                    selected["end"],
                    selected["cfo_form"],
                    selected["cfo_filed"],
                    selected.get("price_date", pd.NaT),
                    selected["cash_flow_from_operations"],
                    selected["capital_expenditures"],
                    selected["debt_issued"],
                    selected["debt_repaid"],
                    selected["shares_outstanding"],
                    selected["fcfe"],
                    selected["fcfe_per_share"],
                    fcfe_yield_manual,
                    fcfe_yield_filing,
                ],
            }
        )
        st.dataframe(selected_table, use_container_width=True)

        st.write("### Historical FCFE Table")
        display_cols = [
            "end",
            "cfo_form",
            "cfo_filed",
            "price_date",
            "filing_price",
            "cash_flow_from_operations",
            "capital_expenditures",
            "debt_issued",
            "debt_repaid",
            "shares_outstanding",
            "fcfe",
            "fcfe_per_share",
            "fcfe_yield_at_filing_price",
        ]
        st.dataframe(fcfe_history[[col for col in display_cols if col in fcfe_history.columns]], use_container_width=True)

        st.write("### FCFE Per Share History")
        chart_data = fcfe_history[["end", "fcfe_per_share"]].dropna().sort_values("end")
        st.line_chart(chart_data.set_index("end"))

        st.write("### FCFE Yield at Filing-Date Price")
        yield_chart = fcfe_history[["end", "fcfe_yield_at_filing_price"]].dropna().sort_values("end")
        if not yield_chart.empty:
            st.line_chart(yield_chart.set_index("end"))
        else:
            st.info("No filing-date price data was available for FCFE yield.")

        with st.expander("SEC concepts used"):
            st.write("The app uses SEC XBRL concepts for CFO, capex, debt issuance, and debt repayment. Debt issuance or repayment is assumed to be zero when the company does not report a matching concept for that period.")
            concept_cols = [
                "end",
                "cfo_concept",
                "capex_concept",
                "debt_issued_concept",
                "debt_repaid_concept",
            ]
            st.dataframe(fcfe_history[[col for col in concept_cols if col in fcfe_history.columns]], use_container_width=True)

except Exception as exc:
    st.error(f"Something went wrong: {exc}")
