from __future__ import annotations

from collections import Counter

import pytest

from search_engine.textproc import (
    count_sequence,
    count_words,
    normalize_word,
    stem,
    token_counts,
    tokenize,
    tokenize_with_offsets,
    tokenize_words,
    unique_in_order,
)


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        ("caresses", "caress"),
        ("ponies", "poni"),
        ("ties", "ti"),
        ("cats", "cat"),
        ("agreed", "agre"),
        ("plastered", "plaster"),
        ("motoring", "motor"),
        ("conflated", "conflat"),
        ("hopping", "hop"),
        ("tanned", "tan"),
        ("falling", "fall"),
        ("hissing", "hiss"),
        ("failing", "fail"),
        ("filing", "file"),
        ("happy", "happi"),
        ("relational", "relat"),
        ("vietnamization", "vietnam"),
        ("predication", "predic"),
        ("operator", "oper"),
        ("decisiveness", "decis"),
        ("formaliti", "formal"),
        ("sensibiliti", "sensibl"),
        ("triplicate", "triplic"),
        ("formalize", "formal"),
        ("electrical", "electr"),
        ("goodness", "good"),
        ("revival", "reviv"),
        ("allowance", "allow"),
        ("inference", "infer"),
        ("adjustable", "adjust"),
        ("replacement", "replac"),
        ("dependent", "depend"),
        ("adoption", "adopt"),
        ("communism", "commun"),
        ("effective", "effect"),
        ("bowdlerize", "bowdler"),
        ("probate", "probat"),
        ("cease", "ceas"),
        ("controll", "control"),
    ],
)
def test_porter_stemmer_reference_pairs(word: str, expected: str) -> None:
    assert stem(word) == expected


def test_inflections_share_a_stem() -> None:
    assert stem("searching") == stem("searched") == stem("searches") == "search"
    assert stem("query") == stem("queries") == "queri"


def test_tokenizer_folds_accents_and_punctuation() -> None:
    assert tokenize_words("Café, foo-bar and c++ NEAR(\"x\")") == [
        "cafe",
        "foo",
        "bar",
        "and",
        "c",
        "near",
        "x",
    ]
    assert normalize_word("CAFÉ") == "cafe"


def test_offsets_point_at_the_original_text() -> None:
    text = "Café foo-bar running"
    tokens = tokenize_with_offsets(text)
    assert [token.text for token in tokens] == ["Café", "foo", "bar", "running"]
    for token in tokens:
        assert text[token.start : token.end] == token.text
    assert [token.stem for token in tokens] == ["cafe", "foo", "bar", "run"]


def test_non_ascii_and_numeric_tokens_pass_through() -> None:
    assert stem("café") == "cafe"
    assert stem("2026") == "2026"
    assert tokenize("版本 2 说明") == ["版本", "2", "说明"]


def test_count_sequence_counts_overlapping_phrase_occurrences() -> None:
    tokens = tokenize_with_offsets("search engine and search engine")
    assert count_sequence(tokens, tokenize("search engine")) == 2
    assert count_sequence(tokens, tokenize("engine search")) == 0
    assert count_sequence(tokens, []) == 0


def test_unique_in_order_is_case_insensitive() -> None:
    assert unique_in_order(["Search", "engine", "search", "ENGINE"]) == [
        "Search",
        "engine",
    ]


def test_unique_in_order_skips_empty_strings() -> None:
    assert unique_in_order(["", "Search", "search", "ENGINE", ""]) == [
        "Search",
        "ENGINE",
    ]


def test_token_counts_use_stems_and_case_folding() -> None:
    counts = token_counts("Search search SEARCH engine")
    assert counts == Counter({"search": 3, "engin": 1})


def test_count_words_counts_unicode_and_numbers() -> None:
    assert count_words("Café 2 版本 foo_bar") == 5


def test_uppercase_diacritics_normalize_and_stem() -> None:
    assert normalize_word("CAFÉ") == "cafe"
    assert normalize_word("İ") == "i"
    assert stem("CAFÉ") == "cafe"
