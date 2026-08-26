"""
Tests for literature/summary.py — the cheap corpus-awareness helper every
session runs at startup.

These matter because `summary.py` is one of only four things CLAUDE.md permits a
session to read at the start of a run, and "latest checkpoint" is how a session
orients itself in time. If it reports the wrong checkpoint, a session begins with
a false idea of how current the corpus is — and does so silently, because the
output looks authoritative either way.
"""

import json

import pytest

from literature.summary import summarize


def _entry(checkpoint, publication_date="2005-01-01", date_reviewed="2008-03-31"):
    return {
        "title": f"paper for {checkpoint}",
        "publication_date": publication_date,
        "date_reviewed": date_reviewed,
        "checkpoint": checkpoint,
        "source_type": "semantic_scholar",
        "persona": "Portfolio Theory",
    }


@pytest.fixture
def corpus(tmp_path):
    """Write a fixture log and hand back its path."""
    def _write(entries):
        path = tmp_path / "literature_log.json"
        path.write_text(json.dumps(entries), encoding="utf-8")
        return path
    return _write


def test_summary_latest_ignores_seed(corpus):
    """
    "seed" is the pre-checkpoint corpus, not a point in time, so it must never be
    reported as the latest checkpoint — while still counting toward coverage.

    Regression test for a plain-string-sort bug: ASCII digits sort before
    lowercase letters ("2" is 50, "s" is 115), so sorted(tags)[-1] returned
    "seed" for every run that had a seed corpus, which is every run.
    """
    path = corpus([
        _entry("seed"),
        _entry("2008-Q1"),
        _entry("2008-Q1-end"),
    ])
    s = summarize(path)

    assert s["latest_checkpoint"] == "2008-Q1-end"
    assert s["checkpoints_covered"] == 3, "seed still counts toward coverage"


def test_latest_is_chronological_not_lexicographic_across_years(corpus):
    """Ordering must hold across years, not just within one."""
    path = corpus([
        _entry("seed"),
        _entry("2008-Q1"),
        _entry("2009-Q3"),
        _entry("2008-Q4"),
    ])
    s = summarize(path)

    assert s["latest_checkpoint"] == "2009-Q3"
    assert s["checkpoints_covered"] == 4


def test_seed_only_corpus_reports_no_latest_checkpoint(corpus):
    """
    Before the first real checkpoint the corpus is seed-only. "latest" should say
    n/a rather than naming the seed — the state the project is in immediately
    after load_seed_literature.py and before the founding meeting.
    """
    path = corpus([_entry("seed"), _entry("seed", publication_date="1952-01-01")])
    s = summarize(path)

    assert s["latest_checkpoint"] == "n/a"
    assert s["checkpoints_covered"] == 1


def test_non_temporal_labels_other_than_seed_are_also_excluded(corpus):
    """The rule is "begins with a year", not "is not the literal string seed"."""
    path = corpus([
        _entry("2008-Q1"),
        _entry("backfill"),
        _entry("manual-review"),
    ])
    s = summarize(path)

    assert s["latest_checkpoint"] == "2008-Q1"
    assert s["checkpoints_covered"] == 3


def test_missing_log_returns_empty_summary(tmp_path):
    """A missing log is a normal pre-init state, not an error."""
    assert summarize(tmp_path / "does_not_exist.json") == {"entries": 0}


def test_summarize_defaults_to_the_real_log():
    """
    Calling with no argument must still read the project's own log — the default
    path is what every session actually uses.
    """
    s = summarize()
    assert s["entries"] > 0
    assert s["latest_checkpoint"] != "seed"
