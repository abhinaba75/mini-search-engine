from __future__ import annotations

import re

from search_engine.snippets import count_phrase_occurrences, make_snippets

MARK_TAG_RE = re.compile(r"<[^>]+>")


def _tags(snippet: str) -> set[str]:
    return set(MARK_TAG_RE.findall(snippet))


def test_only_mark_tags_are_emitted() -> None:
    text = "<script>alert('xss')</script> The search engine finds notes safely."
    snippets = make_snippets(text, ["search", "engine"], ["search engine"])
    joined = " ".join(snippets)
    assert "<script>" not in joined
    assert "&lt;script&gt;" in joined
    assert _tags(joined) <= {"<mark>", "</mark>"}
    assert "<mark>search engine</mark>" in joined


def test_phrase_is_highlighted_as_one_span() -> None:
    snippets = make_snippets(
        "An exact phrase search keeps the search engine honest.",
        ["search", "engine"],
        ["search engine"],
    )
    assert snippets
    assert "<mark>search engine</mark>" in snippets[0]


def test_two_non_overlapping_windows_for_distant_matches() -> None:
    text = (
        "alpha " + "filler words here " * 40 + "beta " + "more filler " * 40
    )
    snippets = make_snippets(text, ["alpha", "beta"])
    assert len(snippets) == 2
    assert "<mark>alpha</mark>" in snippets[0]
    assert "<mark>beta</mark>" in snippets[1]


def test_no_match_returns_a_readable_fallback() -> None:
    snippets = make_snippets("A note with no matching words at all.", ["zebra"])
    assert len(snippets) == 1
    assert "note with no matching" in snippets[0]
    assert "<mark>" not in snippets[0]


def test_empty_text_returns_no_snippets() -> None:
    assert make_snippets("   ", ["search"]) == []


def test_phrase_occurrence_counter_is_positional() -> None:
    text = "search engine, then search engine again; search alone does not count."
    assert count_phrase_occurrences(text, "search engine") == 2
    assert count_phrase_occurrences(text, "engine search") == 0
    assert count_phrase_occurrences(text, "") == 0


def test_accents_and_inflections_are_highlighted() -> None:
    text = "The café ran searching jobs while the search engine indexed."
    snippets = make_snippets(text, ["cafe", "search"], [])
    joined = " ".join(snippets)
    assert "<mark>café</mark>" in joined
    assert "<mark>searching</mark>" in joined


def test_max_snippets_zero_returns_no_excerpts() -> None:
    assert make_snippets("A searchable note.", ["search"], max_snippets=0) == []


def test_short_text_is_not_given_ellipses() -> None:
    snippets = make_snippets("Short search note.", ["search"], window=500)
    assert snippets == ["Short <mark>search</mark> note."]


def test_markup_inside_a_matched_word_stays_escaped() -> None:
    text = "<script>alert(1)</script> search"
    snippets = make_snippets(text, ["script", "search"])
    joined = " ".join(snippets)
    assert "<script>" not in joined
    assert "&lt;" in joined and "&gt;" in joined
    assert _tags(joined) <= {"<mark>", "</mark>"}
