"""Turn non-plain-text documents into the text the indexer understands.

Everything else in the reader assumes a note is text. This module produces
that text from the containers people also keep in a notes folder:

* HTML/markup - strip tags, scripts and styles with the standard library.
* Source code and structured text - already text, so no extraction is needed;
  the extension sets here only decide what the reader accepts.
* DOCX - a ZIP holding ``word/document.xml``; pull the ``w:t`` runs out of it.
* PDF - delegate to ``pypdf`` and concatenate the page text.

Rejections carry one of the existing ``SkipReason`` values so the wire format
and the skipped-files drawer stay unchanged.
"""

from __future__ import annotations

import html
import io
import re
import zipfile
import zlib
from html.parser import HTMLParser

HTML_EXTENSIONS = frozenset({".html", ".htm", ".xhtml"})
PDF_EXTENSIONS = frozenset({".pdf"})
DOCX_EXTENSIONS = frozenset({".docx"})

# Code and structured text are read verbatim; these extensions only widen the
# gate. Markup-like formats (.html) and containers (.pdf/.docx) are handled
# separately above.
SOURCE_EXTENSIONS = frozenset(
    {
        ".bash",
        ".bat",
        ".c",
        ".cc",
        ".cfg",
        ".cjs",
        ".clj",
        ".cmd",
        ".conf",
        ".cpp",
        ".cs",
        ".css",
        ".cxx",
        ".dart",
        ".erl",
        ".ex",
        ".exs",
        ".fish",
        ".go",
        ".gradle",
        ".groovy",
        ".h",
        ".hpp",
        ".hs",
        ".ini",
        ".java",
        ".jl",
        ".js",
        ".json",
        ".jsonc",
        ".jsx",
        ".kt",
        ".kts",
        ".less",
        ".lua",
        ".m",
        ".mjs",
        ".mm",
        ".php",
        ".pl",
        ".ps1",
        ".py",
        ".pyi",
        ".r",
        ".rb",
        ".rs",
        ".sass",
        ".scala",
        ".scss",
        ".sh",
        ".sql",
        ".svelte",
        ".swift",
        ".toml",
        ".ts",
        ".tsx",
        ".vue",
        ".xml",
        ".yaml",
        ".yml",
        ".zsh",
    }
)


class ExtractionError(Exception):
    """A container that could not produce usable text."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


_BLOCK_TAGS = frozenset(
    {
        "address",
        "article",
        "aside",
        "blockquote",
        "br",
        "dd",
        "div",
        "dl",
        "dt",
        "figcaption",
        "figure",
        "footer",
        "form",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "li",
        "main",
        "nav",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "tbody",
        "td",
        "tfoot",
        "th",
        "thead",
        "tr",
        "ul",
    }
)
_SKIPPED_TAGS = frozenset({"script", "style", "noscript", "template", "svg"})

_DOCX_TEXT_RUN = re.compile(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", re.DOTALL)
_DOCX_PARAGRAPH_END = "</w:p>"

# Word writes a tab or a line break as an empty element beside ``w:t``, not as
# whitespace inside it. Only ``w:t`` content is collected, so without this the
# words on either side of a tab run together ("RankingBM25"). Turning each of
# them into a one-space text run keeps the join readable.
_DOCX_INLINE_BREAK = re.compile(r"<w:(?:tab|br|cr)(?:\s[^>]*)?/>")
_DOCX_BREAK_RUN = "<w:t> </w:t>"
_PASSWORD_PROTECTED_MSG = "PDF is password-protected."


class _HTMLText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skipping = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIPPED_TAGS:
            self._skipping += 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIPPED_TAGS:
            self._skipping = max(0, self._skipping - 1)
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skipping:
            self.parts.append(data)


def html_to_text(source: str) -> str:
    """Return visible text with scripts, styles and markup removed."""
    parser = _HTMLText()
    parser.feed(source)
    parser.close()
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line)


def extract_docx(raw: bytes, max_bytes: int) -> str:
    """Return the body text of a Word document.

    ``word/document.xml`` is inflated with a size guard so a small archive
    cannot expand into an unbounded amount of work.
    """
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            try:
                info = archive.getinfo("word/document.xml")
            except KeyError as exc:
                raise ExtractionError(
                    "binary_file",
                    "Not a Word document: word/document.xml is missing.",
                ) from exc
            if info.file_size > max_bytes * 20:
                raise ExtractionError(
                    "file_too_large",
                    "Word document body expands beyond the extraction limit.",
                )
            xml = archive.read(info)
    except ExtractionError:
        raise
    except (
        zipfile.BadZipFile,
        zipfile.LargeZipFile,
        OSError,
        EOFError,
        RuntimeError,
        ValueError,
        zlib.error,
    ) as exc:
        raise ExtractionError("binary_file", "Not a readable DOCX archive.") from exc

    text = _DOCX_INLINE_BREAK.sub(_DOCX_BREAK_RUN, xml.decode("utf-8", "replace"))
    paragraphs: list[str] = []
    for chunk in text.split(_DOCX_PARAGRAPH_END):
        runs = _DOCX_TEXT_RUN.findall(chunk)
        if runs:
            paragraphs.append(html.unescape("".join(runs)))
    return "\n".join(paragraph.strip() for paragraph in paragraphs if paragraph.strip())


def extract_pdf(raw: bytes) -> str:
    """Return the text of a PDF, page by page.

    Image-only (scanned) PDFs yield an empty string; the caller reports that
    as an unindexable empty document rather than pretending it indexed text.
    """
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise ExtractionError(
            "binary_file",
            "PDF support requires the pypdf package.",
        ) from exc

    try:
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted:
            try:
                decrypt_result = reader.decrypt("")
            except Exception as exc:  # noqa: BLE001 - any failure means locked
                raise ExtractionError(
                    "io_error", _PASSWORD_PROTECTED_MSG
                ) from exc
            if not decrypt_result:
                raise ExtractionError("io_error", _PASSWORD_PROTECTED_MSG)
        pages = [page.extract_text() or "" for page in reader.pages]
    except ExtractionError:
        raise
    except Exception as exc:  # noqa: BLE001 - malformed PDFs raise many types
        raise ExtractionError("io_error", f"PDF could not be parsed: {exc}") from exc

    return "\n\n".join(page.strip() for page in pages if page.strip())
