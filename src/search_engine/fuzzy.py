"""Rapidfuzz "Did you mean?" recovery over the persisted vocabulary."""

from __future__ import annotations

import difflib
from collections.abc import Sequence

from .query_parser import _scan
from .textproc import stem, tokenize_with_offsets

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


def _match_case(original: str, replacement: str) -> str:
    if original.isupper():
        return replacement.upper()
    if len(original) > 1 and original[0].isupper() and original[1:].islower():
        return replacement.capitalize()
    return replacement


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
        return _match_case(word, match), True
    return word, False


def suggest_query(
    raw_query: str,
    vocabulary: Sequence[str],
    *,
    score_cutoff: float = DEFAULT_SCORE_CUTOFF,
) -> str | None:
    """Correct unknown words against indexed stems; return None if unchanged.

    The rebuilt query keeps the original chunk order, quotes, exclusions and
    the spelling of words whose stem is already indexed. Corrected words use
    the closest vocabulary entry, which is an indexed stem because the index
    stores no separate display words.
    """
    text = (raw_query or "").strip()
    if not text or not vocabulary:
        return None
    chunks, _warning = _scan(text)
    if not chunks:
        return None

    known = set(vocabulary)
    changed = False

    def correct_text(value: str) -> tuple[str, bool]:
        nonlocal changed
        tokens = tokenize_with_offsets(value)
        pieces: list[str] = []
        last = 0
        for token in tokens:
            pieces.append(value[last : token.start])
            replacement, was_changed = _correct_word(
                token.text, known, vocabulary, score_cutoff
            )
            changed = changed or was_changed
            pieces.append(replacement)
            last = token.end
        pieces.append(value[last:])
        return "".join(pieces), bool(tokens)

    parts: list[str] = []
    for kind, chunk, negated in chunks:
        corrected, has_tokens = correct_text(chunk)
        if not has_tokens:
            continue
        corrected = " ".join(corrected.split())
        if kind == "phrase":
            corrected = f'"{corrected}"'
        parts.append(f"-{corrected}" if negated else corrected)

    return " ".join(parts) if changed and parts else None
