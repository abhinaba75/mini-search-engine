from __future__ import annotations

import math

import pytest

from search_engine.ranking import (
    K1,
    PhraseStats,
    TermStats,
    bm25_term_score,
    lucene_idf,
    normalize_percentages,
    score_document,
)


def test_lucene_idf_is_always_positive() -> None:
    for n_docs in (1, 2, 5, 100):
        for df in range(1, n_docs + 1):
            assert lucene_idf(n_docs, df) > 0


def test_single_file_boundary_score_is_positive() -> None:
    idf = lucene_idf(1, 1)
    score = bm25_term_score(tf=3, dl=10, avgdl=10, idf=idf)
    assert score == pytest.approx(0.4521, rel=1e-3)
    assert score > 0


def test_small_corpus_does_not_collapse_to_zero() -> None:
    # The raw FTS5 trap: every document contains "search"; Lucene IDF stays up.
    idf = lucene_idf(5, 5)
    assert idf == pytest.approx(math.log(1 + 0.5 / 5.5), rel=1e-12)
    scores = [
        bm25_term_score(tf=10, dl=25, avgdl=30, idf=idf),
        bm25_term_score(tf=3, dl=25, avgdl=30, idf=idf),
        bm25_term_score(tf=1, dl=60, avgdl=30, idf=idf),
    ]
    assert scores[0] > scores[1] > scores[2] > 0
    assert scores[0] == pytest.approx(0.1732, rel=1e-3)
    assert scores[1] == pytest.approx(0.1418, rel=1e-3)
    assert scores[2] == pytest.approx(0.0618, rel=1e-3)


def test_term_frequency_saturates() -> None:
    low = bm25_term_score(tf=5, dl=20, avgdl=20, idf=1.0)
    high = bm25_term_score(tf=500, dl=20, avgdl=20, idf=1.0)
    assert high > low
    assert high < K1 + 1.0  # asymptote is IDF * (k1 + 1)
    assert high < 2.2


def test_long_documents_are_penalized() -> None:
    short = bm25_term_score(tf=2, dl=20, avgdl=20, idf=1.0)
    long = bm25_term_score(tf=2, dl=200, avgdl=20, idf=1.0)
    assert short > long


def test_phrase_and_title_boosts_are_explainable() -> None:
    terms = [TermStats(term="search", stem="search", tf=2, df=3)]
    plain = score_document(
        n_docs=5,
        doc_length=20,
        avg_doc_length=20,
        terms=terms,
    )
    boosted = score_document(
        n_docs=5,
        doc_length=20,
        avg_doc_length=20,
        terms=terms,
        filename_stems={"search"},
        phrases=[PhraseStats(text="search engine", occurrences=2, token_count=2)],
    )
    assert boosted.score > plain.score
    assert boosted.title_boost > 0
    assert boosted.phrase_boost == pytest.approx(2.0)
    assert boosted.contributions[0].term == "search"
    assert boosted.contributions[0].tf == 2
    assert boosted.contributions[0].df == 3


def test_zero_length_documents_never_divide_by_zero() -> None:
    result = score_document(
        n_docs=5,
        doc_length=0,
        avg_doc_length=0,
        terms=[TermStats(term="search", stem="search", tf=1, df=1)],
    )
    assert result.score == 0
    assert all(item.bm25_score == 0 for item in result.contributions)


def test_empty_corpus_and_normalization() -> None:
    assert lucene_idf(0, 0) == 0
    assert normalize_percentages([]) == []
    assert normalize_percentages([2.0, 1.0, 0.5]) == [100.0, 50.0, 25.0]
    assert normalize_percentages([0.0, 0.0]) == [0.0, 0.0]


def test_title_boost_counts_a_repeated_term_once() -> None:
    terms = [TermStats(term="search", stem="search", tf=1, df=2)]
    single = score_document(
        n_docs=5,
        doc_length=20,
        avg_doc_length=20,
        terms=terms,
        filename_stems={"search"},
    )
    # A second stats entry for the same stem must not double the boost.
    repeated = score_document(
        n_docs=5,
        doc_length=20,
        avg_doc_length=20,
        terms=[*terms, TermStats(term="search", stem="search", tf=3, df=2)],
        filename_stems={"search"},
    )
    assert single.title_boost > 0
    assert repeated.title_boost == single.title_boost


def test_document_frequency_is_clamped_to_the_corpus_size() -> None:
    # df can never exceed N, but a stale or hand-built postings row should not
    # push the IDF below zero.
    assert lucene_idf(5, 99) == pytest.approx(lucene_idf(5, 5))
    assert lucene_idf(0, 3) == 0.0


def test_filename_boost_ignores_stems_not_in_the_query() -> None:
    result = score_document(
        n_docs=5,
        doc_length=20,
        avg_doc_length=20,
        terms=[TermStats(term="search", stem="search", tf=1, df=2)],
        filename_stems={"ranking"},
    )
    assert result.title_boost == 0.0


def test_filename_boost_sums_distinct_matching_stems() -> None:
    result = score_document(
        n_docs=5,
        doc_length=20,
        avg_doc_length=20,
        terms=[
            TermStats(term="search", stem="search", tf=1, df=2),
            TermStats(term="ranking", stem="rank", tf=1, df=4),
        ],
        filename_stems={"search", "rank"},
    )
    expected = 0.5 * (lucene_idf(5, 2) + lucene_idf(5, 4))
    assert result.title_boost == pytest.approx(expected)


def test_multiple_phrases_add_their_boosts() -> None:
    result = score_document(
        n_docs=5,
        doc_length=20,
        avg_doc_length=20,
        terms=[TermStats(term="search", stem="search", tf=1, df=2)],
        phrases=[
            PhraseStats(text="search engine", occurrences=2, token_count=2),
            PhraseStats(text="inverted index", occurrences=1, token_count=2),
        ],
    )
    assert result.phrase_boost == pytest.approx(3.0)


def test_repeated_stems_add_only_one_term_contribution() -> None:
    result = score_document(
        n_docs=5,
        doc_length=20,
        avg_doc_length=20,
        terms=[
            TermStats(term="search", stem="search", tf=1, df=2),
            TermStats(term="search", stem="search", tf=4, df=2),
        ],
    )
    assert len(result.contributions) == 1
    assert result.contributions[0].tf == 1
