"""The report compares like with like and stops at the simulated date."""

import pandas as pd
import pytest

from engine import portfolio_engine as engine
from engine.history import value_series
from scripts.build_report import build

DATES = pd.to_datetime(["2008-06-30", "2008-09-30"])
RETURNS = pd.DataFrame({"global_equity": [-0.10, 0.10], "uk_gilts_all_stocks": [0.05, 0.0]}, index=DATES)


def test_benchmarks_start_level_and_rebalance_every_quarter():
    ledger = pd.Series([100.0, 90.0, 95.0], index=pd.to_datetime(["2008-03-31"]).append(DATES))
    curves = build(ledger, RETURNS)
    assert curves["60/40 benchmark"].tolist() == pytest.approx([100, 96, 96 * 1.06])
    assert curves["100% global equity"].tolist() == pytest.approx([100, 90, 99])


def test_a_missing_quarter_is_an_error_not_a_gap():
    ledger = pd.Series([100.0, 95.0], index=pd.to_datetime(["2008-03-31", "2008-09-30"]))
    with pytest.raises(ValueError, match="same quarters"):
        build(ledger, RETURNS)


def test_the_real_ledger_agrees_with_the_real_data():
    """While the committee holds 60/40, the gap to the benchmark is trading costs only."""
    as_of = value_series().index[-1].date()
    curves = build(value_series(), engine.load_all_returns(as_of))
    committee, benchmark = curves["Committee, after costs"], curves["60/40 benchmark"]
    early = committee.index <= "2008-09-30"
    assert (benchmark - committee)[early].tolist() == pytest.approx([0, 0, 47.41], abs=0.02)
