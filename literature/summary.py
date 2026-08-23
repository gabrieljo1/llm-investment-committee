"""
Cheap situational awareness about the literature corpus.

`literature_log.json` is the audit trail and grows for the length of the run.
Reading it in full at the start of a session costs a great deal of context to
answer a question that is really just "how much do we have, and how current is
it?" — so this prints counts and ranges only, never entries.

    python literature/summary.py

When a checkpoint needs actual papers, it should retrieve them semantically and
date-filtered via `literature.vector_index.query(...)`, not by reading the log.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

LOG_PATH = Path(__file__).parent / "literature_log.json"


def summarize() -> dict:
    """Aggregate counts and ranges — scalars only, no entry bodies."""
    if not LOG_PATH.exists():
        return {"entries": 0}

    entries = json.loads(LOG_PATH.read_text(encoding="utf-8"))
    if not entries:
        return {"entries": 0}

    pub_dates = sorted(e["publication_date"] for e in entries if e.get("publication_date"))
    reviewed = sorted(e["date_reviewed"] for e in entries if e.get("date_reviewed"))
    checkpoints = sorted({e.get("checkpoint", "") for e in entries if e.get("checkpoint")})

    return {
        "entries": len(entries),
        "publication_range": f"{pub_dates[0]} .. {pub_dates[-1]}" if pub_dates else "n/a",
        "last_reviewed": reviewed[-1] if reviewed else "n/a",
        "checkpoints_covered": len(checkpoints),
        "latest_checkpoint": checkpoints[-1] if checkpoints else "n/a",
        "by_source_type": dict(Counter(e.get("source_type", "unknown") for e in entries)),
        "by_persona": dict(Counter(e.get("persona", "unassigned") for e in entries)),
    }


def main() -> None:
    s = summarize()
    if not s.get("entries"):
        print("literature_log.json: empty or missing — run literature/load_seed_literature.py")
        return

    print(f"literature_log.json — {s['entries']} entries")
    print(f"  publication dates   : {s['publication_range']}")
    print(f"  last reviewed       : {s['last_reviewed']}")
    print(f"  checkpoints covered : {s['checkpoints_covered']} (latest: {s['latest_checkpoint']})")
    print(f"  by source type      : {s['by_source_type']}")
    print(f"  by persona          : {s['by_persona']}")
    print("\nRetrieve entries via literature.vector_index.query(text, as_of_date=...), not by reading the log.")


if __name__ == "__main__":
    import sys

    # Windows consoles default to cp1252; paper titles and author names are full
    # of en-dashes, curly quotes and accents. Without this, printing a result
    # crashes with UnicodeEncodeError.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    main()
