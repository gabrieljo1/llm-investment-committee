"""
Tests for the split-out history ledger (engine/history.py) and the quantstats
adapter behind it (engine/stats.py).

These matter because every future checkpoint's reported drawdown comes through
here. A silent error in this path would produce governance log entries that
read as authoritative and are wrong.
"""

import json

import pandas as pd
import pytest

from engine import history as hist
from engine.stats import benchmark_summary, performance_summary, values_to_returns


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    """Point the ledger at a temp file so tests never touch state/history.csv."""
    path = tmp_path / "history.csv"
    monkeypatch.setattr(hist, "HISTORY_PATH", path)
    return path


def test_append_creates_header_once(ledger):
    hist.append_history({"date": "2008-01-01", "value_gbp": 1_000_000, "allocation": {}, "note": "a"})
    hist.append_history({"date": "2008-03-31", "value_gbp": 990_000, "allocation": {}, "note": "b"})

    lines = ledger.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0] == "date,value_gbp,allocation,note,fees_gbp"
    assert len(lines) == 3, "header must be written once, not per append"


def test_round_trip_preserves_commas_and_quotes(ledger):
    """
    Notes are prose full of commas and the allocation is JSON full of quotes.
    If CSV quoting were wrong the ledger would corrupt silently, so pin it.
    """
    note = 'Committee decided X, then Y; Macro dissented, citing "funding stress".'
    alloc = {"global_equity": 0.6, "uk_gilts_all_stocks": 0.4}
    hist.append_history({"date": "2008-01-01", "value_gbp": 1_000_000, "allocation": alloc, "note": note})

    df = hist.load_history()
    assert len(df) == 1
    assert df["allocation"].iloc[0] == alloc
    assert df["note"].iloc[0] == note


def test_allocation_accepts_preserialized_string(ledger):
    hist.append_history(
        {"date": "2008-01-01", "value_gbp": 1_000, "allocation": json.dumps({"a": 1.0}), "note": ""}
    )
    assert hist.load_history()["allocation"].iloc[0] == {"a": 1.0}


def test_append_rejects_incomplete_entry(ledger):
    with pytest.raises(ValueError, match="missing required keys"):
        hist.append_history({"date": "2008-01-01", "note": "no value or allocation"})


def test_empty_ledger_does_not_crash(ledger):
    """The ledger may not exist yet — that is a normal state, not an error."""
    assert hist.load_history().empty
    assert hist.recent() == []
    stats = hist.compute_drawdown_stats()
    assert stats["n_observations"] == 0
    assert stats["current_drawdown_pct"] == 0.0


def test_single_row_ledger_does_not_crash(ledger):
    """Day 1: one checkpoint, no return periods, no computable volatility."""
    hist.append_history({"date": "2008-01-01", "value_gbp": 1_000_000, "allocation": {}, "note": ""})
    stats = hist.compute_drawdown_stats()
    assert stats["n_observations"] == 1
    assert stats["current_value_gbp"] == 1_000_000
    assert stats["current_drawdown_pct"] == 0.0
    assert stats["annualized_volatility_pct"] is None


def test_recent_limits_rows_and_truncates_notes(ledger):
    for i in range(6):
        hist.append_history(
            {"date": f"2008-0{i + 1}-01", "value_gbp": 1_000 + i, "allocation": {}, "note": "x" * 500}
        )
    rows = hist.recent(2)
    assert len(rows) == 2
    assert rows[-1]["value_gbp"] == 1_005, "recent() must return the newest rows"
    assert len(rows[0]["note"]) <= 200, "notes must be truncated to bound context cost"


def test_drawdown_matches_hand_computed_values(ledger):
    """
    Peak 120, trough 90, recovering to 110:
      max drawdown  = (90 - 120) / 120 = -25%
      current       = (110 - 120) / 120 = -8.33%
    Pins the quantstats adapter against arithmetic we can verify by hand.
    """
    for date, value in [("2008-01-01", 100), ("2008-03-31", 120), ("2008-06-30", 90), ("2008-09-30", 110)]:
        hist.append_history({"date": date, "value_gbp": value, "allocation": {}, "note": ""})

    stats = hist.compute_drawdown_stats()
    assert stats["max_drawdown_pct"] == pytest.approx(-25.0, abs=0.01)
    assert stats["current_drawdown_pct"] == pytest.approx(-8.33, abs=0.01)
    assert stats["peak_value_gbp"] == 120
    assert stats["current_value_gbp"] == 110
    assert stats["total_return_pct"] == pytest.approx(10.0, abs=0.01)


def test_stats_returns_only_scalars(ledger):
    """
    The whole point of this module is that a checkpoint pays for numbers, not
    for the file. Guard against anyone returning a Series or DataFrame here.
    """
    for i in range(8):
        value = 1000 * (1 + i * 0.1)
        hist.append_history({"date": f"2009-0{i + 1}-01", "value_gbp": value, "allocation": {}, "note": ""})
    for key, value in hist.compute_drawdown_stats().items():
        assert isinstance(value, (int, float, type(None))), f"{key} is {type(value).__name__}, not a scalar"


def test_values_to_returns_drops_the_first_period():
    values = pd.Series([100.0, 110.0, 121.0], index=pd.to_datetime(["2008-01-01", "2008-03-31", "2008-06-30"]))
    returns = values_to_returns(values)
    assert len(returns) == 2
    assert returns.iloc[0] == pytest.approx(0.10)


def test_benchmark_summary_compounds_a_return_series():
    """A `data/` benchmark arrives as returns, not values — check the adapter."""
    returns = pd.Series(
        [0.10, -0.20, 0.10],
        index=pd.to_datetime(["2008-03-31", "2008-06-30", "2008-09-30"]),
    )
    summary = benchmark_summary(returns)
    assert summary["max_drawdown_pct"] == pytest.approx(-20.0, abs=0.01)
    assert summary["total_return_pct"] == pytest.approx(-3.2, abs=0.01)


def test_performance_summary_on_empty_series():
    summary = performance_summary(pd.Series(dtype=float))
    assert summary["n_observations"] == 0
    assert summary["current_value_gbp"] is None
    assert summary["max_drawdown_pct"] == 0.0


def test_two_rows_on_one_date_are_one_observation(ledger):
    """A stub and its review share a date. Counting both would add a fake 0% quarter."""
    for day, value in [("2008-01-01", 100), ("2008-01-01", 100), ("2008-03-31", 100),
                       ("2008-03-31", 100), ("2008-06-30", 96)]:
        hist.append_history({"date": day, "value_gbp": value, "allocation": {}, "note": ""})
    assert hist.value_series().tolist() == [100, 100, 96]
    assert hist.compute_drawdown_stats()["n_return_periods"] == 2
