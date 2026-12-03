"""Rapidfuzz "Did you mean?" recovery over the persisted vocabulary."""

from __future__ import annotations

import difflib
from collections.abc import Sequence

from .query_parser import parse_query
from .textproc import stem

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


def suggest_query(
    raw_query: str,
    vocabulary: Sequence[str],
    *,
    score_cutoff: float = DEFAULT_SCORE_CUTOFF,
) -> str | None:
    """Correct unknown words against indexed stems; return None if unchanged."""
    parsed = parse_query(raw_query)
    words = parsed.scoring_terms()
    if not words or not vocabulary:
        return None

    known = set(vocabulary)
    suggestion: list[str] = []
    changed = False
    for word in words:
        key = stem(word)
        if key in known:
            suggestion.append(word)
            continue
        match = _closest(key, vocabulary, score_cutoff)
        if match:
            suggestion.append(match)
            changed = True
        else:
            suggestion.append(word)

    return " ".join(suggestion) if changed else None
