# Data

> **Note:** the operational content in this file is also consolidated into `CLAUDE.md`, which Claude Code auto-loads once per session. `CLAUDE.md` is canonical — if the two ever disagree, follow it and fix this file. Kept here for human browsing.

Drop benchmark return series here as CSVs. One file per benchmark, e.g.:

- `global_equity.csv` — the MSCI World **price** index in GBP. It leaves out dividends, so equity returns are understated by about 2 percentage points a year.
- `uk_gilts_all_stocks.csv` — note: this is **all-stocks** gilts (`IGLT.L`), not short-duration. The short-duration equivalent (`IGLS.L`) doesn't launch until April 2009, after the simulation's Jan 2008 start, so it isn't available as a Day 1 option. The committee can still choose to weight toward shorter duration once `IGLS.L` data exists from 2009 onward, or reason about duration risk qualitatively before then.
- `uk_gilts_short_dated.csv` — `IGLS.L`, from its first full quarter (2009-09-30). A candidate only; the live portfolio does not hold it.
- (add more as the committee adopts new strategies, e.g. `factor_value.csv`, `factor_momentum.csv`)

## Expected format

Two columns, quarterly (or monthly, if you have it — the engine can resample to quarterly):

```csv
date,total_return
2000-03-31,0.0231
2000-06-30,-0.0114
2000-09-30,0.0087
...
```

- `date`: quarter-end (or month-end) date, ISO format
- `total_return`: the period's total return as a decimal (e.g. 2.31% = 0.0231), including dividends/coupons reinvested if the index series is total-return

Whatever benchmarks the committee has access to as of a given simulated date are the only ones it's allowed to consider — if a factor index's data file only starts in 2005, the committee can't reason about that factor before then even if the underlying research existed earlier.
