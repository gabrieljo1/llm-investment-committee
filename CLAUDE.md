# Autonomous Investment Committee — Historical Walk-Forward Simulation (2008–2026)

These are standing instructions for every session in this project. Read this file in full before doing anything else, then `state/portfolio_state.json` to see where the simulation currently stands.

This file is auto-loaded once per session and now carries the operational reference that used to live in six separate `README.md` files. Those READMEs still exist for a human browsing the repo, but **a session should not need to read them** — everything required to run a checkpoint is here.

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

A note on the hardest case, from the 2008-01-01 meeting: when a persona wants to act on genuinely-pre-cutoff macro information that happens to point the same way hindsight does, the committee usually **cannot distinguish its own reasoning from contamination**. Record the argument, decline to act on it, and route the portfolio's response through the trigger framework instead — reactive and rule-based rather than anticipatory. Acting would be unfalsifiable; recording is auditable.

## Simulation Parameters

- Start: **1 January 2008** (confirmed data coverage — see below). End: rolls to present (August 2026).
- Starting capital: £1,000,000 simulated, GBP.
- Tax: ignored (flag as a simplifying assumption in reports).
- Fees: **"fees ignored" is superseded from 2008-09-30 forward** — see *Transaction Costs* below. Tax remains ignored.
- **Strategy universe open from Day 1** — not seeded with any real-world v1 decision.
- **Literature has no lower date bound, only the upper (no-lookahead) bound.** Markowitz (1952) is exactly as valid at the Jan 2008 meeting as a 2007 paper — the committee starts with a seeded working knowledge of foundational theory (`literature/seed_literature.json`) rather than live-searching back to the 1950s. Run `python literature/load_seed_literature.py` once before the first checkpoint (already done).

## Transaction Costs

The original simplifying assumption was that fees are ignored. **That assumption is superseded from the 2008-09-30 checkpoint forward.** Trades now carry a modelled cost, deducted from portfolio value at the point of trade.

**This is a methodological upgrade, not a strategy change, and it is not retroactive.** The 2008-01-01, 2008-03-31 and 2008-06-30 checkpoints ran under the original assumption and are **not restated** — their recorded values stand exactly as logged. A future session comparing early and late checkpoints will see a discontinuity in how costs are treated; that discontinuity is deliberate and is recorded here so it does not read as an inconsistency or a bug.

**The model.** A flat cost per trade leg of `FEE_BPS` basis points of that leg's notional, defined in `engine/portfolio_engine.py`. **Default: 10 bps per leg.** A rebalance that sells one asset to fund another is *two legs* and is charged twice — `rebalance_turnover()` sums `|Δweight|` across all assets, which counts both sides naturally.

The 10 bps default is a conservative blend of what a UK retail GIA investor actually pays on a liquid LSE-listed ETF: roughly **5 bps** for half the bid-ask spread (round-trip spreads on UK-listed ETFs run about 0.02%–0.30%), plus roughly **5 bps** of amortised flat per-deal commission (Hargreaves Lansdown £3.95–£6.95 per deal; Vanguard £7.50 to deal at a live quote — about 5 bps on a ~£15k trade). UK-domiciled ETFs are exempt from the 0.5% Stamp Duty Reserve Tax that applies to ordinary UK share purchases, so no stamp duty is modelled. *Sources retrieved 2026-08-26:* `hl.co.uk/shares/exchange-traded-funds-etfs`; Natixis IM, *Assessing ETF cost: Understanding the bid/ask spread*; `uktaxdrag.co.uk` ETF cost comparison.

**Two limitations, both of which keep this a model rather than a measurement:**

1. **A bps model cannot represent a flat per-deal commission.** The flat fee dominates small trades and vanishes on large ones, so 10 bps *understates* a small rebalance and *overstates* a large one. On the £6,740 trade at 2008-06-30, a £7.50 commission alone would have been ~11 bps before any spread.
2. **The source figures are contemporary, and the run is historical.** Real UK retail dealing in 2008 was dearer — higher commissions, wider ETF spreads, less platform competition — so applying today's costs to 2008-era trades is optimistic. This biases reported performance favourably; it is not a neutral assumption, and the end-of-run report should say so.

**The audit trail.** `state/history.csv` carries a `fees_gbp` column per checkpoint, so fee drag is auditable independently of its effect on value. It distinguishes three states, and collapsing them would misrepresent the run:

| Value | Meaning |
|---|---|
| *(empty)* | No fee model was in force. True of every checkpoint before 2008-09-30. |
| `0.00` | Model in force, nothing traded. |
| `>0` | Model in force, this much paid. |

Reading empty as zero would claim the early checkpoints traded for free. They did not — the cost simply was not modelled. Cumulative drag is available as a scalar via `engine.history.total_fees_paid()`, and appears in `compute_drawdown_stats()` as `total_fees_gbp`; neither requires reading the ledger.

