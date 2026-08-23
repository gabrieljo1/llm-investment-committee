# Scripts

> **Note:** the operational content in this file is also consolidated into `CLAUDE.md`, which Claude Code auto-loads once per session. `CLAUDE.md` is canonical — if the two ever disagree, follow it and fix this file. Kept here for human browsing.

## fetch_market_data.py

Pulls benchmark history via `yfinance` and writes it into `data/` in the format the engine expects. Run locally (needs real internet access):

```
pip install yfinance
python scripts/fetch_market_data.py
```

Read the warnings at the top of the script before trusting the output — ticker coverage should be verified, not assumed.

## If you'd rather not use yfinance, or a ticker doesn't have enough history

Manual fallback:

1. Go to the data source (e.g. Yahoo Finance's history page for the ticker, or a provider like the Bank of England / UK Debt Management Office for gilt data).
2. Download the CSV/export of historical prices (or, for the DMO, historical gilt reference prices — see https://www.dmo.gov.uk/data/gilt-market/historical-prices-and-yields/).
3. Convert to the `date,total_return` format described in `data/README.md`:
   - If you have a price series, compute period return as `(price_t / price_t-1) - 1` per quarter (or month, then resample).
   - Ask a Claude Code session to do this conversion for you — give it the raw downloaded file and point it at `data/README.md` for the target format.
4. Save into `data/` with a descriptive filename (e.g. `uk_gilts_all_stocks.csv`).

Whatever benchmarks you can actually source data for are the only ones the committee gets to consider — same principle as the literature no-lookahead rule, just applied to data availability rather than dates.
