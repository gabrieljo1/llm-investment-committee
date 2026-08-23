"""
One-time setup, run before the first committee meeting (Jan 2008):
merges seed_literature.json into literature_log.json and indexes it into
the vector store, so the committee starts with a working knowledge of
foundational theory instead of live-searching back to 1952 from scratch.

    python literature/load_seed_literature.py

Safe to re-run — skips entries already present in literature_log.json.
"""

import json
from pathlib import Path

HERE = Path(__file__).parent
SEED_PATH = HERE / "seed_literature.json"
LOG_PATH = HERE / "literature_log.json"


def main():
    with open(SEED_PATH, encoding="utf-8") as f:
        seed_entries = json.load(f)

    with open(LOG_PATH, encoding="utf-8") as f:
        log = json.load(f)

    existing_titles = {e["title"] for e in log}
    new_entries = [e for e in seed_entries if e["title"] not in existing_titles]

    if not new_entries:
        print("Seed literature already present in the log — nothing to add.")
        return

    for entry in new_entries:
        entry_for_log = dict(entry)
        entry_for_log["date_reviewed"] = "2008-01-01"
        entry_for_log["checkpoint"] = "seed"
        entry_for_log["used_in_decision"] = None  # decided per-checkpoint, not at seed time
        log.append(entry_for_log)

    with open(LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)

    print(f"Added {len(new_entries)} seed entries to literature_log.json")

    # Index into the vector store too
    from vector_index import add_entry
    for entry in new_entries:
        add_entry(entry)
    print(f"Indexed {len(new_entries)} seed entries into the vector store.")


if __name__ == "__main__":
    main()
