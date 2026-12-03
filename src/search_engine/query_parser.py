"""Quote-aware query parsing and crash-proof SQLite FTS5 query construction.

Raw user text is never interpolated into ``MATCH``.  The parser reduces the
input to normalized word tokens, extracts ``"exact phrases"`` and ``-excluded``
terms, then every FTS5 clause is a double-quoted literal with internal quotes
doubled.  Inputs such as ``c++``, ``foo-bar``, ``NEAR("x"``, ``AND OR NOT``,
``title:hack`` and unbalanced quotes therefore become literal searches instead
of ``OperationalError`` crashes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .textproc import tokenize_words, unique_in_order

_BLANK_WARNING = "Enter a word or phrase to search."
_NO_TOKENS_WARNING = "That query contains no searchable letters or digits."
_EXCLUSIONS_ONLY_WARNING = (
    "Query contains only excluded terms — add a word or phrase to search for."
)
_UNBALANCED_WARNING = (
    "Unbalanced quotation mark — the remaining text was searched as words."
)


@dataclass(slots=True)
class ParsedQuery:
    """Structured result of parsing one search-box string."""

    raw: str
    phrases: list[str] = field(default_factory=list)
    terms: list[str] = field(default_factory=list)
    excluded_phrases: list[str] = field(default_factory=list)
    excluded_terms: list[str] = field(default_factory=list)
    warning: str | None = None

    @property
    def is_empty(self) -> bool:
        return not (self.phrases or self.terms)

    def scoring_terms(self) -> list[str]:
        """All words that contribute to BM25, including phrase words."""
        words = list(self.terms)
        for phrase in self.phrases:
            words.extend(tokenize_words(phrase))
        return unique_in_order(words)

    def to_fts_query(self) -> str | None:
        """Safe FTS5 OR query over positive terms and phrases."""
        clauses: list[str] = []
        for phrase in self.phrases:
            words = tokenize_words(phrase)
            if words:
                clauses.append(_quote(" ".join(words)))
        for term in self.terms:
            if term:
                clauses.append(_quote(term))
        return " OR ".join(clauses) if clauses else None

    def to_phrase_fts_query(self) -> str | None:
        """Safe FTS5 query requiring every parsed phrase (positional AND)."""
        clauses: list[str] = []
        for phrase in self.phrases:
            words = tokenize_words(phrase)
            if words:
                clauses.append(_quote(" ".join(words)))
        return " ".join(clauses) if clauses else None


def _quote(clause: str) -> str:
    """Wrap one literal in FTS5 quotes, doubling any internal quote."""
    cleaned = clause.replace("\x00", " ").replace('"', '""').strip()
    return f'"{cleaned}"'


def _scan(raw: str) -> tuple[list[tuple[str, str, bool]], str | None]:
    """Split raw input into (kind, text, negated) chunks, quotes included."""
    chunks: list[tuple[str, str, bool]] = []
    warning: str | None = None
    index = 0
    length = len(raw)

    while index < length:
        while index < length and raw[index].isspace():
            index += 1
        if index >= length:
            break

        negated = False
        if raw[index] == "-":
            negated = True
            index += 1
            if index >= length:
                break

        if raw[index] == '"':
            closing = raw.find('"', index + 1)
            if closing == -1:
                remainder = raw[index + 1 :].strip()
                if remainder:
                    for piece in remainder.split():
                        chunks.append(("word", piece, negated))
                warning = _UNBALANCED_WARNING
                break
            content = raw[index + 1 : closing].strip()
            if content:
                chunks.append(("phrase", content, negated))
            index = closing + 1
            continue

        start = index
        while index < length and not raw[index].isspace() and raw[index] != '"':
            index += 1
        word = raw[start:index].strip()
        if word:
            chunks.append(("word", word, negated))

        if index < length and raw[index] == '"':
            closing = raw.find('"', index + 1)
            if closing == -1:
                remainder = raw[index + 1 :].strip()
                if remainder:
                    for piece in remainder.split():
                        chunks.append(("word", piece, negated))
                warning = _UNBALANCED_WARNING
                break
            content = raw[index + 1 : closing].strip()
            if content:
                chunks.append(("phrase", content, negated))
            index = closing + 1

    return chunks, warning


def parse_query(raw: str) -> ParsedQuery:
    """Parse a search string without ever raising on hostile punctuation."""
    text = (raw or "").strip()
    if not text:
        return ParsedQuery(raw=raw or "", warning=_BLANK_WARNING)

    chunks, warning = _scan(text)
    parsed = ParsedQuery(raw=raw or "", warning=warning)

    terms: list[str] = []
    excluded_terms: list[str] = []
    phrases: list[str] = []
    excluded_phrases: list[str] = []

    for kind, chunk, negated in chunks:
        if kind == "phrase":
            words = tokenize_words(chunk)
            if not words:
                continue
            if negated:
                excluded_phrases.append(chunk)
            else:
                phrases.append(chunk)
        else:
            for word in tokenize_words(chunk):
                if negated:
                    excluded_terms.append(word)
                else:
                    terms.append(word)

    parsed.terms = unique_in_order(terms)
    parsed.excluded_terms = unique_in_order(excluded_terms)
    parsed.phrases = unique_in_order(phrases)
    parsed.excluded_phrases = unique_in_order(excluded_phrases)

    if not parsed.phrases and not parsed.terms:
        if parsed.excluded_terms or parsed.excluded_phrases:
            parsed.warning = _EXCLUSIONS_ONLY_WARNING
        else:
            parsed.warning = _NO_TOKENS_WARNING
    return parsed
