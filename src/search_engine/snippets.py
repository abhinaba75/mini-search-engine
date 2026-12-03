"""HTML-safe multi-window snippets.

Two non-overlapping ~180-character excerpts per document, centered on the
densest cluster of matches.  Document text is HTML-escaped before any markup
is added; the only tags this module ever emits are ``<mark>`` and ``</mark>``.
Notes containing ``<script>`` or ``vector<int>`` therefore render literally.
"""

from __future__ import annotations

import html
import re
from collections.abc import Sequence

from .textproc import Token, count_sequence, stem, tokenize, tokenize_with_offsets

DEFAULT_WINDOW = 180
DEFAULT_MAX_SNIPPETS = 2


def count_phrase_occurrences(text: str, phrase: str) -> int:
    """Positional phrase count using the same stems as the postings index."""
    stems = tokenize(phrase)
    if not stems:
        return 0
    return count_sequence(tokenize_with_offsets(text), stems)


def _phrase_spans(tokens: Sequence[Token], stems: Sequence[str]) -> list[tuple[int, int]]:
    width = len(stems)
    if width == 0 or len(tokens) < width:
        return []
    spans: list[tuple[int, int]] = []
    for index in range(len(tokens) - width + 1):
        if all(tokens[index + offset].stem == stems[offset] for offset in range(width)):
            spans.append((tokens[index].start, tokens[index + width - 1].end))
    return spans


def _merge(spans: list[tuple[int, int, int]]) -> list[tuple[int, int, int]]:
    """Merge overlapping/adjacent match spans, keeping the strongest weight."""
    if not spans:
        return []
    ordered = sorted(spans, key=lambda item: (item[0], -item[1]))
    merged: list[tuple[int, int, int]] = [ordered[0]]
    for start, end, weight in ordered[1:]:
        last_start, last_end, last_weight = merged[-1]
        if start < last_end:
            merged[-1] = (last_start, max(last_end, end), max(last_weight, weight))
        else:
            merged.append((start, end, weight))
    return merged


def _snap(text: str, start: int, end: int) -> tuple[int, int]:
    """Nudge window edges to whitespace so words are not cut in half."""
    length = len(text)
    start = max(0, min(start, length))
    end = max(start, min(end, length))
    if start > 0:
        space = text.find(" ", start, min(length, start + 30))
        if space != -1:
            start = space + 1
    if end < length:
        space = text.rfind(" ", max(start, end - 30), end)
        if space != -1:
            end = space
    if end <= start:
        end = min(length, start + 60)
    return start, end


def _render(
    text: str,
    start: int,
    end: int,
    spans: Sequence[tuple[int, int, int]],
) -> str:
    start, end = _snap(text, start, end)
    pieces: list[tuple[str, bool]] = []
    cursor = start
    for span_start, span_end, _weight in spans:
        if span_end <= start or span_start >= end:
            continue
        span_start = max(span_start, start)
        span_end = min(span_end, end)
        if span_start > cursor:
            pieces.append((text[cursor:span_start], False))
        if span_end > span_start:
            pieces.append((text[span_start:span_end], True))
            cursor = span_end
    if cursor < end:
        pieces.append((text[cursor:end], False))

    rendered = "".join(
        f"<mark>{html.escape(chunk, quote=False)}</mark>"
        if marked
        else html.escape(chunk, quote=False)
        for chunk, marked in pieces
        if chunk
    )
    rendered = re.sub(r"\s+", " ", rendered).strip()
    if not rendered:
        return ""
    prefix = "… " if start > 0 else ""
    suffix = " …" if end < len(text) else ""
    return f"{prefix}{rendered}{suffix}"


def make_snippets(
    text: str,
    terms: Sequence[str],
    phrases: Sequence[str] = (),
    *,
    max_snippets: int = DEFAULT_MAX_SNIPPETS,
    window: int = DEFAULT_WINDOW,
) -> list[str]:
    """Return up to ``max_snippets`` escaped HTML excerpts with <mark> spans."""
    if not text.strip() or max_snippets <= 0:
        return []

    tokens = tokenize_with_offsets(text)
    term_stems = {stem(term) for term in terms if term.strip()}
    phrase_stems = [stems for stems in (tokenize(phrase) for phrase in phrases) if stems]

    spans: list[tuple[int, int, int]] = []
    for token in tokens:
        if token.stem in term_stems:
            spans.append((token.start, token.end, 1))
    for stems in phrase_stems:
        weight = 2 + len(stems)
        for start, end in _phrase_spans(tokens, stems):
            spans.append((start, end, weight))

    if not spans:
        return [_render(text, 0, window, [])] if text.strip() else []

    merged = _merge(spans)

    candidates: list[tuple[int, int, int]] = []
    for start, end, _weight in merged:
        window_start = max(0, start - 60)
        window_end = min(len(text), max(window_start + window, end + 40))
        density = sum(
            weight
            for other_start, other_end, weight in merged
            if other_end > window_start and other_start < window_end
        )
        candidates.append((density, window_start, window_end))

    candidates.sort(key=lambda item: (-item[0], item[1]))
    chosen: list[tuple[int, int]] = []
    for _density, window_start, window_end in candidates:
        if any(
            window_start < existing_end and window_end > existing_start
            for existing_start, existing_end in chosen
        ):
            continue
        chosen.append((window_start, window_end))
        if len(chosen) >= max_snippets:
            break

    if not chosen:
        return [_render(text, 0, window, merged)]

    chosen.sort()
    snippets = [
        _render(text, start, end, merged)
        for start, end in chosen
    ]
    return [snippet for snippet in snippets if snippet]
