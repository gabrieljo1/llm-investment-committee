"""
Template test file. Copy per strategy alongside the strategy module.
"""

import pandas as pd
import pytest
from datetime import date


# from strategies.your_strategy_name import generate_weights


def make_dummy_history(end_date: str, assets=("global_equity", "uk_gilts_all_stocks")):
    dates = pd.date_range("2000-01-01", end_date, freq="QE")
    data = {a: [0.01] * len(dates) for a in assets}
    return pd.DataFrame(data, index=dates)


def test_weights_are_valid():
    """Weights must be non-negative and sum to ~1."""
    history = make_dummy_history("2000-12-31")
    # weights = generate_weights(date(2000, 12, 31), history)
    # assert all(w >= 0 for w in weights.values())
    # assert abs(sum(weights.values()) - 1.0) < 1e-6
    pytest.skip("Implement once the strategy module is written.")


def test_no_lookahead_violation():
    """Passing data that includes rows after current_date should be rejected."""
    history = make_dummy_history("2001-12-31")  # includes 2001 data
    current_date = date(2000, 12, 31)            # but we're only "at" end of 2000
    # with pytest.raises(AssertionError):
    #     generate_weights(current_date, history)
    pytest.skip("Implement once the strategy module is written.")


def test_runs_on_minimal_history():
    """Should not error even with the minimum viable amount of history."""
    history = make_dummy_history("2000-03-31")
    # generate_weights(date(2000, 3, 31), history)
    pytest.skip("Implement once the strategy module is written.")
