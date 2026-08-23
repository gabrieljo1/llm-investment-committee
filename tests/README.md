# Tests

> **Note:** the operational content in this file is also consolidated into `CLAUDE.md`, which Claude Code auto-loads once per session. `CLAUDE.md` is canonical — if the two ever disagree, follow it and fix this file. Kept here for human browsing.

One test file per strategy (e.g. `test_global_equity_gilt_strategy.py` for `strategies/global_equity_gilt_strategy.py`), following `test_template_strategy.py`.

A strategy is not allowed into `engine/portfolio_engine.py`'s live combination until its tests pass. Run with:

```
pytest tests/
```

At minimum, every strategy's test file should check:

1. **No lookahead** — passing it data cut off at some past date doesn't error, and passing it data *including* future rows should be caught (either by the strategy's own assertion, or here).
2. **Valid weights** — output weights are non-negative and sum to ~1.
3. **Runs on real available data** — actually exercise it against whatever's in `data/` at the point of introduction, not just synthetic numbers.
