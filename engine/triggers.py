"""Review triggers that need a calculation. Definitions live in state/portfolio_state.json."""

import math
from datetime import date
from typing import NamedTuple

import pandas as pd

CORRELATION_QUARTERS = 8
CORRELATION_WEEKS = 104
EXTREME_SDS = 3.0
PAIR = ["global_equity", "uk_gilts_all_stocks"]


def stock_bond_correlation(returns: pd.DataFrame, as_of: date) -> float | None:
    """
    Correlation of equity and gilt returns over the last eight quarters to `as_of`.

    Returns None until eight complete quarters exist. This was the trigger from
    2008-03-31 to 2010-03-31. It is still reported, but it no longer fires anything:
    eight observations cannot tell a positive correlation from a negative one.
    """
    pair = returns.loc[returns.index <= pd.Timestamp(as_of), PAIR].dropna()
    if len(pair) < CORRELATION_QUARTERS:
        return None
    recent = pair.tail(CORRELATION_QUARTERS)
    return float(recent[PAIR[0]].corr(recent[PAIR[1]]))


class CorrelationRange(NamedTuple):
    value: float
    low: float
    high: float
    weeks: int


def fisher_range(r: float, n: int) -> tuple[float, float]:
    """The 95% interval for a correlation of `r` measured on `n` observations (Fisher, 1921)."""
    half_width = 1.96 / math.sqrt(n - 3)
    return math.tanh(math.atanh(r) - half_width), math.tanh(math.atanh(r) + half_width)


def correlation_range(weekly: pd.DataFrame, as_of: date) -> CorrelationRange | None:
    """
    Two-year weekly stock-bond correlation at `as_of`, with its 95% interval.

    The trigger in force since 2010-03-31 fires when `low` is above zero, so that
    the data have to show a positive correlation and not just fail to rule one out.
    """
    pair = weekly.loc[weekly.index <= pd.Timestamp(as_of), PAIR].dropna().tail(CORRELATION_WEEKS)
    if len(pair) < CORRELATION_WEEKS:
        return None
    r = float(pair[PAIR[0]].corr(pair[PAIR[1]]))
    return CorrelationRange(r, *fisher_range(r, len(pair)), len(pair))


def is_extreme_return(quarterly: pd.Series, as_of: date) -> bool | None:
    """
    Whether the latest quarterly return is over three standard deviations from the
    mean of all earlier ones, in either direction. None until eight earlier quarters exist.
    """
    known = quarterly.loc[quarterly.index <= pd.Timestamp(as_of)].dropna()
    earlier = known.iloc[:-1]
    if len(earlier) < CORRELATION_QUARTERS:
        return None
    return bool(abs(known.iloc[-1] - earlier.mean()) > EXTREME_SDS * earlier.std())
