"""Explainable Lucene-BM25 ranking with phrase and filename boosts.

    IDF(t)   = ln(1 + (N - df + 0.5) / (df + 0.5))
    score(t) = IDF(t) * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * dl / avgdl))

Lucene's IDF is strictly positive, so a 4-5 file grading folder never produces
a score that rounds to ``-0.000`` the way raw FTS5 ``bm25()`` does.  k1 = 1.2
and b = 0.75 are the Lucene defaults.  Every contribution is returned so the UI
can explain exactly why a note ranked where it did.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from .contracts import TermContribution

K1 = 1.2
B = 0.75
PHRASE_BOOST_WEIGHT = 0.5
TITLE_BOOST_WEIGHT = 0.5


@dataclass(frozen=True, slots=True)
class TermStats:
    """One query term's evidence for one document."""

    term: str
    stem: str
    tf: int
    df: int


@dataclass(frozen=True, slots=True)
class PhraseStats:
    """One parsed phrase and how often it occurs in a document."""

    text: str
    occurrences: int
    token_count: int


@dataclass(slots=True)
class RankingResult:
    score: float
    contributions: list[TermContribution] = field(default_factory=list)
    phrase_boost: float = 0.0
    title_boost: float = 0.0


def lucene_idf(n_docs: int, df: int) -> float:
    """Strictly positive BM25 IDF; returns 0 for an empty corpus."""
    if n_docs <= 0:
        return 0.0
    document_frequency = max(0, min(int(df), n_docs))
    return math.log(
        1.0 + (n_docs - document_frequency + 0.5) / (document_frequency + 0.5)
    )


def bm25_term_score(tf: int, dl: int, avgdl: float, idf: float) -> float:
    """Saturated, length-normalized term score (no negative values)."""
    if tf <= 0 or dl <= 0 or idf <= 0:
        return 0.0
    average = avgdl if avgdl > 0 else float(dl)
    denominator = tf + K1 * (1.0 - B + B * (dl / average))
    if denominator <= 0:  # pragma: no cover - K1/B make this unreachable
        return 0.0
    return idf * (tf * (K1 + 1.0)) / denominator


def score_document(
    *,
    n_docs: int,
    doc_length: int,
    avg_doc_length: float,
    terms: Sequence[TermStats],
    filename_stems: set[str] | frozenset[str] = frozenset(),
    phrases: Sequence[PhraseStats] = (),
) -> RankingResult:
    """Score one document and return the full audit trail."""
    contributions: list[TermContribution] = []
    total = 0.0
    seen_stems: set[str] = set()

    for stats in terms:
        if stats.stem in seen_stems:
            continue
        seen_stems.add(stats.stem)
        idf = lucene_idf(n_docs, stats.df)
        bm25 = bm25_term_score(stats.tf, doc_length, avg_doc_length, idf)
        total += bm25
        contributions.append(
            TermContribution(
                term=stats.term,
                tf=int(stats.tf),
                df=int(stats.df),
                idf=round(idf, 6),
                bm25_score=round(bm25, 6),
            )
        )

    title_boost = TITLE_BOOST_WEIGHT * sum(
        lucene_idf(n_docs, stats.df)
        for stats in terms
        if stats.stem in filename_stems and stats.stem in seen_stems
    )
    # Deduplicate terms that share a stem so a repeated query word cannot
    # multiply the title boost.
    if title_boost:
        title_boost = TITLE_BOOST_WEIGHT * sum(
            {
                stats.stem: lucene_idf(n_docs, stats.df)
                for stats in terms
                if stats.stem in filename_stems
            }.values()
        )

    phrase_boost = sum(
        PHRASE_BOOST_WEIGHT * max(1, phrase.token_count) * phrase.occurrences
        for phrase in phrases
    )
    if phrase_boost < 0:  # pragma: no cover - defensive
        phrase_boost = 0.0

    score = max(0.0, total + title_boost + phrase_boost)
    return RankingResult(
        score=round(score, 6),
        contributions=contributions,
        phrase_boost=round(phrase_boost, 6),
        title_boost=round(title_boost, 6),
    )


def normalize_percentages(scores: Sequence[float]) -> list[float]:
    """Map scores to 0-100 relative to the top hit."""
    if not scores:
        return []
    top = max(scores)
    if top <= 0:
        return [0.0 for _ in scores]
    return [round(100.0 * score / top, 1) for score in scores]
