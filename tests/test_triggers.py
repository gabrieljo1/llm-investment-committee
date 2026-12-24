"""The stock-bond correlation trigger defined on 2008-03-31."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from engine.triggers import (
    CORRELATION_WEEKS,
    correlation_range,
    fisher_range,
    is_extreme_return,
    stock_bond_correlation,
)

QUARTERS = pd.date_range("2008-06-30", periods=10, freq="QE")
EQUITY = [0.01, -0.02, 0.03, -0.04, 0.05, -0.06, 0.07, -0.08, 0.09, -0.10]


def returns(gilts):
    return pd.DataFrame({"global_equity": EQUITY, "uk_gilts_all_stocks": gilts}, index=QUARTERS)


def test_not_computable_before_eight_quarters():
    data = returns([-x for x in EQUITY])
    assert stock_bond_correlation(data, date(2009, 12, 31)) is None
    assert stock_bond_correlation(data, date(2010, 3, 31)) == pytest.approx(-1.0)


def test_only_the_last_eight_quarters_count():
    moves_together_then_opposite = EQUITY[:2] + [-x for x in EQUITY[2:]]
    assert stock_bond_correlation(returns(moves_together_then_opposite), date(2010, 9, 30)) == pytest.approx(-1.0)


def test_later_quarters_are_never_used():
    data = returns([-x for x in EQUITY])
    changed = data.copy()
    changed.loc[changed.index > "2010-03-31", "uk_gilts_all_stocks"] = 9.0
    assert stock_bond_correlation(data, date(2010, 3, 31)) == stock_bond_correlation(changed, date(2010, 3, 31))


def test_a_missing_quarter_does_not_count_as_an_observation():
    data = returns([-x for x in EQUITY])
    data.iloc[3, 1] = None
    assert stock_bond_correlation(data, date(2010, 3, 31)) is None


WEEKS = pd.date_range("2008-04-04", periods=130, freq="W-FRI")


def weekly(strength):
    """Two invented weekly series whose link is set by `strength`."""
    rng = np.random.default_rng(0)
    equity, noise = rng.normal(size=(2, len(WEEKS)))
    gilts = strength * equity + noise
    return pd.DataFrame({"global_equity": equity, "uk_gilts_all_stocks": gilts}, index=WEEKS)


def test_clear_correlation_fires_and_a_weak_one_does_not():
    as_of = date(2010, 9, 24)
    strong, weak = (correlation_range(weekly(s), as_of) for s in (0.8, 0.05))
    assert strong.low > 0
    assert weak.low < 0 < weak.high
    assert strong.weeks == CORRELATION_WEEKS


def test_range_matches_the_textbook_formula():
    # Fisher (1921): r = 0.5 with 104 observations gives roughly 0.34 to 0.63.
    low, high = fisher_range(0.5, 104)
    assert (round(low, 2), round(high, 2)) == (0.34, 0.63)


def test_eight_quarters_at_the_2010_reading_say_nothing():
    low, high = fisher_range(0.009, 8)
    assert low < -0.6 and high > 0.6


def test_range_ignores_later_weeks_and_needs_a_full_window():
    data = weekly(0.8)
    changed = data.copy()
    changed.loc[changed.index > "2010-04-02"] = 9.0
    assert correlation_range(data, date(2010, 4, 2)) == correlation_range(changed, date(2010, 4, 2))
    assert correlation_range(data, date(2009, 12, 31)) is None


def test_extreme_return_needs_eight_earlier_quarters_and_works_both_ways():
    calm = [0.01, -0.01] * 4
    for shock, expected in ((0.2, True), (-0.2, True), (0.015, False)):
        series = pd.Series([*calm, shock], index=pd.date_range("2008-06-30", periods=9, freq="QE"))
        assert is_extreme_return(series, date(2010, 6, 30)) is expected
        assert is_extreme_return(series.iloc[1:], date(2010, 6, 30)) is None
