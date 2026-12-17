"""Rapidfuzz "Did you mean?" recovery over the persisted vocabulary."""

from __future__ import annotations

import difflib
from collections.abc import Sequence

from .query_parser import parse_query
from .textproc import stem, tokenize_words

DEFAULT_SCORE_CUTOFF = 72.0


def _closest(term: str, vocabulary: Sequence[str], cutoff: float) -> str | None:
    if not vocabulary:
        return None
    try:
        from rapidfuzz import fuzz, process

        match = process.extractOne(
            term, vocabulary, scorer=fuzz.ratio, score_cutoff=cutoff
        )
        if match:
            return str(match[0])
        return None
    except ImportError:  # pragma: no cover - rapidfuzz is a declared dependency
        match = difflib.get_close_matches(term, list(vocabulary), n=1, cutoff=0.75)
        return match[0] if match else None


def _correct_word(
    word: str,
    known: set[str],
    vocabulary: Sequence[str],
    cutoff: float,
) -> tuple[str, bool]:
    key = stem(word)
    if key in known:
        return word, False
    match = _closest(key, vocabulary, cutoff)
    if match:
        return match, True
    return word, False


def suggest_query(
    raw_query: str,
    vocabulary: Sequence[str],
    *,
    score_cutoff: float = DEFAULT_SCORE_CUTOFF,
) -> str | None:
    """Correct unknown words against indexed stems; return None if unchanged."""
    parsed = parse_query(raw_query)
    if not parsed.scoring_terms() or not vocabulary:
        return None

    known = set(vocabulary)
    changed = False

    def correct(word: str) -> str:
        nonlocal changed
        corrected, was_changed = _correct_word(word, known, vocabulary, score_cutoff)
        changed = changed or was_changed
        return corrected

    parts: list[str] = []
    for phrase in parsed.phrases:
        words = [correct(word) for word in tokenize_words(phrase)]
        if words:
            parts.append(f'"{" ".join(words)}"')
    for term in parsed.terms:
        parts.append(correct(term))
    for phrase in parsed.excluded_phrases:
        words = [correct(word) for word in tokenize_words(phrase)]
        if words:
            parts.append(f'-\"{" ".join(words)}\"')
    for term in parsed.excluded_terms:
        parts.append(f"-{correct(term)}")

    return " ".join(parts) if changed and parts else None
