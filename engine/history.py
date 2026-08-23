"""
The portfolio history ledger — append-only, one row per checkpoint.

WHY THIS IS A CSV AND NOT PART OF portfolio_state.json:
`state/portfolio_state.json` is read in full at the start of every session. A
history array living inside it grows without bound — by the end of the run it
would be ~75 checkpoint entries of prose that every future session pays to read
in order to answer questions like "what is the drawdown?" that are three
numbers. Splitting them means `portfolio_state.json` stays small and constant
in size (hot state: where we are now) while the ledger grows freely (cold
state: how we got here), and is only ever touched through the aggregate
functions below.

The rule this module exists to enforce: **never read the ledger into a session
context in full.** Ask it for numbers via `compute_drawdown_stats()`, or for a
handful of recent rows via `recent()`. There is deliberately no "print the
whole thing" helper.

`state/history.csv` columns:
    date        ISO date of the checkpoint
    value_gbp   portfolio value at that checkpoint
    allocation  JSON object string, e.g. {"global_equity": 0.6, ...}
    note        free text — what the committee did and why, in one paragraph
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pandas as pd

from engine.stats import performance_summary

HISTORY_PATH = Path(__file__).parent.parent / "state" / "history.csv"
COLUMNS = ["date", "value_gbp", "allocation", "note"]


def append_history(entry: dict) -> None:
    """
    Append one checkpoint row. Append-only by construction — this opens the
    file in "a" mode and never reads it, so cost does not grow with run length.

    entry keys: date (ISO str), value_gbp (float), allocation (dict), note (str).
    """
    missing = [k for k in ("date", "value_gbp", "allocation") if k not in entry]
    if missing:
        raise ValueError(f"append_history: entry missing required keys {missing}")

    allocation = entry["allocation"]
    if not isinstance(allocation, str):
        allocation = json.dumps(allocation, sort_keys=True)

    is_new = not HISTORY_PATH.exists()
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORY_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(COLUMNS)
        writer.writerow([
            entry["date"],
            entry["value_gbp"],
            allocation,
            entry.get("note", ""),
        ])


def load_history() -> pd.DataFrame:
    """
    Load the ledger as a DataFrame, `allocation` parsed back into dicts.

    Intended for the aggregate helpers below and for ad hoc analysis in a
    script — not for printing into a session. Returns an empty, correctly-typed
    frame when the ledger does not exist yet.
    """
    if not HISTORY_PATH.exists():
        return pd.DataFrame(columns=COLUMNS).astype({"value_gbp": float})

    df = pd.read_csv(HISTORY_PATH, parse_dates=["date"], encoding="utf-8")
    df["allocation"] = df["allocation"].apply(
        lambda s: json.loads(s) if isinstance(s, str) and s.strip() else {}
    )
    return df


def value_series() -> pd.Series:
    """Portfolio value indexed by checkpoint date."""
    df = load_history()
    if df.empty:
        return pd.Series(dtype=float)
    return df.set_index("date")["value_gbp"].astype(float)


def compute_drawdown_stats() -> dict:
    """
    Headline performance numbers for the whole run so far — a flat dict of
    scalars, computed via `quantstats` (see engine/stats.py).

    This is what a checkpoint should call for its portfolio snapshot. It reads
    the ledger from disk but returns only numbers, so the session context pays
    for ~10 values rather than the full history.
    """
    return performance_summary(value_series())


def recent(n: int = 3) -> list[dict]:
    """
    The last `n` ledger rows, with notes truncated. For the rare case where a
    checkpoint genuinely needs to see what the previous one or two did — the
    governance narrative lives in `logs/YYYY.md`, which is the right place to
    read it from, so keep `n` small.
    """
    df = load_history()
    if df.empty:
        return []
    out = []
    for row in df.tail(n).to_dict("records"):
        note = str(row.get("note", ""))
        out.append({
            "date": row["date"].date().isoformat() if hasattr(row["date"], "date") else str(row["date"]),
            "value_gbp": round(float(row["value_gbp"]), 2),
            "allocation": row["allocation"],
            "note": note if len(note) <= 200 else note[:197] + "...",
        })
    return out


if __name__ == "__main__":
    stats = compute_drawdown_stats()
    width = max(len(k) for k in stats)
    for key, value in stats.items():
        print(f"{key:<{width}} : {value}")
