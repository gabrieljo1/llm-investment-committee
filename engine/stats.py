"""
Performance statistics, delegated to `quantstats`.

The point of this module is that the committee should never hand-roll drawdown
or volatility arithmetic again. Those calculations are easy to get subtly wrong
(annualisation factors, peak tracking across a rebalance, geometric vs.
arithmetic compounding) and every such bug silently corrupts a governance log
entry that reads as authoritative. `quantstats` is the reference implementation;
this module is a thin, well-guarded adapter onto it.

Everything here returns plain scalars or small dicts. Nothing prints a series,
a table, or a file — callers are session contexts where output volume is a real
cost, so the numbers come back and the caller decides what to say.

The portfolio is reviewed quarterly, so all annualisation uses
`PERIODS_PER_YEAR = 4`. If the checkpoint cadence ever changes, change it here
once rather than at each call site.
"""

from __future__ import annotations

import warnings

import pandas as pd

# quantstats pulls in matplotlib and emits deprecation chatter on import; none
# of it is actionable here and it would otherwise land in the session log.
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    import quantstats as qs

PERIODS_PER_YEAR = 4  # quarterly checkpoints


def values_to_returns(values: pd.Series) -> pd.Series:
    """
    Convert a portfolio value series into the period-return series quantstats
    expects. The first observation has no prior point and so yields no return.
    """
    return values.astype(float).pct_change().dropna()


def _safe(fn, default=None):
    """
    quantstats raises or returns NaN on degenerate inputs (a single
    observation, an all-zero series). At the start of the run that is the
    normal state, not an error, so those cases return None and the caller
    reports "not yet meaningful" rather than crashing a checkpoint.
    """
    try:
        result = fn()
    except Exception:
        return default
    if result is None or (isinstance(result, float) and pd.isna(result)):
        return default
    return float(result)


def drawdown_series(returns: pd.Series) -> pd.Series:
    """Drawdown-from-peak at each point, as a decimal (-0.15 = 15% below peak)."""
    if returns.empty:
        return pd.Series(dtype=float)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return qs.stats.to_drawdown_series(returns)


def performance_summary(values: pd.Series) -> dict:
    """
    Full set of headline numbers for a portfolio value series.

    Returns a flat dict of scalars. Percentage fields are in percent (not
    decimals) and rounded for direct use in a log entry; fields that are not
    yet computable from the available history come back as None.
    """
    values = values.astype(float)
    returns = values_to_returns(values)

    summary = {
        "n_observations": int(len(values)),
        "n_return_periods": int(len(returns)),
        "current_value_gbp": round(float(values.iloc[-1]), 2) if len(values) else None,
        "peak_value_gbp": round(float(values.max()), 2) if len(values) else None,
    }

    dd = drawdown_series(returns)
    if len(dd):
        summary["current_drawdown_pct"] = round(float(dd.iloc[-1]) * 100, 2)
        summary["max_drawdown_pct"] = round(float(dd.min()) * 100, 2)
    else:
        # No return periods yet — by definition at par, not in drawdown.
        summary["current_drawdown_pct"] = 0.0
        summary["max_drawdown_pct"] = 0.0

    if len(returns) >= 2:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            vol = _safe(lambda: qs.stats.volatility(returns, periods=PERIODS_PER_YEAR, annualize=True))
            cagr = _safe(lambda: qs.stats.cagr(returns, periods=PERIODS_PER_YEAR))
            sharpe = _safe(lambda: qs.stats.sharpe(returns, periods=PERIODS_PER_YEAR, annualize=True))
            sortino = _safe(lambda: qs.stats.sortino(returns, periods=PERIODS_PER_YEAR, annualize=True))
            total = _safe(lambda: qs.stats.comp(returns))
        summary["annualized_volatility_pct"] = round(vol * 100, 2) if vol is not None else None
        summary["cagr_pct"] = round(cagr * 100, 2) if cagr is not None else None
        summary["sharpe"] = round(sharpe, 3) if sharpe is not None else None
        summary["sortino"] = round(sortino, 3) if sortino is not None else None
        summary["total_return_pct"] = round(total * 100, 2) if total is not None else None
    else:
        for key in ("annualized_volatility_pct", "cagr_pct", "sharpe", "sortino", "total_return_pct"):
            summary[key] = None

    return summary


def benchmark_summary(returns: pd.Series) -> dict:
    """
    Same headline numbers for a raw return series (a `data/` benchmark), for
    the end-of-run comparison against 100% equity / 60-40 / cash.

    Note the base point prepended below. A `data/` series is n *returns*,
    whereas a portfolio ledger is n *values* whose first row is a starting
    level rather than a return. Compounding returns straight to values and
    letting `performance_summary` difference them back would silently discard
    the first period — a benchmark's opening quarter would vanish from every
    comparison. Seeding an explicit 1.0 one period before the first return
    keeps all n periods intact.
    """
    returns = returns.astype(float)
    if returns.empty:
        return performance_summary(pd.Series(dtype=float))

    step = (
        returns.index[1] - returns.index[0]
        if len(returns) >= 2
        else pd.DateOffset(months=12 // PERIODS_PER_YEAR)
    )
    base = pd.Series([1.0], index=[returns.index[0] - step])
    values = pd.concat([base, (1.0 + returns).cumprod()])
    return performance_summary(values)
