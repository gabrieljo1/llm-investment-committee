"""The stock-bond correlation trigger defined on 2008-03-31."""

from datetime import date

import pandas as pd
import pytest

from engine.triggers import stock_bond_correlation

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
