# Literature

## Sourcing: Semantic Scholar API, date-filtered

Academic literature searches for each checkpoint should use the [Semantic Scholar API](https://api.semanticscholar.org/) (free, no key required for basic use), filtering results to `publicationDate` on or before the current simulated date. This is real enforcement of the no-lookahead rule — the query itself can't return a paper published after the cutoff — rather than relying on manually discarding late results from an ordinary web search.

Example query shape (paper search endpoint, filtered by year/date):
```
https://api.semanticscholar.org/graph/v1/paper/search?query=factor+investing&fields=title,abstract,year,publicationDate,authors&publicationDateOrYear=:2003-03-31
```
(`:2003-03-31` means "up to and including this date" in Semantic Scholar's range syntax.)

General web search (for macro events, news, regulatory changes rather than academic papers) doesn't have this kind of built-in date filter, so it stays weaker — use it more cautiously, always checking the source's actual publish date before treating it as known-at-the-time, and prefer the API wherever the question is "does research exist on X yet?"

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

