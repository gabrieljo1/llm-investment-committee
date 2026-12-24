# LLM investment committee

A language model plays a four-person investment committee. It manages £1 million of simulated money
quarter by quarter from January 2008, using only research and data dated before each meeting.

> **Read this first: the results cannot show skill.** The model was trained on text written long
> after 2008, so it already knows what happened. The rules below limit that knowledge and record
> where it might have leaked in, but they **cannot remove it**. This project shows how such a process
> behaves. It is not evidence of out-of-sample performance, and it is not financial advice.

![Committee portfolio against a 60/40 benchmark and global equity](docs/equity_curve.png)

## Results so far

The simulation has reached **31 December 2010**: thirteen meetings and eleven measured quarters.

| | Value of £1m | Return | Worst fall |
| --- | ---: | ---: | ---: |
| Committee, after costs | £1,118,888 | +11.9% | −12.0% |
| 60/40 benchmark, no costs | £1,119,443 | +11.9% | −12.0% |
| 100% global equity, no costs | £1,144,688 | +14.5% | −22.5% |

**The committee has not beaten anything.** It has held a 60/40 split of global equity and UK gilts
since its first meeting, so it matches the benchmark apart from £493 of trading costs and the growth that money missed (£555 in all). Eleven
quarters would say very little about performance in any case.

The reasoning is the interesting part. In three years the committee:

- turned down index-linked gilts, because its mandate states no liability for them to hedge;
- reviewed a 13.4% quarterly *gain* as a volatility alarm, because its rule did not say "losses only";
- found that its own equity data left out dividends, and wrote that down rather than restating it;
- fixed a test nine months ahead for switching to short-dated gilts, got a barely positive answer
  (a correlation of +0.009), and voted 3 to 1 to follow the rule anyway;
- was overruled at sign-off, because eight quarters cannot show whether a correlation is positive or
  negative. The rule now uses two years of weekly data and needs a clear answer.

The switch would have been its first change of strategy. The project owner delegated that sign-off to
the AI model that runs the simulation, so no person reviewed it. The model also knows how gilts did
afterwards, and [the decision](logs/2010.md) says so.

Reproduce the table and chart with `python scripts/build_report.py`. The full reasoning, including
dissent, is in [`logs/`](logs/).

## The problem

Backtests of LLM "investors" usually ignore the fact that the model has read the ending. This project
treats that as the main design problem. It asks what an honest process would look like: what the
committee could have known, what it wanted to do, and why it did or did not act.

## How it works

```mermaid
flowchart LR
    A[Set the simulated date] --> B[Portfolio snapshot<br/>from the ledger]
    B --> C[Literature scan<br/>date-capped search]
    C --> D{Trigger fired or<br/>real disagreement?}
    D -- yes --> E[Four-person debate]
    D -- no --> F[Short entry]
    E --> G[Decision]
    F --> G
    G --> H[New strategy?<br/>Write it and test it first]
    H --> I[Log, ledger and state<br/>committed to git]
    I --> A
```

**The committee** is Portfolio Theory, Risk Management, Macro Research and Behavioural Finance.

**The no-lookahead rules:**

- Paper searches are capped at the simulated date twice: in the API request and again in the code.
- Market data is cut at the simulated date before anything reads it.
- Every source is logged with its publication date. Later material that turns up in a search is left
  out, and the log says so.
- If a member wants to act on news that points the same way as hindsight, the argument is recorded
  and **not acted on**. The portfolio reacts through rules agreed in advance, such as a review after a
  15% fall.

**What can still leak.** The model chooses which true facts from 2008 to look up, and it knows which
ones turned out to matter. The rules narrow that channel but do not close it.

The complete protocol is in [`CLAUDE.md`](CLAUDE.md).

## Tech stack

Python, pandas, quantstats, ChromaDB for searching papers already read, the Semantic Scholar API,
yfinance, pytest, ruff and GitHub Actions. The committee itself runs in Claude Code.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest tests            # no key or network needed
python scripts/build_report.py
```

To run the next meeting:

1. Copy `.env.example` to `.env`. A free Semantic Scholar key is optional, but searches are slow
   without one.
2. Run `python literature/vector_index.py` to rebuild the paper index.
3. Open the folder in Claude Code and ask for the next quarter, for example "Run Q4 2008". It reads
   the protocol and the saved state, and commits the result.

## Limitations

- **Hindsight**, as above. It affects every decision in the log.
- **The equity series leaves out dividends.** It was labelled as total return until the third
  quarterly review found the mistake. Equity is understated by about 2 percentage points a year in the
  portfolio and in both benchmarks.
- The first quarter of 2008 was not measured, so the record starts on 31 March 2008.
- Trading costs (0.10% per trade) apply from 30 September 2008. Earlier meetings were not restated.
- Tax is ignored, and equity is not hedged against currency moves.
- The gilt fund holds long-dated bonds, because no short-dated fund existed until April 2009.
- One model plays all four members, so their disagreements are not independent opinions.

## Roadmap

- Run more quarters, one meeting at a time.
- Decide whether to move to an equity series that includes dividends.

## Credits and licence

Built by Gabriel Singleton with help from AI coding tools. Prices come from Yahoo Finance: the MSCI World price index,
the pound-dollar rate, and the iShares gilt funds IGLT and IGLS. Only calculated returns are stored here, not prices.
Paper details come from [Semantic Scholar](https://www.semanticscholar.org/). The code is under the [MIT licence](LICENSE).
