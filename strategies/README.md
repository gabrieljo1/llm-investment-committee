# Strategies

> **Note:** the operational content in this file is also consolidated into `CLAUDE.md`, which Claude Code auto-loads once per session. `CLAUDE.md` is canonical — if the two ever disagree, follow it and fix this file. Kept here for human browsing.

Each committee-approved strategy lives here as its own Python module, following the interface in `template_strategy.py`.

A strategy is a function that takes the current simulated date and the price/return history available up to that date, and returns a target weight (0.0–1.0) for how much of the *strategy-layer* allocation it wants, plus any internal asset weights it needs.

Rules enforced by the tests in `../tests/`, not just convention:

1. Must not accept or require any data dated after the date passed in.
2. Must return weights that are valid (non-negative, sum to ~1 across whatever it's allocating within its own sleeve).
3. Must run without error on the data actually available at the point it's introduced.

A strategy that fails these isn't added to `engine/portfolio_engine.py`'s live combination — see `CLAUDE.md` for the full gate process.
