# NWC Screener v3

This Streamlit research platform pulls SEC EDGAR XBRL data and historical filing-date prices.

## Features

- Net Working Capital history
- NWC per share
- Stock price on or before filing date
- NWC / filing-date price
- Free Cash Flow to Equity (FCFE)
- FCFE per share
- FCFE yield at filing-date price

## Run

```bash
cd ~/Downloads/nwc_screener_v3
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m streamlit run app.py
```

## FCFE Formula

FCFE = Cash Flow From Operations - Capital Expenditures + Debt Issued - Debt Repaid

Note: SEC capex cash outflow values are generally positive values in XBRL, so the app subtracts capex.