**Using it in a checkpoint.** `compute_rebalance_cost()` returns drifted weights, turnover, per-asset GBP trades and the fee in one call; pass its `fees_gbp` into `apply_period_return(..., fees_gbp=...)`, which deducts it from the post-return value and records it. Passing `None` records "no model in force" and deducts nothing — that is the pre-2008-09-30 behaviour and should not be used going forward.

## Review Cadence & Triggers

- Standing review every calendar quarter-end.
- Off-cycle review triggered by: drawdown >15% from peak (adjustable), a volatility spike materially outside the portfolio's recent regime, a correlation breakdown between held strategies, or the committee judging a genuinely new dominant consensus has emerged in date-gated literature.
- Live trigger thresholds are in `state/portfolio_state.json` under `review_triggers`, not just in this prose.

## Checkpoint Depth — Full vs. Compact

Not every quarter deserves the same treatment. Most are genuinely uneventful, and a full four-persona debate manufactured for a quarter where nothing happened is both expensive and *misleading* — it pads the audit trail with invented disagreement.

**Run a FULL checkpoint** (four-persona debate, rich log entry per the template below) when any of these hold:

- A founding decision, or any new/changed/retired strategy.
- **Genuine dissent** — a persona actually disagrees on the evidence, not for form's sake.
- A **triggered** off-cycle review (drawdown, volatility, correlation break, new consensus).
- Anything **sign-off grade** (see Governance below).
- A material change in allocation, position limits, or triggers.

**Run a COMPACT checkpoint** otherwise — a routine "reviewed, nothing material" quarter:

- Portfolio snapshot (from `engine/history.py`).
- One line on the literature scan — what was searched, whether anything landed.
- One-line resolution: no change, and why not.
- No persona debate. No manufactured dissent.

**Order matters, and this is the integrity risk of tiering.** You cannot know a quarter is routine until you have done the snapshot and the literature scan. So: *always* run steps 1–3 of the process below, then classify. Never classify as compact to save effort before looking — if the scan turns up something material, or a trigger has fired, it is a full checkpoint regardless of how quiet the quarter felt.

## Model Selection

A per-session choice made by Gabriel via `/model` in Claude Code. Nothing in the code enforces it; this is a recommendation to state at the start of a session.

- **Sonnet** — default for routine quarterly reviews. Snapshot, scan, compact log entry, state update.
- **Opus** — escalate for founding checkpoints, contested decisions with real dissent, triggered off-cycle reviews, any checkpoint introducing or modifying strategy code, and the end-of-run report.

If a session started on Sonnet and a checkpoint turns out to warrant full depth — a trigger fired, or the literature scan surfaced something that genuinely divides the committee — **say so and recommend switching** rather than pressing on at lower depth. The tiering exists to avoid wasting capability on quiet quarters, not to under-serve loud ones.

## Data Sourcing

### Market data (`data/`)

One CSV per benchmark, two columns, quarter-end (or month-end — the engine can resample):

```csv
date,total_return
2008-06-30,-0.0289
2008-09-30,-0.0569
```

- `date` — period-end date, ISO format.
- `total_return` — the period's total return as a decimal (2.31% = 0.0231), dividends/coupons reinvested.

Current coverage, confirmed clean and single-source from 2008-01-02:

- `global_equity.csv` — MSCI World **price** index (`^990100-USD-STRD`), USD, converted to GBP via `GBPUSD=X`. Unhedged. **It leaves out dividends**, so equity returns are understated by about 2 percentage points a year. This was labelled "Total Return" until the 2008-09-30 checkpoint found the error; see `open_issues`.
- `uk_gilts_all_stocks.csv` — `IGLT.L` (iShares Core UK Gilts). Note this is **all-stocks**, carrying material duration risk. The short-duration equivalent `IGLS.L` does not launch until **April 2009**, so it is not a Day 1 option; the committee may weight toward shorter duration once that data exists, or reason about duration qualitatively before then.

The simulation starts in January 2008 rather than 2000 because earlier history exists for equity but not for a clean, ungapped gilts series; splicing sources was deliberately rejected over methodology-seam risk.

**Data availability gates strategy exactly as dates gate literature.** If a factor index's file only starts in 2005, the committee cannot act on that factor before then even if the research long predates it. A strategy whose data does not exist yet is *deferred*, and the deferral is logged.

