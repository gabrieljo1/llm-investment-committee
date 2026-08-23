"""
Semantic retrieval over literature the committee has already reviewed —
lets a 2018 paper get connected back to a relevant 2005 one, for example.

literature_log.json remains the source of truth (auditable, append-only,
chronological). This vector store is a derived index built from it, safe to
delete and rebuild at any time via rebuild_index.py.

LOOKAHEAD SAFETY (defense in depth):
1. Entries are only ever added in forward chronological order as the
   simulation progresses, so the store structurally can't contain future
   knowledge at any point in a real run.
2. Every query ALSO filters by publication_date <= as_of_date, independent
   of point 1, so a query issued with the wrong current_date (e.g. a bug,
   or re-running an earlier checkpoint) still can't leak future papers.
Both checks exist so that one mistake doesn't silently break the protocol.

Usage:
    pip install chromadb

    from literature.vector_index import add_entry, query

    add_entry({
        "title": "...", "authors": [...], "publication_date": "2005-03-01",
        "summary": "...", "checkpoint": "2005-Q1",
    })

    results = query("momentum and trend-following strategies", as_of_date="2018-06-30")
"""

import chromadb
from pathlib import Path
from datetime import date

STORE_PATH = Path(__file__).parent / "vector_store"

_client = None
_collection = None


def _get_collection():
    global _client, _collection
    if _collection is None:
        _client = chromadb.PersistentClient(path=str(STORE_PATH))
        _collection = _client.get_or_create_collection("literature")
    return _collection


def add_entry(entry: dict) -> None:
    """
    entry must include: title, publication_date (YYYY-MM-DD), summary.
    Optional: authors (list), checkpoint (str), source_type (str).
    """
    collection = _get_collection()
    doc_text = f"{entry['title']}. {entry.get('summary', '')}"
    entry_id = f"{entry['publication_date']}::{entry['title'][:80]}"

    collection.add(
        ids=[entry_id],
        documents=[doc_text],
        metadatas=[{
            "title": entry["title"],
            "publication_date": entry["publication_date"],
            "authors": ", ".join(entry.get("authors", [])),
            "checkpoint": entry.get("checkpoint", ""),
            "source_type": entry.get("source_type", ""),
        }],
    )


def query(text: str, as_of_date: str, n_results: int = 5) -> list[dict]:
    """
    Semantic search over previously-reviewed literature, hard-filtered to
    publication_date <= as_of_date regardless of what's actually in the store.
    """
    collection = _get_collection()
    raw = collection.query(query_texts=[text], n_results=n_results * 3)  # overfetch, then filter

    results = []
    for doc, meta, dist in zip(raw["documents"][0], raw["metadatas"][0], raw["distances"][0]):
        if meta["publication_date"] <= as_of_date:
            results.append({**meta, "matched_text": doc, "distance": dist})
        if len(results) >= n_results:
            break

    return results


def rebuild_from_log(log_path: Path = None):
    """Wipes and rebuilds the index from literature_log.json — the log is
    ground truth, this store is always safe to throw away and regenerate."""
    import json
    global _client, _collection

    log_path = log_path or (Path(__file__).parent / "literature_log.json")
    with open(log_path, encoding="utf-8") as f:
        entries = json.load(f)

    if STORE_PATH.exists():
        import shutil
        shutil.rmtree(STORE_PATH)
    _client = None
    _collection = None

    for entry in entries:
        add_entry(entry)

    print(f"Rebuilt vector store from {len(entries)} entries in {log_path}")


if __name__ == "__main__":
    rebuild_from_log()
