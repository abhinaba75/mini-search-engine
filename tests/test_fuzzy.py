"""The "Did you mean?" pass only speaks up when it has something to say."""

from __future__ import annotations

from search_engine.fuzzy import suggest_query


def test_known_words_produce_no_suggestion() -> None:
    assert suggest_query("search engine", ["search", "engin"]) is None


def test_an_unknown_word_is_corrected_against_the_vocabulary() -> None:
    assert suggest_query("serch engine", ["search", "engin"]) == "search engine"


def test_an_empty_query_or_an_empty_vocabulary_produces_no_suggestion() -> None:
    assert suggest_query("", ["search"]) is None
    assert suggest_query("search", []) is None


def test_suggestions_keep_quotes_and_exclusions() -> None:
    vocabulary = ["search", "engin", "draft"]
    assert suggest_query('"serch engine"', vocabulary) == '"search engine"'
    assert suggest_query("serch -drat", vocabulary) == "search -draft"
    assert suggest_query('"search engine" -draft', vocabulary) is None


def test_score_cutoff_controls_whether_a_suggestion_appears() -> None:
    assert suggest_query("serch", ["search"], score_cutoff=99) is None
    assert suggest_query("serch", ["search"], score_cutoff=50) == "search"


def test_unknown_word_without_a_close_match_stays_unchanged() -> None:
    assert suggest_query("zzzzzz", ["search", "engine"]) is None
    assert suggest_query("zzzzzz search", ["search", "engine"]) is None
