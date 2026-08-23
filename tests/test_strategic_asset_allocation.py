"""
Approval gate for strategies/strategic_asset_allocation.py.

Per CLAUDE.md, a strategy only goes into the live weighted combination if
these pass. The critical case here is `test_runs_on_empty_history`: at the
2008-01-01 checkpoint the committee had no return data at all, so a strategy
that needs history to produce weights could not have been deployed.
"""

from datetime import date

import pandas as pd
import pytest

from strategies.strategic_asset_allocation import (
    MAX_SINGLE_ASSET_WEIGHT,
    TARGET_WEIGHTS,
    generate_weights,
)

ASSETS = ("global_equity", "uk_gilts_all_stocks")


def make_dummy_history(end_date: str, assets=ASSETS, value=0.01):
    dates = pd.date_range("2008-01-01", end_date, freq="QE")
    return pd.DataFrame({a: [value] * len(dates) for a in assets}, index=dates)


def make_empty_history(assets=ASSETS):
    """The literal state of data/ as of 2008-01-01: columns exist, no rows."""
    return pd.DataFrame(columns=list(assets), index=pd.DatetimeIndex([]))


def test_weights_are_valid():
    """Weights must be non-negative and sum to ~1."""
    weights = generate_weights(date(2008, 12, 31), make_dummy_history("2008-12-31"))
    assert all(w >= 0 for w in weights.values())
    assert abs(sum(weights.values()) - 1.0) < 1e-9


def test_runs_on_empty_history():
    """The actual 2008-01-01 condition — zero rows of return history."""
    weights = generate_weights(date(2008, 1, 1), make_empty_history())
    assert weights == TARGET_WEIGHTS
    assert abs(sum(weights.values()) - 1.0) < 1e-9


def test_no_lookahead_violation():
    """Passing data that includes rows after current_date must be rejected."""
    history = make_dummy_history("2008-12-31")   # includes Q4 2008
    with pytest.raises(AssertionError, match="lookahead violation"):
        generate_weights(date(2008, 3, 31), history)


def test_no_lookahead_accepts_data_up_to_current_date():
    """Data dated exactly on current_date is legitimate and must be accepted."""
    history = make_dummy_history("2008-12-31")
    weights = generate_weights(date(2008, 12, 31), history)
    assert abs(sum(weights.values()) - 1.0) < 1e-9


def test_runs_on_minimal_history():
    """Should not error with the minimum viable amount of history."""
    generate_weights(date(2008, 3, 31), make_dummy_history("2008-03-31"))


def test_weights_are_independent_of_data():
    """
    This is a fixed strategic allocation with no estimated parameters. Feeding
    it wildly different return histories must not move the weights — that is
    the property which makes it structurally incapable of overfitting or of
    snooping the data it is handed.
    """
    baseline = generate_weights(date(2008, 12, 31), make_dummy_history("2008-12-31"))
    for value in (-0.5, 0.0, 0.5):
        alt = generate_weights(
            date(2008, 12, 31), make_dummy_history("2008-12-31", value=value)
        )
        assert alt == baseline


def test_respects_position_limit():
    """No asset may exceed the committee's position cap."""
    weights = generate_weights(date(2008, 1, 1), make_empty_history())
    assert all(w <= MAX_SINGLE_ASSET_WEIGHT + 1e-9 for w in weights.values())


def test_renormalizes_when_an_asset_series_is_missing():
    """
    If a target asset has no data series, drop it and renormalize rather than
    allocating to something the portfolio cannot actually hold. With only
    gilts present, 0.40 must scale to 1.0 — and that breaches the position
    limit, which the strategy must refuse rather than silently accept.
    """
    gilts_only = make_dummy_history("2008-12-31", assets=("uk_gilts_all_stocks",))
    with pytest.raises(ValueError, match="position limit breached"):
        generate_weights(date(2008, 12, 31), gilts_only)


def test_rejects_history_with_no_target_assets():
    """An unrecognised universe must fail loudly, not return empty weights."""
    unrelated = make_dummy_history("2008-12-31", assets=("some_other_asset",))
    with pytest.raises(ValueError, match="none of the target assets"):
        generate_weights(date(2008, 12, 31), unrelated)


def test_targets_match_available_data_files():
    """
    Every asset the strategy targets must correspond to a real CSV in data/,
    so the live portfolio can actually be implemented.
    """
    from pathlib import Path

    data_dir = Path(__file__).parent.parent / "data"
    available = {p.stem for p in data_dir.glob("*.csv")}
    assert set(TARGET_WEIGHTS) <= available, (
        f"strategy targets {set(TARGET_WEIGHTS) - available} with no data file"
    )
