from __future__ import annotations

import pytest

from search_engine.query_parser import parse_query

ADVERSARIAL = [
    "",
    "   ",
    "c++",
    "foo-bar",
    'NEAR("x"',
    "AND OR NOT",
    "title:hack",
    "a*b:c",
    '"unclosed quote',
    '""',
    "+++ ---",
    '"-"',
    "\\\\",
    "\x00\x01",
    "search engine",
    '"search engine"',
    '"search engine" -draft',
    "-draft",
    '-"old phrase"',
]


def test_blank_query_is_empty_with_warning() -> None:
    parsed = parse_query("   ")
    assert parsed.is_empty
    assert parsed.terms == []
    assert parsed.warning == "Enter a word or phrase to search."


def test_quoted_phrase_and_exclusion() -> None:
    parsed = parse_query('"search engine" -draft')
    assert parsed.phrases == ["search engine"]
    assert parsed.terms == []
    assert parsed.excluded_terms == ["draft"]
    assert parsed.scoring_terms() == ["search", "engine"]
    assert parsed.to_fts_query() == '"search engine"'


def test_words_are_normalized_and_deduplicated() -> None:
    parsed = parse_query("Search search SEARCH engine")
    assert parsed.terms == ["search", "engine"]
    assert parsed.to_fts_query() == '"search" OR "engine"'


def test_punctuation_becomes_literal_tokens() -> None:
    parsed = parse_query("c++ foo-bar")
    assert parsed.terms == ["c", "foo", "bar"]
    clause = parsed.to_fts_query()
    assert clause is not None
    assert clause.count('"') % 2 == 0
    assert all(part.strip().startswith('"') for part in clause.split(" OR "))


def test_unbalanced_quote_is_stripped_and_reported() -> None:
    parsed = parse_query('"unclosed phrase')
    assert parsed.terms == ["unclosed", "phrase"]
    assert parsed.phrases == []
    assert parsed.warning is not None
    assert "Unbalanced quotation" in parsed.warning


def test_exclusions_only_query_is_friendly_not_empty() -> None:
    parsed = parse_query("-draft")
    assert parsed.is_empty
    assert parsed.excluded_terms == ["draft"]
    assert parsed.warning is not None
    assert "only excluded" in parsed.warning


def test_phrase_fts_query_requires_every_phrase() -> None:
    parsed = parse_query('"search engine" "inverted index"')
    assert parsed.to_phrase_fts_query() == '"search engine" "inverted index"'


@pytest.mark.parametrize("raw", ADVERSARIAL)
def test_adversarial_input_never_raises_and_quotes_every_clause(raw: str) -> None:
    parsed = parse_query(raw)
    clause = parsed.to_fts_query()
    if clause is None:
        return
    # No unquoted punctuation survives: every OR-separated clause is quoted.
    for part in clause.split(" OR "):
        part = part.strip()
        assert part.startswith('"') and part.endswith('"')
        assert '"' not in part[1:-1] or '""' in part[1:-1]


def test_excluded_phrase_only_is_friendly_not_empty() -> None:
    parsed = parse_query('-\"old phrase\"')
    assert parsed.is_empty
    assert parsed.excluded_phrases == ["old phrase"]
    assert parsed.to_fts_query() is None
    assert parsed.to_phrase_fts_query() is None
    assert parsed.warning is not None
    assert "only excluded" in parsed.warning


def test_unbalanced_quote_after_a_word_keeps_the_remaining_terms() -> None:
    parsed = parse_query('alpha \"beta gamma')
    assert parsed.terms == ["alpha", "beta", "gamma"]
    assert parsed.phrases == []
    assert parsed.warning is not None
    assert "Unbalanced quotation" in parsed.warning


def test_quote_in_the_middle_of_a_word_starts_a_phrase() -> None:
    parsed = parse_query('foo\"bar baz\"qux')
    assert parsed.terms == ["foo", "qux"]
    assert parsed.phrases == ["bar baz"]
