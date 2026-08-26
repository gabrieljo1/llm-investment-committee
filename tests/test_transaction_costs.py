"""
Tests for the transaction cost model (engine/portfolio_engine.py) and its
audit trail in the ledger (engine/history.py).

These matter because fee drag compounds silently. A model that under-charges by
a few basis points per quarter produces a track record that looks better than
the strategy actually is, and nothing in the log would reveal it — which is
exactly why `fees_gbp` is recorded per checkpoint rather than only folded into
the resulting value.
"""

from datetime import date

import pytest

from engine import history as hist
from engine.portfolio_engine import (
    FEE_BPS,
    apply_period_return,
    compute_rebalance_cost,
    drifted_weights,
    rebalance_turnover,
    transaction_cost,
)

TARGET = {"global_equity": 0.6, "uk_gilts_all_stocks": 0.4}


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    """Point the ledger at a temp file so tests never touch state/history.csv."""
    path = tmp_path / "history.csv"
    monkeypatch.setattr(hist, "HISTORY_PATH", path)
    return path


def _state(value=1_000_000.0):
    return {"current_value_gbp": value, "current_allocation": dict(TARGET)}


# --- the arithmetic --------------------------------------------------------

def test_drifted_weights_match_hand_computed_values():
    """
    Equity 0.6 grows by -2%, gilts 0.4 by -6%:
        equity 0.6 * 0.98 = 0.5880
        gilts  0.4 * 0.94 = 0.3760
        total             = 0.9640
    """
    drifted = drifted_weights(TARGET, {"global_equity": -0.02, "uk_gilts_all_stocks": -0.06})
    assert drifted["global_equity"] == pytest.approx(0.5880 / 0.9640)
    assert drifted["uk_gilts_all_stocks"] == pytest.approx(0.3760 / 0.9640)
    assert sum(drifted.values()) == pytest.approx(1.0)


def test_turnover_counts_both_legs():
    """
    Selling 1pp of equity to buy 1pp of gilts is two trades, so turnover is
    0.02 — not 0.01. This is the property the fee model depends on.
    """
    current = {"global_equity": 0.61, "uk_gilts_all_stocks": 0.39}
    assert rebalance_turnover(current, TARGET) == pytest.approx(0.02)


def test_no_drift_means_no_turnover_and_no_fee():
    """A quarter needing no trade must cost nothing, with no special-casing."""
    assert rebalance_turnover(dict(TARGET), TARGET) == pytest.approx(0.0)
    assert transaction_cost(1_000_000.0, 0.0) == pytest.approx(0.0)

    cost = compute_rebalance_cost(1_000_000.0, TARGET, {"global_equity": 0.0,
                                                        "uk_gilts_all_stocks": 0.0}, TARGET)
    assert cost["turnover"] == pytest.approx(0.0)
    assert cost["fees_gbp"] == pytest.approx(0.0)


def test_equal_returns_do_not_drift_and_so_cost_nothing():
    """
    Both sleeves returning the same amount leaves weights untouched, however
    large the move. Pins that the fee tracks *drift*, not volatility.
    """
    cost = compute_rebalance_cost(1_000_000.0, TARGET,
                                  {"global_equity": -0.25, "uk_gilts_all_stocks": -0.25}, TARGET)
    assert cost["turnover"] == pytest.approx(0.0, abs=1e-12)
    assert cost["fees_gbp"] == pytest.approx(0.0, abs=1e-9)


def test_transaction_cost_uses_fee_bps():
    """£1m at 2% turnover and 10bps = 1_000_000 * 0.02 * 0.001 = £20."""
    assert transaction_cost(1_000_000.0, 0.02, fee_bps=10.0) == pytest.approx(20.0)
    assert transaction_cost(1_000_000.0, 0.02, fee_bps=0.0) == pytest.approx(0.0)
    # Default picks up the module constant rather than a hard-coded number.
    assert transaction_cost(1_000_000.0, 0.02) == pytest.approx(1_000_000.0 * 0.02 * FEE_BPS / 10_000)


def test_compute_rebalance_cost_trades_net_to_zero():
    """A rebalance is funded from within the portfolio: sells must fund buys."""
    cost = compute_rebalance_cost(959_911.71, TARGET,
                                  {"global_equity": -0.028855, "uk_gilts_all_stocks": -0.056938},
                                  TARGET)
    assert sum(cost["trades_gbp"].values()) == pytest.approx(0.0, abs=1e-6)
    assert cost["trades_gbp"]["global_equity"] < 0, "equity fell less, so it is sold"
    assert cost["trades_gbp"]["uk_gilts_all_stocks"] > 0


# --- deduction from portfolio value ---------------------------------------

def test_fee_is_deducted_from_portfolio_value(ledger):
    """The headline requirement: the fee actually leaves the portfolio."""
    state = apply_period_return(_state(1_000_000.0), 0.0, date(2008, 9, 30),
                                note="", fees_gbp=250.0)
    assert state["current_value_gbp"] == pytest.approx(999_750.0)


