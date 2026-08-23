"""
Tests for the date gate in literature/semantic_scholar.py.

The API-side `publication_date_or_year` cap is the primary no-lookahead
defence, but it lives on a remote service we do not control. These tests
exercise the *local* backstop: given results that should never have been
returned, the wrapper must still refuse them. No network required.
"""

import pytest

from literature import semantic_scholar as ss


class FakePaper:
    """Minimal stand-in for the library's Paper object."""

    def __init__(self, title, publicationDate=None, year=None, authors=(), venue="", citationCount=0):
        self.title = title
        self.publicationDate = publicationDate
        self.year = year
        self.authors = [FakeAuthor(a) for a in authors]
        self.venue = venue
        self.citationCount = citationCount
        self.abstract = None
        self.paperId = "fake-id"


class FakeAuthor:
    def __init__(self, name):
        self.name = name


# --- _filter_date: which date is tested against the cutoff -------------------

def test_filter_date_prefers_explicit_publication_date():
    assert ss._filter_date(FakePaper("x", publicationDate="2005-07-01", year=2005)) == "2005-07-01"


def test_filter_date_for_year_only_assumes_latest_possible_date():
    """
    Conservative direction: a paper known only to be from 2007 might have
    appeared in December, so it must be excluded by a June 2007 cutoff.
    """
    assert ss._filter_date(FakePaper("x", year=2007)) == "2007-12-31"


def test_filter_date_for_undated_paper_is_always_excluded():
    assert ss._filter_date(FakePaper("x")) == "9999-12-31"


# --- search(): the local backstop -------------------------------------------

def test_search_drops_future_papers_the_api_should_not_have_returned(monkeypatch):
    """
    Simulates the API cap failing. The wrapper must still exclude anything
    after the cutoff — this is the check that keeps one upstream bug from
    silently invalidating the run.
    """
    returned = [
        FakePaper("Legitimate 2005 paper", publicationDate="2005-07-01", authors=["A. Author"]),
        FakePaper("Leaked 2009 paper", publicationDate="2009-03-01", authors=["B. Author"]),
        FakePaper("Leaked 2008 year-only paper", year=2008),
    ]
    monkeypatch.setattr(ss, "get_client", lambda: type("C", (), {"search_paper": lambda *a, **k: returned})())

    results = ss.search("anything", as_of_date="2008-01-01", limit=10)
    titles = [r["title"] for r in results]
    assert titles == ["Legitimate 2005 paper"]


def test_search_rejects_malformed_cutoff():
    for bad in ("2008", "01/01/2008", "", None):
        with pytest.raises(ValueError, match="ISO YYYY-MM-DD"):
            ss.search("q", as_of_date=bad)


def test_search_normalizes_datetime_publication_dates(monkeypatch):
    """
    The library returns datetime objects for publicationDate. Callers (and
    literature_log.json) expect plain ISO strings, so search() must normalise.
    """
    from datetime import datetime

    returned = [FakePaper("Dated paper", publicationDate=datetime(2005, 7, 1))]
    monkeypatch.setattr(ss, "get_client", lambda: type("C", (), {"search_paper": lambda *a, **k: returned})())

    result = ss.search("q", as_of_date="2008-01-01")[0]
    assert result["publicationDate"] == "2005-07-01"
    assert isinstance(result["publicationDate"], str)


def test_search_respects_limit(monkeypatch):
    returned = [FakePaper(f"Paper {i}", publicationDate="2005-01-01") for i in range(20)]
    monkeypatch.setattr(ss, "get_client", lambda: type("C", (), {"search_paper": lambda *a, **k: returned})())
    assert len(ss.search("q", as_of_date="2008-01-01", limit=3)) == 3


# --- to_log_entry: what actually lands in the audit trail -------------------

def test_to_log_entry_day_precision():
    paper = {"title": "T", "authors": ["A"], "publicationDate": "2005-07-01",
             "year": 2005, "venue": "V", "paperId": "pid"}
    entry = ss.to_log_entry(paper, summary="why it matters", persona="Portfolio Theory",
                            as_of_date="2008-01-01", checkpoint="2008-Q1")
    assert entry["publication_date"] == "2005-07-01"
    assert entry["date_precision"] == "day"
    assert entry["source_type"] == "semantic_scholar"
    assert entry["used_in_decision"] is True


def test_to_log_entry_year_precision_stores_january_not_december():
    """
    Admission uses YYYY-12-31 (conservative); storage uses YYYY-01-01 so the
    audit trail does not misrepresent a year-only citation as a December one.
    """
    paper = {"title": "T", "authors": [], "publicationDate": None, "year": 1952}
    entry = ss.to_log_entry(paper, summary="s", persona="Portfolio Theory",
                            as_of_date="2008-01-01", checkpoint="2008-Q1")
    assert entry["publication_date"] == "1952-01-01"
    assert entry["date_precision"] == "year"


def test_to_log_entry_refuses_undated_paper():
    with pytest.raises(ValueError, match="undated"):
        ss.to_log_entry({"title": "T", "authors": []}, summary="s", persona="p",
                        as_of_date="2008-01-01", checkpoint="2008-Q1")


def test_to_log_entry_asserts_on_lookahead():
    """Last line of defence before a future paper reaches literature_log.json."""
    paper = {"title": "Future", "authors": [], "publicationDate": "2009-01-01", "year": 2009}
    with pytest.raises(AssertionError, match="LOOKAHEAD"):
        ss.to_log_entry(paper, summary="s", persona="p",
                        as_of_date="2008-01-01", checkpoint="2008-Q1")


# --- summary.py: cheap corpus awareness -------------------------------------

def test_literature_summary_returns_counts_not_entries():
    from literature.summary import summarize

    s = summarize()
    assert s["entries"] > 0
    assert isinstance(s["publication_range"], str)
    # Must not leak entry bodies — every value is a scalar or a small counter.
    for key, value in s.items():
        assert isinstance(value, (int, str, dict)), f"{key} leaks a {type(value).__name__}"
        if isinstance(value, dict):
            assert all(isinstance(v, int) for v in value.values()), f"{key} is not a counter"
