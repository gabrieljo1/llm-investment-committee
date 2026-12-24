"""
Weekly equity and gilt returns for the correlation trigger, ending at a checkpoint.

    python scripts/fetch_weekly.py 2010-03-31

Nothing after the date is requested, so running it cannot show the committee the future.
"""

import sys
from pathlib import Path

import pandas as pd
import yfinance as yf

OUT = Path(__file__).parent.parent / "data" / "weekly" / "stock_bond.csv"
START = "2008-03-24"


def prices(ticker: str, as_of: pd.Timestamp) -> pd.Series:
    end = (as_of + pd.Timedelta(days=1)).date().isoformat()  # Yahoo leaves the end date out
    close = yf.Ticker(ticker).history(start=START, end=end, auto_adjust=True)["Close"].dropna()
    close.index = close.index.tz_localize(None).normalize()
    assert close.index.max() <= as_of
    return close


def main(as_of: str) -> None:
    day = pd.Timestamp(as_of)
    equity, fx, gilts = (prices(t, day) for t in ("^990100-USD-STRD", "GBPUSD=X", "IGLT.L"))
    levels = pd.DataFrame({"global_equity": equity / fx.reindex(equity.index).ffill(), "uk_gilts_all_stocks": gilts})
    fridays = levels.dropna().resample("W-FRI").last()
    fridays = fridays[fridays.index <= day]  # a week still under way at the checkpoint is left out
    fridays.pct_change().dropna().round(6).to_csv(OUT, index_label="date", lineterminator="\n")
    print(f"Saved {len(fridays) - 1} weeks to {OUT.name}, ending {fridays.index.max().date()}")


if __name__ == "__main__":
    main(sys.argv[1])
