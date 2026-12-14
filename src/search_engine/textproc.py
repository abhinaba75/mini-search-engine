"""Unicode tokenization and the classic Porter stemmer.

One tokenizer feeds both the SQLite postings table and the Python BM25 scorer,
so a document's term frequencies can never disagree with the query terms.  The
Porter algorithm is the public-domain 1980 formulation by Martin Porter,
re-implemented here (about 120 lines) so every number in the "Why this ranked"
panel can be traced on a whiteboard without a third-party NLP dependency.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

# Letters and digits only: this matches what FTS5's unicode61 tokenizer sees
# for punctuation-adjacent text ("foo-bar" -> foo, bar; "c++" -> c).
TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


@dataclass(frozen=True, slots=True)
class Token:
    """One word occurrence with its original offsets in the source text."""

    text: str
    normalized: str
    stem: str
    start: int
    end: int


def strip_diacritics(value: str) -> str:
    """Fold accents so café, cafe and CAFÉ share one term."""
    if value.isascii():
        return value
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def normalize_word(word: str) -> str:
    return strip_diacritics(word).casefold()


# --------------------------------------------------------------------------- #
# Porter stemmer (Porter, 1980)
# --------------------------------------------------------------------------- #

_VOWELS = frozenset("aeiou")


def _is_consonant(word: str, index: int) -> bool:
    char = word[index]
    if char in _VOWELS:
        return False
    if char == "y":
        return True if index == 0 else not _is_consonant(word, index - 1)
    return True


def _measure(stem: str) -> int:
    """Number of vowel-consonant sequences (Porter's ``m``)."""
    length = len(stem)
    index = 0
    sequences = 0
    while index < length and _is_consonant(stem, index):
        index += 1
    while index < length:
        while index < length and not _is_consonant(stem, index):
            index += 1
        if index >= length:
            break
        sequences += 1
        while index < length and _is_consonant(stem, index):
            index += 1
    return sequences


def _contains_vowel(stem: str) -> bool:
    return any(not _is_consonant(stem, index) for index in range(len(stem)))


def _ends_double_consonant(word: str) -> bool:
    return (
        len(word) >= 2
        and word[-1] == word[-2]
        and _is_consonant(word, len(word) - 1)
    )


def _ends_cvc(word: str) -> bool:
    if len(word) < 3:
        return False
    return (
        _is_consonant(word, len(word) - 3)
        and not _is_consonant(word, len(word) - 2)
        and _is_consonant(word, len(word) - 1)
        and word[-1] not in "wxy"
    )


_STEP2 = (
    ("ational", "ate"),
    ("tional", "tion"),
    ("enci", "ence"),
    ("anci", "ance"),
    ("izer", "ize"),
    ("abli", "able"),
    ("alli", "al"),
    ("entli", "ent"),
    ("eli", "e"),
    ("ousli", "ous"),
    ("ization", "ize"),
    ("ation", "ate"),
    ("ator", "ate"),
    ("alism", "al"),
    ("iveness", "ive"),
    ("fulness", "ful"),
    ("ousness", "ous"),
    ("aliti", "al"),
    ("iviti", "ive"),
    ("biliti", "ble"),
    ("logi", "log"),
)

_STEP3 = (
    ("icate", "ic"),
    ("ative", ""),
    ("alize", "al"),
    ("iciti", "ic"),
    ("ical", "ic"),
    ("ful", ""),
    ("ness", ""),
)

_STEP4 = (
    ("ement", ""),
    ("ance", ""),
    ("ence", ""),
    ("able", ""),
    ("ible", ""),
    ("ment", ""),
    ("ant", ""),
    ("ent", ""),
    ("ion", ""),
    ("ism", ""),
    ("ate", ""),
    ("iti", ""),
    ("ous", ""),
    ("ive", ""),
    ("ize", ""),
    ("al", ""),
    ("er", ""),
    ("ic", ""),
    ("ou", ""),
)


def _step1a(word: str) -> str:
    if word.endswith("sses"):
        return word[:-2]
    if word.endswith("ies"):
        return word[:-2]
    if word.endswith("ss"):
        return word
    if word.endswith("s"):
        return word[:-1]
    return word


def _step1b_post(stem: str) -> str:
    if stem.endswith(("at", "bl", "iz")):
        return stem + "e"
    if _ends_double_consonant(stem) and stem[-1] not in "lsz":
        return stem[:-1]
    if _measure(stem) == 1 and _ends_cvc(stem):
        return stem + "e"
    return stem


def _step1b(word: str) -> str:
    if word.endswith("eed"):
        stem = word[:-3]
        return stem + "ee" if _measure(stem) > 0 else word
    if word.endswith("ed"):
        stem = word[:-2]
        return _step1b_post(stem) if _contains_vowel(stem) else word
    if word.endswith("ing"):
        stem = word[:-3]
        return _step1b_post(stem) if _contains_vowel(stem) else word
    return word


def _step1c(word: str) -> str:
    if word.endswith("y") and _contains_vowel(word[:-1]):
        return word[:-1] + "i"
    return word


def _step2(word: str) -> str:
    for suffix, replacement in _STEP2:
        if not word.endswith(suffix):
            continue
        stem = word[: -len(suffix)]
        if _measure(stem) > 0:
            return stem + replacement
        return word
    return word


def _step3(word: str) -> str:
    for suffix, replacement in _STEP3:
        if not word.endswith(suffix):
            continue
        stem = word[: -len(suffix)]
        if _measure(stem) > 0:
            return stem + replacement
        return word
    return word


def _step4(word: str) -> str:
    for suffix, replacement in _STEP4:
        if not word.endswith(suffix):
            continue
        stem = word[: -len(suffix)]
        if suffix == "ion" and (not stem or stem[-1] not in "st"):
            return word
        if _measure(stem) > 1:
            return stem + replacement
        return word
    return word


def _step5a(word: str) -> str:
    if not word.endswith("e"):
        return word
    stem = word[:-1]
    measure = _measure(stem)
    if measure > 1 or (measure == 1 and not _ends_cvc(stem)):
        return stem
    return word


def _step5b(word: str) -> str:
    if _measure(word) > 1 and word.endswith("ll"):
        return word[:-1]
    return word


def stem(word: str) -> str:
    """Porter-stem a normalized word; non-ASCII and short tokens pass through."""
    word = normalize_word(word)
    if len(word) <= 2 or not word.isascii() or not word.isalpha():
        return word
    word = _step1a(word)
    word = _step1b(word)
    word = _step1c(word)
    word = _step2(word)
    word = _step3(word)
    word = _step4(word)
    word = _step5a(word)
    word = _step5b(word)
    return word


# --------------------------------------------------------------------------- #
# Tokenization helpers
# --------------------------------------------------------------------------- #


def tokenize_with_offsets(text: str) -> list[Token]:
    """Every word occurrence, normalized and stemmed, with source offsets."""
    tokens: list[Token] = []
    for match in TOKEN_RE.finditer(text):
        raw = match.group(0)
        normalized = normalize_word(raw)
        if not normalized:
            continue
        tokens.append(
            Token(
                text=raw,
                normalized=normalized,
                stem=stem(normalized),
                start=match.start(),
                end=match.end(),
            )
        )
    return tokens


def tokenize(text: str) -> list[str]:
    """Stemmed token stream used by the postings index and BM25 statistics."""
    return [token.stem for token in tokenize_with_offsets(text)]


def tokenize_words(text: str) -> list[str]:
    """Normalized (but unstemmed) words, used for display and query terms."""
    return [token.normalized for token in tokenize_with_offsets(text)]


def token_counts(text: str) -> Counter[str]:
    """Stem -> occurrences, computed once per document at ingestion time."""
    return Counter(tokenize(text))


def count_sequence(tokens: Sequence[Token], stems: Sequence[str]) -> int:
    """Count consecutive stem occurrences (an exact phrase, positionally)."""
    width = len(stems)
    if width == 0 or len(tokens) < width:
        return 0
    total = 0
    last_start = len(tokens) - width
    for index in range(last_start + 1):
        if all(tokens[index + offset].stem == stems[offset] for offset in range(width)):
            total += 1
    return total


def count_words(text: str) -> int:
    return len(TOKEN_RE.findall(text))


def unique_in_order(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = item.casefold()
        if key and key not in seen:
            seen.add(key)
            result.append(item)
    return result