def test_fee_is_deducted_after_the_period_return(ledger):
    """
    Order matters: fees are charged on the trade, which happens at the
    checkpoint, so they come out of the POST-return value. A -10% quarter on
    £1m with a £100 fee is 900_000 - 100, not (1_000_000 - 100) * 0.9.
    """
    state = apply_period_return(_state(1_000_000.0), -0.10, date(2008, 9, 30),
                                note="", fees_gbp=100.0)
    assert state["current_value_gbp"] == pytest.approx(899_900.0)


def test_zero_fee_leaves_value_untouched(ledger):
    state = apply_period_return(_state(1_000_000.0), 0.0, date(2008, 9, 30),
                                note="", fees_gbp=0.0)
    assert state["current_value_gbp"] == pytest.approx(1_000_000.0)


def test_absent_fee_model_leaves_value_untouched(ledger):
    """fees_gbp=None is the pre-2008-09-30 behaviour and must not deduct."""
    state = apply_period_return(_state(1_000_000.0), 0.0, date(2008, 9, 30), note="")
    assert state["current_value_gbp"] == pytest.approx(1_000_000.0)


# --- the audit trail -------------------------------------------------------

def test_fee_is_logged_to_history_csv(ledger):
    apply_period_return(_state(1_000_000.0), 0.0, date(2008, 9, 30), note="q3",
                        fees_gbp=134.80)

    df = hist.load_history()
    assert float(df["fees_gbp"].iloc[-1]) == pytest.approx(134.80)
    assert "fees_gbp" in ledger.read_text(encoding="utf-8").splitlines()[0]


def test_unmodelled_and_zero_fees_are_distinguishable_in_the_ledger(ledger):
    """
    "" means no fee model was in force; 0.00 means the model ran and nothing
    traded. Collapsing the two would claim the early checkpoints traded free.
    """
    hist.append_history({"date": "2008-06-30", "value_gbp": 1_000.0, "allocation": {},
                         "note": "pre-model", "fees_gbp": None})
    hist.append_history({"date": "2008-09-30", "value_gbp": 1_000.0, "allocation": {},
                         "note": "modelled, no trade", "fees_gbp": 0.0})

    raw = [line.split(",")[-1] for line in ledger.read_text(encoding="utf-8").strip().splitlines()[1:]]
    assert raw[0] == "", "no fee model in force must be empty, not 0.0"
    assert raw[1] == "0.0"

    df = hist.load_history()
    assert df["fees_gbp"].isna().iloc[0], "unmodelled must load as NA, not 0.0"
    assert float(df["fees_gbp"].iloc[1]) == pytest.approx(0.0)


def test_total_fees_paid_sums_only_modelled_checkpoints(ledger):
    for fee in (None, 0.0, 100.0, 50.5):
        hist.append_history({"date": "2008-09-30", "value_gbp": 1_000.0, "allocation": {},
                             "note": "", "fees_gbp": fee})
    assert hist.total_fees_paid() == pytest.approx(150.5)


def test_total_fees_paid_on_empty_ledger_is_zero(ledger):
    assert hist.total_fees_paid() == pytest.approx(0.0)


def test_stats_expose_cumulative_fee_drag(ledger):
    hist.append_history({"date": "2008-06-30", "value_gbp": 1_000_000.0, "allocation": {},
                         "note": "", "fees_gbp": None})
    hist.append_history({"date": "2008-09-30", "value_gbp": 900_000.0, "allocation": {},
                         "note": "", "fees_gbp": 134.80})

    stats = hist.compute_drawdown_stats()
    assert stats["total_fees_gbp"] == pytest.approx(134.80)
    for key, value in stats.items():
        assert isinstance(value, (int, float, type(None))), f"{key} must stay a scalar"


# --- end to end ------------------------------------------------------------

def test_rebalance_cost_flows_through_to_value_and_ledger(ledger):
    """
    One full checkpoint: return applied, drift computed, both legs charged, fee
    deducted and recorded. Verified against arithmetic done by hand.
    """
    returns = {"global_equity": -0.02, "uk_gilts_all_stocks": -0.06}
    period_return = 0.6 * -0.02 + 0.4 * -0.06          # -3.6%
    gross = 1_000_000.0 * (1 + period_return)          # 964,000

    cost = compute_rebalance_cost(gross, TARGET, returns, TARGET, fee_bps=10.0)

    # drifted equity = 0.588/0.964; turnover counts both legs
    expected_turnover = 2 * abs(0.6 - 0.5880 / 0.9640)
    assert cost["turnover"] == pytest.approx(expected_turnover)
    assert cost["fees_gbp"] == pytest.approx(gross * expected_turnover * 0.001)

    state = apply_period_return(_state(1_000_000.0), period_return, date(2008, 9, 30),
                                note="q3", fees_gbp=cost["fees_gbp"])

    assert state["current_value_gbp"] == pytest.approx(gross - cost["fees_gbp"])
    assert hist.total_fees_paid() == pytest.approx(round(cost["fees_gbp"], 2))
