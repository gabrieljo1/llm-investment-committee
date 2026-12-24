"""Review triggers that need a calculation. Definitions live in state/portfolio_state.json."""

from datetime import date

import pandas as pd

CORRELATION_QUARTERS = 8


def stock_bond_correlation(returns: pd.DataFrame, as_of: date) -> float | None:
    """
    Correlation of equity and gilt returns over the last eight quarters to `as_of`.

    Returns None until eight complete quarters exist. The trigger defined on
    2008-03-31 fires when this is above zero.
    """
    pair = returns.loc[returns.index <= pd.Timestamp(as_of), ["global_equity", "uk_gilts_all_stocks"]].dropna()
    if len(pair) < CORRELATION_QUARTERS:
        return None
    recent = pair.tail(CORRELATION_QUARTERS)
    return float(recent["global_equity"].corr(recent["uk_gilts_all_stocks"]))
