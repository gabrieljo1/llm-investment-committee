"""Tests for the candidate strategy put to a vote on 2010-03-31."""

from datetime import date

import pandas as pd
import pytest

from engine.portfolio_engine import load_all_returns, load_state
from strategies.short_gilt_allocation import INTRODUCED_DATE, STRATEGY_NAME, TARGET_WEIGHTS, generate_weights

ASSETS = list(TARGET_WEIGHTS)


def history(end, value=0.01):
    dates = pd.date_range("2009-09-30", end, freq="QE")
    return pd.DataFrame({a: value for a in ASSETS}, index=dates)


def test_weights_are_valid_and_within_the_position_limit():
    weights = generate_weights(date(2010, 3, 31), history("2010-03-31"))
    assert sum(weights.values()) == pytest.approx(1.0)
    assert all(0 <= w <= 0.70 for w in weights.values())


def test_no_lookahead_violation():
    with pytest.raises(ValueError, match="lookahead"):
        generate_weights(date(2010, 3, 31), history("2010-06-30"))


def test_weights_do_not_depend_on_the_returns():
    day = date(2010, 3, 31)
    assert generate_weights(day, history(day, -0.5)) == generate_weights(day, history(day, 0.5))


def test_refuses_to_run_before_the_fund_has_data():
    """The fund launched in April 2009, so its first full quarter ended 2009-09-30."""
    with pytest.raises(ValueError, match="no data"):
        generate_weights(date(2009, 6, 30), load_all_returns(date(2009, 6, 30)))


def test_runs_on_the_real_data_at_its_introduction():
    day = date.fromisoformat(INTRODUCED_DATE)
    assert generate_weights(day, load_all_returns(day)) == TARGET_WEIGHTS


def test_is_not_live_without_sign_off():
    """Remove this test when the switch is signed off and adopted."""
    assert STRATEGY_NAME not in load_state()["active_strategies"]
