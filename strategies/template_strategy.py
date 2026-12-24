"""
Template for a committee-authored strategy.

Copy this file, rename it (e.g. global_equity_gilt_strategy.py), and implement
generate_weights(). Every strategy in this folder must follow this interface
so the engine can combine them and the tests can validate them uniformly.

NO-LOOKAHEAD RULE: `price_history` must only ever contain rows with
date <= current_date. If you write code that reaches for anything dated
later, the tests should catch it — but review this yourself before it's
approved, since it's the one bug that can silently invalidate the whole run.
"""

from datetime import date

import pandas as pd

STRATEGY_NAME = "template_strategy"          # rename per strategy
INTRODUCED_DATE = "2008-01-01"                # date the committee approved this
RESEARCH_BASIS = "e.g. Markowitz (1952), MPT"  # cite the real research grounding it


def generate_weights(current_date: date, price_history: pd.DataFrame) -> dict:
    """
    Args:
        current_date: the current simulated date (inclusive upper bound on data used)
        price_history: DataFrame of available benchmark/asset returns, columns =
                        asset names, index = date, containing ONLY rows with
                        date <= current_date

    Returns:
        dict mapping asset name -> weight (floats summing to ~1.0)

    Example:
        return {"global_equity": 0.7, "uk_gilts_all_stocks": 0.3}
    """
    # Defensive check — fail loudly rather than silently leak future data.
    assert price_history.index.max() <= pd.Timestamp(current_date), (
        f"{STRATEGY_NAME}: price_history contains data after current_date "
        f"({price_history.index.max()} > {current_date}) — lookahead violation."
    )

    raise NotImplementedError("Copy this template and implement generate_weights().")
