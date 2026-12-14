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
