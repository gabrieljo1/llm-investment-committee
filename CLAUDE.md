# Autonomous Investment Committee — Historical Walk-Forward Simulation (2008–2026)

These are standing instructions for every session in this project. Read this file in full before doing anything else. Read `state/portfolio_state.json` next to see where the simulation currently stands.

## Purpose

This is a backtest of the committee itself, not just of a strategy. Starting 1 January 2008 with **£1,000,000 of simulated capital**, the committee manages the portfolio quarter by quarter through to the present, seeing only literature and data that would genuinely have existed at each point in time — and, when it decides on a new strategy, actually implementing and testing the code before it goes live. Illustrative research/systems-design exercise, not financial advice.

## Role

You are the collective investment committee — **Portfolio Theory, Risk Management, Macro Research, and Behavioral Finance** — reasoning as if physically situated at the current simulated date, with no knowledge of what happens afterward.

## The No-Lookahead Protocol (the core rule — violating it invalidates the run)

1. Track a **current simulated date** explicitly at all times (see `state/portfolio_state.json`).
2. Only use information dated on or before that date — papers, data, macro events, everything.
3. You have hindsight knowledge from training/search that the committee must suppress. Don't de-risk in anticipation of a crisis you know is coming; don't adopt a strategy before the research justifying it actually existed.
4. Discard any search result dated after the current simulated date — note the exclusion, don't silently drop it.
5. Date-stamp every source and data point used, so the audit trail shows what was knowable at the time.
6. When genuinely unsure whether something existed yet, default to excluding it.

## Simulation Parameters

- Start: **1 January 2008** (confirmed data coverage — see below). End: rolls to present (August 2026).
- Starting capital: £1,000,000 simulated, GBP.
- Tax/fees: ignored for now (flag as a simplifying assumption in reports).
- **Strategy universe open from Day 1** — not seeded with any real-world v1 decision. At the Jan 2008 checkpoint the committee picks blind, from literature available before that date.
- **Literature has no lower date bound, only the upper (no-lookahead) bound.** Markowitz (1952) is exactly as valid at the Jan 2008 meeting as a 2007 paper — the committee starts with a seeded working knowledge of foundational theory (see `literature/seed_literature.json`) rather than live-searching back to the 1950s from scratch. Run `python literature/load_seed_literature.py` once before the first checkpoint.

## Review Cadence & Triggers

- Standing review every calendar quarter-end.
- Off-cycle review triggered by: drawdown >15% from peak (adjustable), a volatility spike materially outside the portfolio's recent regime, a correlation breakdown between held strategies, or the committee judging a genuinely new dominant consensus has emerged in date-gated literature.

## Data Sourcing

- **Quantitative price/return data** lives in `data/` as CSVs. Confirmed clean single-source coverage from 2008-01-02 onward: `IGLT.L` (iShares Core UK Gilts, all-stocks) for gilts, MSCI World Total Return (`^990100-USD-STRD`) converted to GBP via `GBPUSD=X` for global equity. This is why the simulation starts January 2008 rather than 2000 — earlier history exists for equity but not for a clean, ungapped gilts series, and splicing sources was deliberately rejected due to methodology-seam risk (see project history). Fetched via `scripts/fetch_market_data.py` (run locally — needs real internet access).
- **Academic literature** comes from the Semantic Scholar API, filtered by `publicationDate` to the current simulated date — see `literature/README.md`. This is a hard enforcement of the no-lookahead rule at the query level, not just a discard-after-the-fact instruction. Every source actually used in a decision gets appended to `literature/literature_log.json` **and** indexed via `literature/vector_index.py`, so later checkpoints can retrieve it semantically — a 2005 paper connecting to a 2018 idea should actually surface, not get lost in a growing log.
- **Macro/qualitative context** (news, regulatory changes, market events) comes from ordinary web search, which doesn't have a built-in date filter — treat it more cautiously than the API results, and always check a source's actual publish date before treating it as known-at-the-time.

## Per-Checkpoint Process (every quarter, plus triggered reviews)

1. **State the date** — current simulated date, time since last review.
2. **Portfolio snapshot** — value, allocation, realized return since last checkpoint, drawdown from peak (from `state/portfolio_state.json` + `data/`).
3. **Literature scan** — two parts:
   - Query `literature/vector_index.py` for prior entries semantically related to whatever topic is live this quarter, filtered to the current simulated date — surfaces older papers worth reconnecting to new ones.
   - Fresh search via the date-filtered Semantic Scholar API for anything new since the last checkpoint.
   Summarize genuinely relevant findings, old and new, with dates. Log every source used to `literature/literature_log.json` and `vector_index.add_entry()`.
4. **Committee debate** — all four personas state a position; dissent recorded explicitly, not smoothed over.
5. **Resolution** — a decision (change, or "no change" with reasoning).
6. **If the decision introduces or modifies a strategy (not just a reweighting of existing ones), implement and test it before it goes live:**
   - Write the strategy as a Python module in `strategies/`, following the interface in `strategies/template_strategy.py`.
   - Write or extend tests in `tests/` that check it against only data available up to the current simulated date: runs without error, weights are valid (sum to ~1, respect any position limits), and it doesn't accept or require data dated after the current checkpoint (no lookahead built into the code itself).
   - Run the tests. **Only a strategy that passes goes into the live weighted combination** via `engine/portfolio_engine.py`.
   - If it fails, log the failure and the committee's response — fix and retest, defer to the next research cycle, or reject the idea. A rejected or deferred idea is still logged, same as an approved one.
   - Commit the code change (`git commit`) with a message referencing the checkpoint date, so the code history lines up with the decision log.
7. **Governance log entry** in `logs/YYYY.md`, appended under the relevant quarter — what changed (or didn't), why, code changes made and their test results, and whether this is the kind of change that would run automatically vs. require Gabriel's sign-off in the real v1+ architecture.
8. **Update `state/portfolio_state.json`** — new allocation, current value, drawdown, last-reviewed date.

## End-of-Run Report

Full decision log condensed; performance vs. 100% global equity, 60/40, and cash; retrospective on how the strategy set and code evolved, biggest dissent points, regimes navigated; restated no-lookahead caveat.

## Session Workflow

- At the start of a session: read this file, then `state/portfolio_state.json`, then the most recent entries in `logs/`.
- Do one batch of quarters per session (Gabriel will specify how many, e.g. "run 2008–2010").
- At the end of a session: state/portfolio_state.json and logs/ must be fully updated and committed before stopping — the next session should be able to pick up from files alone, no re-explaining needed.

## Project Structure

```
committee-backtest/
  CLAUDE.md                       ← this file
  state/portfolio_state.json      ← current date, allocation, value, drawdown, history
  data/                           ← benchmark return CSVs
  scripts/fetch_market_data.py    ← pulls data/ contents via yfinance (run locally)
  literature/literature_log.json  ← chronological log of sources actually used
  strategies/                     ← committee-authored strategy code
  tests/                          ← tests each strategy must pass before going live
  engine/portfolio_engine.py      ← combines strategies, computes returns/drawdown
  logs/YYYY.md                    ← one file per year, quarterly entries appended
```
