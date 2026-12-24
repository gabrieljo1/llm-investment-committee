"""
Candidate: 60/40 global equity / SHORT-DATED UK gilts, rebalanced quarterly.

NOT LIVE. Put to a vote on 2010-03-31 and waiting for sign-off; see logs/2010.md.

It differs from strategic_asset_allocation in one respect: the gilt sleeve holds
0-5 year gilts in place of gilts of every maturity. The weights are fixed and use
no estimates, for the reasons given in that module.
"""

from datetime import date

import pandas as pd

STRATEGY_NAME = "short_gilt_allocation"
INTRODUCED_DATE = "2010-03-31"
RESEARCH_BASIS = (
    "Ilmanen (2003); Baur & Lucey (2006); Andersson, Krylova & Vahamaa (2008); "
    "Yang, Zhou & Wang (2009); DeMiguel, Garlappi & Uppal (2009)"
)

TARGET_WEIGHTS = {"global_equity": 0.60, "uk_gilts_short_dated": 0.40}


def generate_weights(current_date: date, price_history: pd.DataFrame) -> dict:
    """Return the fixed target weights, once every asset has data at `current_date`."""
    if len(price_history) and price_history.index.max() > pd.Timestamp(current_date):
        raise ValueError(f"{STRATEGY_NAME}: price_history runs past {current_date} (lookahead)")
    missing = [a for a in TARGET_WEIGHTS if a not in price_history or price_history[a].dropna().empty]
    if missing:
        raise ValueError(f"{STRATEGY_NAME}: no data for {missing} at {current_date}")
    return dict(TARGET_WEIGHTS)
