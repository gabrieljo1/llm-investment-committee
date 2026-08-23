"""
Strategic Asset Allocation — fixed 60/40 global equity / UK gilts, rebalanced quarterly.

Approved at the 2008-01-01 committee meeting as the portfolio's founding strategy.

WHY A FIXED, PARAMETER-FREE ALLOCATION:
At the point this was written the committee had ZERO rows of return history
(data/ begins later), so every input to a mean-variance optimizer — expected
returns, variances, covariances — would have been invented rather than
estimated. The pre-2008 estimation-error literature says that is precisely the
regime where optimization destroys value:

  - Michaud & Ma (1998), Michaud & Michaud (2007): MV optimizers are "error
    maximizers" — they load onto whichever asset has the most overstated mean.
  - DeMiguel, Garlappi & Uppal (2005), "How Inefficient is the 1/N
    Asset-Allocation Strategy?": simple fixed weights beat sample-based
    optimal policies out of sample unless the estimation window is implausibly
    long.
  - Simaan (1997), Kondor/Pafka/Nagy (2006): estimation risk dominates model
    choice at short samples.

So the strategy deliberately has no estimated parameters and no free knobs.
It cannot overfit because it never looks at the data. `price_history` is
accepted only to satisfy the engine interface and to run the lookahead guard.

WHY 60/40 SPECIFICALLY:
  - Markowitz (1952): hold imperfectly correlated assets, not the single
    highest-expected-return one.
  - Sharpe (1964) two-fund separation: mix the broad risky portfolio with a
    safer asset according to risk tolerance rather than picking within it.
  - Black & Litterman (1992): absent a genuine view, anchor on the neutral
    institutional prior instead of expressing an untested opinion.
  - Kahneman & Tversky (1979) + Shiller (1981): loss aversion and equity's
    excess volatility mean the binding constraint is the drawdown the
    committee can hold through without capitulating, not the theoretical
    long-horizon optimum. The 40% gilt sleeve is that behavioral buffer.

The quarterly rebalance back to target is itself the active ingredient: it
mechanically trims what has risen and adds to what has fallen, enforcing
discipline against the drift documented in De Bondt & Thaler (1985).

NO-LOOKAHEAD: this strategy reads no data at all, so it cannot leak future
information. The guard below is retained as defense in depth for the case
where a later committee makes it data-dependent.
"""

from datetime import date

import pandas as pd

STRATEGY_NAME = "strategic_asset_allocation"
INTRODUCED_DATE = "2008-01-01"
RESEARCH_BASIS = (
    "Markowitz (1952); Sharpe (1964); Kahneman & Tversky (1979); Shiller (1981); "
    "Black & Litterman (1992); Simaan (1997); Michaud & Ma (1998); "
    "DeMiguel, Garlappi & Uppal (2005); Kondor, Pafka & Nagy (2006); "
    "Michaud & Michaud (2007)"
)

# The committee's strategic target. Changing these numbers is a committee
# decision that requires a new checkpoint entry in logs/, not a code tweak.
TARGET_WEIGHTS = {
    "global_equity": 0.60,
    "uk_gilts_all_stocks": 0.40,
}

# Risk Management's condition for approval: no single asset class may carry
# more than 70% of the portfolio without an explicit committee override.
MAX_SINGLE_ASSET_WEIGHT = 0.70


def generate_weights(current_date: date, price_history: pd.DataFrame) -> dict:
    """
    Args:
        current_date: the current simulated date (inclusive upper bound on data used)
        price_history: available asset returns, index = date, columns = asset
                       names. May legitimately be EMPTY — that was the state at
                       this strategy's 2008-01-01 introduction — in which case
                       the full target allocation is returned unchanged.

    Returns:
        dict mapping asset name -> weight, non-negative and summing to 1.0.
    """
    # Defensive check — fail loudly rather than silently leak future data.
    # Guarded for the empty case, where .max() is NaT and every comparison is False.
    if len(price_history.index) > 0:
        assert price_history.index.max() <= pd.Timestamp(current_date), (
            f"{STRATEGY_NAME}: price_history contains data after current_date "
            f"({price_history.index.max()} > {current_date}) — lookahead violation."
        )

    # If a target asset has no data series yet, drop it and renormalize across
    # what actually exists, so the strategy degrades gracefully rather than
    # silently allocating to something the portfolio cannot hold.
    if len(price_history.columns) > 0:
        available = {
            asset: w
            for asset, w in TARGET_WEIGHTS.items()
            if asset in price_history.columns
        }
    else:
        available = dict(TARGET_WEIGHTS)

    if not available:
        raise ValueError(
            f"{STRATEGY_NAME}: none of the target assets {list(TARGET_WEIGHTS)} "
            f"are present in price_history columns {list(price_history.columns)}."
        )

    total = sum(available.values())
    weights = {asset: w / total for asset, w in available.items()}

    breach = {a: w for a, w in weights.items() if w > MAX_SINGLE_ASSET_WEIGHT + 1e-9}
    if breach:
        raise ValueError(
            f"{STRATEGY_NAME}: position limit breached — {breach} exceeds "
            f"MAX_SINGLE_ASSET_WEIGHT={MAX_SINGLE_ASSET_WEIGHT}. Requires an "
            f"explicit committee override logged at a checkpoint."
        )

    return weights
