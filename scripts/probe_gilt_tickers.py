"""
One-off diagnostic — NOT part of the main pipeline. Checks which UK gilt
tickers actually have downloadable data via yfinance, and how far back.
Run once, read the output, then we pick a real ticker instead of guessing.

    python scripts/probe_gilt_tickers.py
"""

import yfinance as yf

CANDIDATES = [
    "IGLT.L",   # iShares Core UK Gilts (all-stocks) — confirmed live since ~Dec 2006
    "IGLS.L",   # iShares UK Gilts 0-5yr (short duration) — launched Apr 2009
    "VGOV.L",   # Vanguard U.K. Gilt UCITS ETF
    "BG05.L",   # Yahoo FTSE index quote — previously returned 0 rows, included to confirm
    "BG07.L",   # Yahoo FTSE 10-15yr index quote — same caveat
    "^GB10YT=RR",  # UK 10Y govt bond yield, as a fallback check
]

for ticker in CANDIDATES:
    try:
        df = yf.download(ticker, start="2000-01-01", progress=False, auto_adjust=True)
        if df.empty:
            print(f"{ticker:15s} -> NO DATA")
            continue
        close = df["Close"]
        if hasattr(close, "columns"):
            close = close.iloc[:, 0]
        close = close.dropna()
        print(f"{ticker:15s} -> {close.index.min().date()} to {close.index.max().date()}, {len(close)} rows")
    except Exception as e:
        print(f"{ticker:15s} -> ERROR: {e}")
