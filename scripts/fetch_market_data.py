"""
Fetches benchmark price history and writes it into data/ as the CSVs the
engine expects (date, total_return). Run this locally in Claude Code / VS
Code, NOT in a restricted sandbox — it needs real internet access.

    pip install yfinance
    python scripts/fetch_market_data.py

IMPORTANT: verify the tickers below actually have the history/coverage you
expect before trusting them for the full 2008-2026 window — Yahoo Finance
ticker availability and history depth can be inconsistent, and this script
was written without the ability to test live tickers. Check the printed
date ranges after running, and swap tickers if coverage looks wrong.

FX note: MSCI World (^990100-USD-STRD) is USD-denominated. As a GBP
investor your real return also depends on GBP/USD movement, so this script
converts using GBPUSD=X. If you'd rather use a GBP-denominated global
tracker instead (avoiding this conversion), swap GLOBAL_EQUITY_TICKER for
one and drop the FX step — flag which you want, since it changes the
committee's actual realized returns.
"""

from pathlib import Path

import pandas as pd
import yfinance as yf

DATA_DIR = Path(__file__).parent.parent / "data"
START = "2008-01-01"  # confirmed clean coverage for both series from here — see CLAUDE.md
END = None  # defaults to today

GLOBAL_EQUITY_TICKER = "^990100-USD-STRD"   # MSCI World PRICE index, USD: leaves out dividends
UK_GILTS_TICKER = "IGLT.L"                   # iShares Core UK Gilts (all-stocks) — confirmed data from 2008-01-02
SHORT_GILTS_TICKER = "IGLS.L"                 # iShares UK Gilts 0-5yr — first traded 2009-04-17
FX_TICKER = "GBPUSD=X"                       # for converting the USD equity series to GBP


def fetch_quarterly_returns(ticker: str, start: str = START, end: str = END) -> pd.Series:
    df = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)
    close = df["Close"]
    if isinstance(close, pd.DataFrame):  # newer yfinance can return multi-level columns
        close = close.iloc[:, 0]
    close = close.dropna()
    quarterly = close.resample("QE").last()
    # The current quarter is unfinished, so its return would be a partial one.
    quarterly = quarterly[quarterly.index < pd.Timestamp.today().normalize()]
    returns = quarterly.pct_change().dropna()
    returns.name = "total_return"
    return returns


def fetch_and_convert_global_equity() -> pd.Series:
    equity_usd = fetch_quarterly_returns(GLOBAL_EQUITY_TICKER)
    fx = fetch_quarterly_returns(FX_TICKER)  # GBPUSD return, i.e. change in USD per GBP
    # A rising GBPUSD (GBP strengthening) reduces GBP value of USD assets, and vice versa.
    combined = (1 + equity_usd) / (1 + fx.reindex(equity_usd.index)) - 1
    combined.name = "total_return"
    return combined.dropna()


def save(series: pd.Series, filename: str):
    out_path = DATA_DIR / filename
    df = series.reset_index()
    df.columns = ["date", "total_return"]
    df.to_csv(out_path, index=False)
    print(f"Wrote {out_path} — {df['date'].min().date()} to {df['date'].max().date()}, {len(df)} rows")


if __name__ == "__main__":
    print("Fetching global equity (MSCI World price index, GBP-converted)...")
    global_equity = fetch_and_convert_global_equity()
    save(global_equity, "global_equity.csv")

    print("Fetching UK gilts (all-stocks — see CLAUDE.md on short-duration data availability)...")
    gilts = fetch_quarterly_returns(UK_GILTS_TICKER)
    save(gilts, "uk_gilts_all_stocks.csv")

    print("Fetching UK gilts (short-dated)...")
    save(fetch_quarterly_returns(SHORT_GILTS_TICKER), "uk_gilts_short_dated.csv")

    print("\nDone. Check the date ranges above match what you expect (2008-01 onward).")
    print("If a series is shorter than expected, the committee simply won't have that")
    print("benchmark available before its real data start date — same as any other")
    print("real-world data-availability constraint.")
