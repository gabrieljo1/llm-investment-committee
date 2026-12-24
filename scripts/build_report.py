"""
Equity curve and headline numbers for the run so far, against two benchmarks.

    python scripts/build_report.py

Writes docs/equity_curve.png and docs/results.json. Benchmarks use the same
series as the portfolio and stop at the current simulated date, so the report
never shows the committee's future. They are free of costs, which makes them
slightly flattering next to the portfolio.
"""

import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.history import total_fees_paid, value_series  # noqa: E402
from engine.portfolio_engine import load_all_returns, load_state  # noqa: E402
from engine.stats import performance_summary  # noqa: E402

START_OF_RECORD = "2008-03-31"  # Q1 2008 was never measured; see logs/2008.md
BENCHMARKS = {
    "60/40 benchmark": {"global_equity": 0.6, "uk_gilts_all_stocks": 0.4},
    "100% global equity": {"global_equity": 1.0},
}


def benchmark_values(returns: pd.DataFrame, weights: dict, start_value: float) -> pd.Series:
    """Value of a portfolio reset to `weights` every quarter, free of costs."""
    quarterly = sum(returns[asset] * weight for asset, weight in weights.items())
    values = start_value * (1.0 + quarterly).cumprod()
    base = pd.Series([start_value], index=[pd.Timestamp(START_OF_RECORD)])
    return pd.concat([base, values])


def build(portfolio: pd.Series, returns: pd.DataFrame) -> dict[str, pd.Series]:
    portfolio = portfolio.loc[START_OF_RECORD:]
    returns = returns.loc[returns.index > pd.Timestamp(START_OF_RECORD)]
    curves = {"Committee, after costs": portfolio}
    for name, weights in BENCHMARKS.items():
        curves[name] = benchmark_values(returns, weights, portfolio.iloc[0])
    for name, curve in curves.items():
        if not curve.index.equals(portfolio.index):
            raise ValueError(f"{name} does not cover the same quarters as the ledger")
    return curves


def draw(curves: dict[str, pd.Series], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    styles = [("#257de0", "-", 2.4), ("#f47230", "--", 1.6), ("#00b894", "-", 1.6)]
    fig, ax = plt.subplots(figsize=(9, 4.4), layout="constrained")
    for (name, curve), (colour, dash, width) in zip(curves.items(), styles, strict=True):
        label = f"{name}: £{curve.iloc[-1] / 1000:,.1f}k"
        ax.plot(curve.index, curve / 1000, dash, color=colour, linewidth=width, marker="o", markersize=5, label=label)
    first = next(iter(curves.values()))
    period = f"{first.index[0]:%B %Y} to {first.index[-1]:%B %Y}"
    ax.set_title(f"£1m of simulated capital, {period}", loc="left", fontsize=12)
    ax.set_xticks(first.index[:: max(1, len(first) // 8)])
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %Y"))
    ax.yaxis.set_major_formatter("£{x:,.0f}k")
    ax.grid(axis="y", color="#e2e2e0", linewidth=0.8)
    ax.spines[:].set_visible(False)
    ax.tick_params(colors="#666666", length=0)
    ax.legend(frameon=False)
    path.parent.mkdir(exist_ok=True)
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)


def main() -> None:
    as_of = date.fromisoformat(load_state()["current_simulated_date"])
    curves = build(value_series(), load_all_returns(as_of))
    keys = ("current_value_gbp", "total_return_pct", "max_drawdown_pct", "annualized_volatility_pct")
    results = {
        "from": START_OF_RECORD,
        "to": as_of.isoformat(),
        "measured_quarters": len(next(iter(curves.values()))) - 1,
        "fees_gbp": round(total_fees_paid(), 2),
        "portfolios": {n: {k: performance_summary(c)[k] for k in keys} for n, c in curves.items()},
    }
    draw(curves, ROOT / "docs" / "equity_curve.png")
    text = json.dumps(results, indent=2)
    (ROOT / "docs" / "results.json").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
