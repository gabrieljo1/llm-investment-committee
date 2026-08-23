"""
Date-gated Semantic Scholar access — the single supported way this project
queries the API.

Replaces the ad hoc `requests` calls previously written per checkpoint. Those
had to re-implement retry and backoff each time, and against the unauthenticated
endpoint they mostly returned HTTP 429: the founding 2008-01-01 checkpoint got
2 of 10 planned queries through before giving up. The `semanticscholar` package
handles retry/backoff, and an API key raises the rate limit enough that a full
scan completes.

    pip install semanticscholar python-dotenv

Put your key in a `.env` file at the repo root (git-ignored):

    SEMANTIC_SCHOLAR_API_KEY=your-key-here

Request one at https://www.semanticscholar.org/product/api. Without a key this
still works — it falls back to the shared public pool — but expect the same
rate limiting, and expect partial scans.

NO-LOOKAHEAD ENFORCEMENT (defense in depth, mirroring vector_index.py):
1. `publication_date_or_year=":<as_of_date>"` caps the query at the API, so
   later papers are never returned in the first place.
2. Every result is ALSO filtered locally against `as_of_date` before being
   returned, so a malformed parameter or an API-side change cannot leak future
   work into a checkpoint.
Both exist so that one failure does not silently invalidate the run.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from semanticscholar import SemanticScholar

REPO_ROOT = Path(__file__).parent.parent
load_dotenv(REPO_ROOT / ".env")

DEFAULT_FIELDS = [
    "title", "abstract", "year", "publicationDate",
    "authors", "venue", "citationCount", "externalIds",
]

_client: SemanticScholar | None = None


def get_client() -> SemanticScholar:
    """Shared client. `retry=True` gives backoff on 429 without hand-rolling it."""
    global _client
    if _client is None:
        _client = SemanticScholar(
            api_key=os.getenv("SEMANTIC_SCHOLAR_API_KEY") or None,
            retry=True,
            timeout=30,
        )
    return _client


def has_api_key() -> bool:
    """Worth checking before a large scan — without a key, expect throttling."""
    return bool(os.getenv("SEMANTIC_SCHOLAR_API_KEY"))


def _filter_date(paper) -> str:
    """
    The date to test against the cutoff.

    When a paper carries only a year, we assume the LATEST possible date in
    that year (31 Dec). That is the conservative direction: it excludes a
    paper that might have appeared after the checkpoint, honouring CLAUDE.md's
    rule to default to exclusion when genuinely unsure. Note this is
    deliberately not the same as the date we store — see `to_log_entry`.
    """
    if getattr(paper, "publicationDate", None):
        return str(paper.publicationDate)[:10]
    if getattr(paper, "year", None):
        return f"{paper.year}-12-31"
    return "9999-12-31"  # undated — always excluded


def search(query: str, as_of_date: str, limit: int = 10, fields: list[str] | None = None) -> list[dict]:
    """
    Search papers published on or before `as_of_date` (an ISO YYYY-MM-DD string
    — the current simulated date).

    Returns plain dicts so callers never hold library objects. Results are
    date-capped at the API and re-filtered locally.
    """
    # Validate strictly and locally. A length check alone is not enough --
    # "01/01/2008" is ten characters and would reach the API as a malformed cap,
    # which is exactly the failure mode that could disable the date gate.
    try:
        if not isinstance(as_of_date, str) or date.fromisoformat(as_of_date).isoformat() != as_of_date:
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError(
            f"as_of_date must be an ISO YYYY-MM-DD string, got {as_of_date!r}"
        ) from None

    results = get_client().search_paper(
        query,
        publication_date_or_year=f":{as_of_date}",
        fields=fields or DEFAULT_FIELDS,
        limit=limit,
    )

    out: list[dict] = []
    for paper in results:
        if _filter_date(paper) > as_of_date:
            continue  # local backstop — should already be excluded by the API cap
        # The library hands back a datetime here; normalise to an ISO date
        # string so callers only ever hold plain, JSON-serialisable values.
        raw_date = getattr(paper, "publicationDate", None)
        out.append({
            "title": paper.title,
            "authors": [a.name for a in (paper.authors or [])],
            "publicationDate": str(raw_date)[:10] if raw_date else None,
            "year": getattr(paper, "year", None),
            "venue": getattr(paper, "venue", None) or "",
            "citationCount": getattr(paper, "citationCount", None),
            "abstract": getattr(paper, "abstract", None),
            "paperId": getattr(paper, "paperId", None),
        })
        if len(out) >= limit:
            break
    return out


def to_log_entry(paper: dict, *, summary: str, persona: str, as_of_date: str,
                 checkpoint: str, used_in_decision: bool = True) -> dict:
    """
    Convert a `search()` result into a `literature_log.json` entry.

    `summary` is the committee's own note on why the paper mattered — write it
    yourself; do not paste the abstract.

    Where a paper has only a year, the stored date is `YYYY-01-01` with
    `date_precision: "year"`, matching the seed corpus convention. That differs
    from the stricter `YYYY-12-31` used to decide admission in `_filter_date`:
    admission should be conservative, whereas the stored date should not
    misrepresent a 1952 paper as December 1952.
    """
    pub = paper.get("publicationDate")
    if pub:
        publication_date, precision = str(pub)[:10], "day"
    elif paper.get("year"):
        publication_date, precision = f"{paper['year']}-01-01", "year"
    else:
        raise ValueError(f"cannot log an undated paper: {paper.get('title')!r}")

    entry = {
        "title": paper["title"],
        "authors": paper.get("authors", []),
        "publication_date": publication_date,
        "date_precision": precision,
        "venue": paper.get("venue", ""),
        "summary": summary,
        "persona": persona,
        "source_type": "semantic_scholar",
        "date_reviewed": as_of_date,
        "checkpoint": checkpoint,
        "used_in_decision": used_in_decision,
        "semantic_scholar_id": paper.get("paperId", ""),
    }
    assert entry["publication_date"] <= as_of_date, (
        f"LOOKAHEAD: {entry['title']!r} dated {entry['publication_date']} > {as_of_date}"
    )
    return entry


if __name__ == "__main__":
    import sys

    # Windows consoles default to cp1252; paper titles and author names are full
    # of en-dashes, curly quotes and accents. Without this, printing a result
    # crashes with UnicodeEncodeError.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    q = sys.argv[1] if len(sys.argv) > 1 else "portfolio optimization"
    cutoff = sys.argv[2] if len(sys.argv) > 2 else "2008-01-01"
    print(f"query={q!r} cutoff={cutoff} api_key={'yes' if has_api_key() else 'NO (expect throttling)'}")
    for paper in search(q, as_of_date=cutoff, limit=5):
        shown = paper["publicationDate"] or f"{paper['year']} (year only)"
        print(f"  [{shown}] {paper['title'][:80]} — cites={paper['citationCount']}")
