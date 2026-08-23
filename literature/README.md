# Literature

> **Note:** operational guidance is consolidated into `CLAUDE.md`, which is canonical. Kept here for human browsing.

## Sourcing: Semantic Scholar, date-filtered

Use the wrapper in `semantic_scholar.py` — **not** raw `requests` calls:

```python
from literature.semantic_scholar import search, to_log_entry

papers = search("factor investing risk premia", as_of_date="2010-03-31", limit=10)
entry = to_log_entry(papers[0], summary="why it mattered", persona="Portfolio Theory",
                     as_of_date="2010-03-31", checkpoint="2010-Q1")
```

It wraps the [`semanticscholar`](https://pypi.org/project/semanticscholar/) package with retry/backoff, and enforces the no-lookahead cutoff **twice** — via the API's `publication_date_or_year=":<date>"` cap, and again with a local re-filter on every result. Both exist so that one upstream change cannot silently leak future papers into a checkpoint.

Set `SEMANTIC_SCHOLAR_API_KEY` in a `.env` file at the repo root (git-ignored; see `.env.example`). Without a key the wrapper still works against the shared public pool, but expect throttling and partial scans — the founding 2008-01-01 checkpoint completed only 2 of 10 planned queries for exactly this reason.

Papers carrying only a year, with no full publication date, are **admitted** on the conservative assumption they appeared on 31 December of that year (so a June cutoff excludes them), but **stored** as `YYYY-01-01` with `date_precision: "year"`, matching the seed corpus convention.

General web search (for macro events, news, regulatory changes rather than academic papers) has no such date filter, so it stays weaker — use it more cautiously, always checking the source's actual publish date, and prefer the API wherever the question is "does research exist on X yet?"

## summary.py — corpus size at a glance

```
python literature/summary.py
```

Prints entry count, publication date range, checkpoints covered, and breakdowns by source type and persona — nothing else. **Do not read `literature_log.json` in full**: it is the audit trail and grows for the length of the run, so reading it costs more context every checkpoint to answer questions that are a handful of numbers.

## literature_log.json — source of truth

A flat, chronological, append-only log of everything found and used — the audit trail. One entry per source actually cited in a committee decision:

```json
{
  "date_reviewed": "2003-03-31",
  "source_type": "semantic_scholar",
  "title": "...",
  "authors": ["..."],
  "publication_date": "2002-11-01",
  "summary": "one or two lines on the relevant finding",
  "used_in_decision": true,
  "checkpoint": "2003-Q1"
}
```

## vector_index.py — semantic retrieval across accumulated literature

The log alone doesn't scale for spotting connections — by year 15+ there could be hundreds of entries, and a 2005 paper being relevant to a 2018 idea is exactly the kind of link that's easy to miss rereading a growing JSON file each quarter. `vector_index.py` builds a local, free (no API key) semantic index via Chroma, so a checkpoint can ask "what have we already seen that's related to this?" and get back conceptually similar prior entries, not just keyword matches.

```
pip install chromadb
```

Add every new logged entry to both the log and the index:

```python
from literature.vector_index import add_entry
add_entry(entry)   # same dict you appended to literature_log.json
```

Query it during a checkpoint's literature review, before or alongside the fresh Semantic Scholar search:

```python
from literature.vector_index import query
related = query("factor investing risk premia", as_of_date="2018-06-30")
```

**Lookahead safety is enforced twice, independently:** entries only ever get added in forward chronological order as the simulation runs (so the store structurally can't contain future knowledge), *and* every query also hard-filters to `publication_date <= as_of_date` regardless of what's actually stored — so one mistake in the add order doesn't silently break the protocol.

The vector store is a derived index, not the source of truth — `literature_log.json` is. If they ever drift, or you want to start clean, `python literature/vector_index.py` rebuilds the entire store from the log.

