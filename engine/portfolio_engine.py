"""
Combines active strategies into a single portfolio and computes performance.

Not a strategy itself — this just: loads data/, calls each active strategy's
generate_weights() for the current date, blends them by the strategy-level
weights the committee has assigned, applies the resulting asset weights to
realized returns, and updates portfolio value + drawdown.

Run per checkpoint, after any new strategy has passed its tests.
"""

import json
import pandas as pd
from pathlib import Path
from datetime import date

from engine.history import append_history, compute_drawdown_stats

DATA_DIR = Path(__file__).parent.parent / "data"
STATE_PATH = Path(__file__).parent.parent / "state" / "portfolio_state.json"


def load_all_returns(as_of: date) -> pd.DataFrame:
    """Load every CSV in data/, trimmed to rows on or before `as_of`.
    Column name = filename stem (e.g. global_equity.csv -> 'global_equity')."""
    frames = {}
    for csv_path in DATA_DIR.glob("*.csv"):
        df = pd.read_csv(csv_path, parse_dates=["date"]).set_index("date")
        df = df[df.index <= pd.Timestamp(as_of)]
        frames[csv_path.stem] = df["total_return"]
    if not frames:
        return pd.DataFrame()
    return pd.DataFrame(frames)


def load_state() -> dict:
    with open(STATE_PATH) as f:
        return json.load(f)


def save_state(state: dict) -> None:
    with open(STATE_PATH, "w") as f:
        json.dump(state, f, indent=2)


def combine_strategy_weights(strategy_layer_weights: dict, asset_weights_per_strategy: dict) -> dict:
    """
    strategy_layer_weights: {strategy_name: weight_of_this_strategy_in_overall_portfolio}
    asset_weights_per_strategy: {strategy_name: {asset: weight_within_strategy}}

    Returns blended {asset: overall_weight}, summed across strategies.
    """
    combined = {}
    for strat_name, strat_weight in strategy_layer_weights.items():
        for asset, asset_weight in asset_weights_per_strategy.get(strat_name, {}).items():
            combined[asset] = combined.get(asset, 0.0) + strat_weight * asset_weight
    total = sum(combined.values())
    if total > 0:
        combined = {k: v / total for k, v in combined.items()}
    return combined


def apply_period_return(state: dict, period_return: float, as_of: date, note: str = "") -> dict:
    """
    Update value, peak, and drawdown after one period's realized portfolio return.

    The new checkpoint is appended to the history ledger (`state/history.csv`),
    and peak/drawdown are then read back from it via quantstats rather than
    tracked incrementally in the state dict. That makes the ledger the single
    source of truth for the run's shape, with hot state acting as a cache of
    its latest values — so the two cannot drift apart.
    """
    new_value = state["current_value_gbp"] * (1 + period_return)

    append_history({
        "date": as_of.isoformat(),
        "value_gbp": round(new_value, 2),
        "allocation": state["current_allocation"],
        "note": note,
    })

    stats = compute_drawdown_stats()
    state["current_value_gbp"] = new_value
    state["peak_value_gbp"] = stats["peak_value_gbp"]
    state["current_drawdown_pct"] = stats["current_drawdown_pct"]
    return state


def portfolio_period_return(returns_row: pd.Series, weights: dict) -> float:
    """Weighted return for one period given asset weights."""
    return sum(returns_row.get(asset, 0.0) * w for asset, w in weights.items())


if __name__ == "__main__":
    # Quick sanity check when run directly — not the main simulation loop,
    # that lives in whatever script/session drives each checkpoint.
    state = load_state()
    print(f"Current simulated date: {state['current_simulated_date']}")
    print(f"Allocation: {state['current_allocation']}")
    print(f"Active strategies: {state['active_strategies']}")
    print()
    # Numbers come from the ledger, never the ledger itself.
    for key, value in compute_drawdown_stats().items():
        print(f"  {key}: {value}")