Fetch via `python scripts/fetch_market_data.py` (yfinance; run locally, needs real internet). Read the warnings at the top of that script — verify ticker coverage rather than assuming it, and check the printed date ranges. Manual fallback if a ticker is unusable: download history from the provider (e.g. the [DMO gilt reference prices](https://www.dmo.gov.uk/data/gilt-market/historical-prices-and-yields/)), convert to `date,total_return` as above (`price_t / price_t-1 - 1` per period), and save into `data/` with a descriptive stem — the filename stem becomes the asset's column name throughout the engine.

### Academic literature (`literature/`)

Use the wrapper, not raw HTTP:

```python
from literature.semantic_scholar import search, to_log_entry
papers = search("factor investing risk premia", as_of_date="2010-03-31", limit=10)
```

It wraps the `semanticscholar` package with retry/backoff and enforces the date cap twice — at the API and again locally — so a future paper cannot reach a checkpoint. Set `SEMANTIC_SCHOLAR_API_KEY` in `.env` (git-ignored, see `.env.example`); without a key it still works but throttles, and scans come back partial.

Retrieval over what the committee has already read goes through the vector index, never by reading the log:

```python
from literature.vector_index import query
related = query("momentum and trend-following", as_of_date="2010-03-31")
```

Every source used in a decision is appended to `literature/literature_log.json` **and** indexed via `vector_index.add_entry()`, so a 2005 paper can surface against a 2018 idea. The log is the source of truth; the vector store is derived and rebuildable (`python literature/vector_index.py`).

For corpus size and currency, run `python literature/summary.py` — counts and date ranges only. **Do not read `literature_log.json` in full**; it grows for the length of the run.

### Macro/qualitative context

Ordinary web search, which has no built-in date filter — so treat it more cautiously than the API results and always check a source's actual publish date before treating it as known-at-the-time. Retrospective articles about a period are the main contamination risk.

**Standing rule on retrospective sources.** Retrospective sources — post-event histories, later official reports, retrospective journalism — may be used **only** to confirm the date or bare fact of a pre-cutoff event that has *already been surfaced by period-contemporary material*. They must never be the source that surfaces an event, and their narrative framing must never be carried into a checkpoint. Framing is the payload: phrases like "the deepening crisis", "the first sign of what was coming", or "a critical turning point" encode an ending the committee is not entitled to know, and they transfer that ending even when every date in the sentence is pre-cutoff.

Note the limitation this does **not** solve: even "just confirming the date" is influenced by hindsight, because the operator already knows which pre-cutoff facts turned out to matter and will search for those rather than the hundred equally-public facts that led nowhere. Selection is contamination too. This rule narrows the channel; it does not close it. **If a checkpoint's macro context leans heavily on retrospective sources, say so explicitly in the log entry** rather than letting the citation list imply a cleanliness the sourcing does not have.

## Per-Checkpoint Process

Steps 1–3 always run. Step 4 onward scales with the depth classification above.

1. **State the date** — current simulated date, time since last review.
2. **Portfolio snapshot** — via `engine/history.py`:
   ```python
   from engine.history import compute_drawdown_stats
   stats = compute_drawdown_stats()   # flat dict of scalars, quantstats-backed
   ```
   Never read `state/history.csv` directly into context. Use `recent(n)` if you genuinely need the last checkpoint's note.
3. **Literature scan** — two parts: `vector_index.query()` for prior entries related to whatever is live this quarter, and a fresh `semantic_scholar.search()` for anything new since the last checkpoint. Summarize genuinely relevant findings with dates. Log every source used.
4. **Classify depth** — full or compact, per the rules above.
5. **Committee debate** *(full only)* — all four personas state a position; dissent recorded explicitly, not smoothed over.
6. **Resolution** — a decision, or "no change" with reasoning.
7. **If the decision introduces or modifies a strategy** (not just a reweighting), implement and test it before it goes live:
   - Write it in `strategies/`, following `strategies/template_strategy.py`.
   - Write tests in `tests/` — one file per strategy, `test_<strategy_name>.py`.
   - Run `pytest tests/`. **Only a strategy that passes goes into the live combination** via `engine/portfolio_engine.py`.
   - If it fails, log the failure and the committee's response — fix and retest, defer, or reject. A rejected or deferred idea is logged the same as an approved one.
   - `git commit` referencing the checkpoint date, so code history lines up with the decision log.
8. **Governance log entry** in `logs/YYYY.md` (templates below).
9. **Update state** — `state/portfolio_state.json` for hot state, and append the checkpoint to the ledger via `engine.history.append_history()` (or let `portfolio_engine.apply_period_return()` do both).

### Strategy interface

Each strategy is a module in `strategies/` exposing `generate_weights(current_date, price_history) -> dict`, mapping asset name to weight. Rules, enforced by tests rather than convention:

1. Must not accept or require any data dated after the date passed in.
2. Must return non-negative weights summing to ~1 across its own sleeve.
3. Must run without error on the data actually available when it is introduced — including **empty history**, which was the real condition on 2008-01-01.

Every strategy's test file must check, at minimum: no-lookahead (data including future rows is rejected), valid weights, and that it runs on the real `data/` contents at its introduction date rather than only on synthetic numbers. Where a strategy is deliberately parameter-free, also assert that its weights do not move when the input history changes — that is what makes it structurally incapable of data-snooping.

### Governance

Every log entry states whether the change would run **automatically** or require **Gabriel's sign-off** in the real v1+ architecture.

- *Sign-off*: founding or changed strategic allocation, new/retired strategies, changes to position limits or triggers, any decision to record rather than act on a dissent.
- *Automatic*: rebalancing back to an already-approved target, routine no-change quarters, mechanical state updates.

## Log Entry Templates

### Full

```markdown
## YYYY-MM-DD — QN review

**Portfolio:** £X, allocation {...}, drawdown from peak: X%

**Literature reviewed:** (source, date, one-line finding — only pre-checkpoint sources; note exclusions)

**Committee debate:**
- Portfolio Theory: ...
- Risk Management: ...
- Macro Research: ...
- Behavioral Finance: ...
- Dissent: ... (recorded explicitly, with how it was resolved)

**Resolution:** (decision + rationale, or explicit no-change; list deferred ideas and what blocks them)

**Code changes:** (module written/modified, test results, commit ref)

**Governance note:** (automatic vs. sign-off)

**Updated allocation:** {...}
```

### Compact

```markdown
## YYYY-MM-DD — QN review (routine)

**Portfolio:** £X, allocation {...}, drawdown from peak: X%, return since last checkpoint: X%

**Literature:** (what was searched; "nothing material" is a complete answer)

**Resolution:** No change — (one line).

**Governance note:** Automatic.
```

### On the "hindsight integrity check" paragraph

The 2008-03-31 entry closes with an explicit argument that its own reasoning cuts *against* what hindsight would suggest, offered as evidence the committee was not contaminated. That was doing real work there: the conclusion (worrying about inflation risk in the gilt sleeve, three weeks after Bear Stearns) is exactly the kind of thing a reader could mistake for lookahead-informed positioning, so defending against that reading was worth the words.

**Use it only in that situation** — where a checkpoint's conclusion could plausibly be *mistaken* for lookahead-informed reasoning and the committee wants to defend against the misreading. It must not become a reflexive paragraph appended to every checkpoint regardless of whether there is anything to defend. A claim that appears in every log whatever the content carries no information: if it is unconditional, it is not evidence, and its presence in a genuinely contested entry stops meaning anything either. On a quiet quarter with an obvious conclusion, omit it.

Full decision log condensed; performance vs. 100% global equity, 60/40, and cash (use `engine.stats.benchmark_summary()` for the comparators); retrospective on how the strategy set and code evolved, biggest dissent points, regimes navigated; restated no-lookahead caveat and simplifying assumptions.

## Session Workflow

**At the start of a session**, read in this order — and no more than this:

1. This file (auto-loaded).
2. `state/portfolio_state.json` — small and constant-size by design.
3. `python literature/summary.py` — counts only.
4. The **most recent** entries in `logs/YYYY.md` for the year(s) in scope. Not the whole log directory.

Do **not** read in full: `state/history.csv`, `literature/literature_log.json`, or the per-directory READMEs. Each has a cheap accessor above, and all of them grow.

**During**: do one batch of quarters per session (Gabriel will specify, e.g. "run 2008–2010").

**At the end**: `state/portfolio_state.json`, `state/history.csv`, and `logs/` must be fully updated and committed before stopping — the next session should pick up from files alone, with no re-explaining.

## Project Structure

```
committee-backtest/
  CLAUDE.md                       ← this file; operational reference lives here
  .env                            ← SEMANTIC_SCHOLAR_API_KEY (git-ignored)
  state/portfolio_state.json      ← HOT state: date, allocation, value, drawdown, triggers
  state/history.csv               ← append-only ledger: one row per checkpoint
  data/                           ← benchmark return CSVs
  scripts/fetch_market_data.py    ← pulls data/ via yfinance (run locally)
  literature/literature_log.json  ← source of truth; never read in full
  literature/summary.py           ← counts + date ranges only
  literature/semantic_scholar.py  ← date-gated API wrapper (use this, not raw HTTP)
  literature/vector_index.py      ← semantic retrieval, date-filtered
  strategies/                     ← committee-authored strategy code
  tests/                          ← tests each strategy must pass before going live
  engine/portfolio_engine.py      ← combines strategies, applies returns
  engine/history.py               ← ledger append + aggregate stats
  engine/stats.py                 ← quantstats adapter (drawdown, vol, CAGR)
  logs/YYYY.md                    ← one file per year, entries appended
```

## Open Issues

Tracked in `state/portfolio_state.json` under `open_issues` — read it there. Anything blocking the next checkpoint must be recorded in that field, not only in prose here or in a log entry.
