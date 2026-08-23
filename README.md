# Autonomous Investment Committee — Historical Backtest (2008–2026)

See `CLAUDE.md` for the full simulation protocol — that's what Claude Code reads at the start of every session.

## Quickstart

1. `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and add a [Semantic Scholar API key](https://www.semanticscholar.org/product/api). Optional but recommended — without one, literature scans are heavily rate-limited and come back partial.
3. Run `python scripts/fetch_market_data.py` to pull benchmark data into `data/` automatically (see `scripts/README.md` for the manual fallback if you'd rather not, or if a ticker's history turns out too short). Check the printed date ranges match what you expect.
4. Run `python literature/load_seed_literature.py` to load the foundational finance literature (Markowitz, Fama-French, etc.) into the log and vector index, so the committee isn't starting from zero.
5. `git init && git add -A && git commit -m "Initial project scaffold"`
6. Open in VS Code with the Claude Code extension, and start a session with something like:
   > "Run the first committee meeting — Q1 2008, blind allocation drawing on seeded foundational literature plus anything found via search up to 2008-01-01."
7. Each subsequent session: "Run Q2 2008" / "Run 2009" / etc. Claude Code will read `CLAUDE.md` + `state/portfolio_state.json` + recent `logs/` entries and pick up from there.

## What each session should end with

- `state/portfolio_state.json` (hot state) and `state/history.csv` (ledger) updated
- The relevant `logs/YYYY.md` file updated with that checkpoint's entry
- If a new strategy was introduced: a module in `strategies/`, a passing test in `tests/`, and a git commit referencing the checkpoint date
