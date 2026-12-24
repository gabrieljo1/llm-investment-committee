"""
Combines active strategies into a single portfolio and computes performance.

Not a strategy itself — this just: loads data/, calls each active strategy's
generate_weights() for the current date, blends them by the strategy-level
weights the committee has assigned, applies the resulting asset weights to
realized returns, charges transaction costs on the rebalancing trade, and
updates portfolio value + drawdown.

Run per checkpoint, after any new strategy has passed its tests.

Transaction costs apply from the 2008-09-30 checkpoint forward; earlier
checkpoints ran under the original "fees ignored" assumption and are not
restated. See the Transaction Costs section of CLAUDE.md.
"""

import json
from datetime import date
from pathlib import Path

import pandas as pd

from engine.history import append_history, compute_drawdown_stats

DATA_DIR = Path(__file__).parent.parent / "data"
STATE_PATH = Path(__file__).parent.parent / "state" / "portfolio_state.json"

# ---------------------------------------------------------------------------
# Transaction costs
# ---------------------------------------------------------------------------
# Cost charged on each leg of a trade, in basis points of that leg's notional.
# A rebalance that sells one asset to buy another is TWO legs and is charged
# twice — see `rebalance_turnover`, which sums |weight change| across all assets
# and so counts both sides naturally.
#
# 10bps is a deliberately round, conservative blend of the two things a UK
# retail GIA investor actually pays on a liquid LSE-listed ETF:
#
#   ~5bps  half the bid-ask spread. Round-trip spreads on UK-listed ETFs run
#          roughly 0.02%-0.30%, so ~10bps round trip / ~5bps per leg is mid-range
#          for a large, liquid fund.
#   ~5bps  flat per-deal commission, amortised. UK platforms charge a flat fee
#          per deal (Hargreaves Lansdown £3.95-£6.95, Vanguard £7.50 to deal at
#          a live quote), which is ~5bps on a ~£15k trade.
#
# UK-domiciled ETFs are exempt from the 0.5% Stamp Duty Reserve Tax that applies
# to ordinary UK share purchases, so no stamp duty is modelled.
#
# Sources (retrieved 2026-08-26): hl.co.uk/shares/exchange-traded-funds-etfs;
# im.natixis.com "Assessing ETF cost: Understanding the bid/ask spread";
# uktaxdrag.co.uk ETF cost comparison.
#
# TWO LIMITATIONS, both of which make this a model rather than a measurement:
#
# 1. A pure-bps model cannot represent a FLAT per-deal commission. The flat fee
#    dominates on small trades and vanishes on large ones, so 10bps understates
#    the cost of a small rebalance and overstates a large one. On the £6,740
#    trade at the 2008-06-30 checkpoint, a £7.50 commission alone would have
#    been ~11bps before any spread.
# 2. The figures above are contemporary. Real UK retail dealing in 2008 was
#    dearer — higher flat commissions, wider ETF spreads, less competition — so
#    applying them to 2008-era trades is optimistic. This is a known bias in the
#    conservative direction for reported performance, not a neutral assumption.
FEE_BPS = 10.0

# The fee model takes effect from this checkpoint forward. Earlier checkpoints
# (2008-01-01, 2008-03-31, 2008-06-30) were run under the original "fees
# ignored" assumption and are NOT retroactively restated — see CLAUDE.md. Their
# ledger rows carry an empty `fees_gbp`, which means "no fee model in force" and
# is deliberately distinct from 0.00, which means "model in force, nothing traded".
FEE_MODEL_EFFECTIVE_FROM = date(2008, 9, 30)


def drifted_weights(start_weights: dict, returns_row) -> dict:
    """
    Weights after one period's returns, before any rebalancing.

    `returns_row` may be a dict or a pandas Series; assets absent from it are
    treated as having returned zero.
    """
    grown = {a: w * (1.0 + float(returns_row.get(a, 0.0))) for a, w in start_weights.items()}
    total = sum(grown.values())
    if total <= 0:
        return dict(start_weights)
    return {a: v / total for a, v in grown.items()}


def rebalance_turnover(current_weights: dict, target_weights: dict) -> float:
    """
    Total notional traded to move from `current_weights` to `target_weights`,
    as a fraction of portfolio value.

    Summing |Δweight| across every asset counts BOTH legs of a switch: selling
    0.70pp of equity to buy 0.70pp of gilts is turnover of 0.0140, not 0.0070.
    That is the intended reading — each leg is a separate trade and is charged.
    """
    assets = set(current_weights) | set(target_weights)
    return sum(
        abs(float(target_weights.get(a, 0.0)) - float(current_weights.get(a, 0.0)))
        for a in assets
    )


def transaction_cost(portfolio_value: float, turnover: float, fee_bps: float | None = None) -> float:
    """Cash cost of trading `turnover` (as a fraction of value) at `fee_bps` per leg."""
    bps = FEE_BPS if fee_bps is None else fee_bps
    return portfolio_value * turnover * bps / 10_000.0


def compute_rebalance_cost(portfolio_value: float, start_weights: dict, returns_row,
                           target_weights: dict, fee_bps: float | None = None) -> dict:
    """
    Everything a checkpoint needs to execute and audit one rebalance.

    `portfolio_value` is the value AFTER the period's return and BEFORE fees —
    fees are charged on the trade, so they come out of the post-return value.

    Returns drifted weights, turnover, the per-asset signed trades in GBP
    (negative = sell), and the total fee. A zero-drift quarter yields zero
    turnover and therefore a zero fee, with no special-casing.
    """
    drifted = drifted_weights(start_weights, returns_row)
    turnover = rebalance_turnover(drifted, target_weights)
    trades = {
        a: portfolio_value * (float(target_weights.get(a, 0.0)) - float(drifted.get(a, 0.0)))
        for a in set(drifted) | set(target_weights)
    }
    return {
        "drifted_weights": drifted,
        "turnover": turnover,
        "trades_gbp": trades,
        "fees_gbp": transaction_cost(portfolio_value, turnover, fee_bps),
    }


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


def apply_period_return(state: dict, period_return: float, as_of: date, note: str = "",
                        fees_gbp: float | None = None) -> dict:
    """
    Update value, peak, and drawdown after one period's realized portfolio return.

    The new checkpoint is appended to the history ledger (`state/history.csv`),
    and peak/drawdown are then read back from it via quantstats rather than
    tracked incrementally in the state dict. That makes the ledger the single
    source of truth for the run's shape, with hot state acting as a cache of
    its latest values — so the two cannot drift apart.

    `fees_gbp` is transaction cost for this checkpoint's rebalance, deducted from
    the post-return value. Pass `None` (the default) to record that no fee model
    was in force — that is what the pre-2008-09-30 checkpoints did, and it is
    deliberately distinct from passing 0.0, which records a modelled quarter in
    which nothing was traded.
    """
    gross_value = state["current_value_gbp"] * (1 + period_return)
    new_value = gross_value - (fees_gbp or 0.0)

    append_history({
        "date": as_of.isoformat(),
        "value_gbp": round(new_value, 2),
        "allocation": state["current_allocation"],
        "note": note,
        "fees_gbp": fees_gbp,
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
