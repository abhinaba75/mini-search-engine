"""Resilient folder reader: one bad file never aborts a scan.

Pipeline per file: path/symlink hygiene -> size and empty guards -> BOM-aware
binary sniffing -> strict UTF-8 / charset-normalizer / latin-1 cascade ->
SHA-256 hashing and a stemmed token count.  Every rejection becomes a
``SkippedFile`` with a machine reason and a human detail for the UI drawer.
"""

from __future__ import annotations

import codecs
import hashlib
import os
import stat
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .contracts import SkipReason, SkippedFile
from .extract import (
    DOCX_EXTENSIONS,
    HTML_EXTENSIONS,
    PDF_EXTENSIONS,
    SOURCE_EXTENSIONS,
    ExtractionError,
    extract_docx,
    extract_pdf,
    html_to_text,
)
from .textproc import token_counts

DEFAULT_MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB

# Only text-note extensions are candidates; everything else is ignored rather
# than reported as a failure (a notes folder often contains images or config).
TEXT_EXTENSIONS = frozenset(
    {".txt", ".md", ".markdown", ".text", ".rst", ".log", ".org", ".csv", ".tsv"}
)

# Everything the reader accepts, including formats whose text must first be
# pulled out of a markup tree, a ZIP container or a PDF object graph.
SUPPORTED_EXTENSIONS = (
    TEXT_EXTENSIONS | SOURCE_EXTENSIONS | HTML_EXTENSIONS | PDF_EXTENSIONS | DOCX_EXTENSIONS
)

_SKIP_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "env",
        "node_modules",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".idea",
        ".vscode",
        ".next",
        ".nuxt",
        "dist",
        "build",
        "target",
        "coverage",
    }
)

_CONTROL_ALLOWED = frozenset({9, 10, 12, 13, 27})  # tab, LF, FF, CR, ESC

# UTF-32 BOMs must be tested before UTF-16: b"\xff\xfe" is a prefix of the
# UTF-32-LE BOM, and valid UTF-16 notes contain NUL bytes in ASCII text.
_BOMS = (
    (codecs.BOM_UTF32_LE, "utf-32"),
    (codecs.BOM_UTF32_BE, "utf-32"),
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)


@dataclass(slots=True)
class ExtractedDocument:
    """A successfully read note, ready for SQLite."""

    path: str
    relative_path: str
    filename: str
    content: str
    content_hash: str
    mtime: float
    size_bytes: int
    encoding: str
    modified_at: str
    term_counts: Counter[str] = field(default_factory=Counter)

    @property
    def token_count(self) -> int:
        return sum(self.term_counts.values())


@dataclass(slots=True)
class ScanResult:
    folder_path: str
    documents: list[ExtractedDocument] = field(default_factory=list)
    skipped: list[SkippedFile] = field(default_factory=list)
    total_scanned: int = 0
    scanned_paths: set[str] = field(default_factory=set)


class _SkipFile(Exception):
    def __init__(self, reason: SkipReason, detail: str) -> None:
        super().__init__(detail)
        self.reason: SkipReason = reason
        self.detail = detail


def _decode_bytes(raw: bytes) -> tuple[str, str]:
    """Return (text, encoding) or raise a classified skip."""
    for bom, encoding in _BOMS:
        if raw.startswith(bom):
            try:
                return raw.decode(encoding), encoding
            except UnicodeDecodeError as exc:
                raise _SkipFile(
                    "unreadable_encoding",
                    f"{encoding} BOM found but decoding failed: {exc.reason}.",
                ) from exc

    sample = raw[:8192]
    nul = sample.find(b"\x00")
    if nul != -1:
        raise _SkipFile(
            "binary_file",
            f"NUL byte found at offset {nul} in the first {len(sample)} bytes.",
        )
    controls = sum(
        1 for byte in sample if byte < 32 and byte not in _CONTROL_ALLOWED
    )
    if sample and controls / len(sample) > 0.30:
        raise _SkipFile(
            "binary_file",
            f"{controls * 100 // len(sample)}% non-text control bytes in the sample.",
        )

    try:
        return raw.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        pass

    try:  # charset-normalizer detects legacy encodings (latin-1, cp1252, ...)
        from charset_normalizer import from_bytes

        best = from_bytes(raw).best()
        if best is not None:
            text = str(best)
            if text:
                return text, best.encoding or "detected"
    except Exception:  # noqa: BLE001 - detection is best effort by definition
        pass

    try:
        return raw.decode("latin-1"), "latin-1"
    except UnicodeDecodeError as exc:  # pragma: no cover - latin-1 is total
        raise _SkipFile(
            "unreadable_encoding", f"Could not decode the file: {exc.reason}."
        ) from exc


def _extract_text(raw: bytes, suffix: str, max_bytes: int) -> tuple[str, str]:
    """Return ``(text, encoding)`` for a supported file's bytes."""
    try:
        if suffix in PDF_EXTENSIONS:
            return extract_pdf(raw), "pdf"
        if suffix in DOCX_EXTENSIONS:
            return extract_docx(raw, max_bytes), "docx"
    except ExtractionError as exc:
        raise _SkipFile(exc.reason, exc.detail) from exc

    text, encoding = _decode_bytes(raw)
    if suffix in HTML_EXTENSIONS:
        return html_to_text(text), encoding
    return text, encoding


def _read_file(path: str, folder: Path, max_bytes: int, suffix: str) -> ExtractedDocument:
    name = os.path.basename(path)
    try:
        lst = os.lstat(path)
    except FileNotFoundError as exc:
        raise _SkipFile("broken_symlink", "The file disappeared during the scan.") from exc
    except PermissionError as exc:
        raise _SkipFile("permission_denied", "[Errno 13] Permission denied.") from exc
    except OSError as exc:
        raise _SkipFile("io_error", str(exc)) from exc

    if stat.S_ISLNK(lst.st_mode):
        if not os.path.exists(path):
            raise _SkipFile("broken_symlink", "Symbolic link target does not exist.")
        # os.walk(followlinks=False) exposes symlinked files, and opening one
        # would read its target. A link that escapes the selected folder would
        # index content the user did not choose, so reject it explicitly.
        try:
            target = Path(path).resolve(strict=True)
            target.relative_to(folder)
        except (OSError, RuntimeError) as exc:
            raise _SkipFile("broken_symlink", "Symbolic link could not be resolved.") from exc
        except ValueError as exc:
            raise _SkipFile(
                "io_error",
                "Symbolic link points outside the indexed folder; skipped for safety.",
            ) from exc

    try:
        size = os.path.getsize(path)
    except PermissionError as exc:
        raise _SkipFile("permission_denied", "[Errno 13] Permission denied.") from exc
    except FileNotFoundError as exc:
        raise _SkipFile("broken_symlink", "The link target is missing.") from exc
    except OSError as exc:
        raise _SkipFile("io_error", str(exc)) from exc

    if size == 0:
        raise _SkipFile("empty_file", "0 bytes — nothing to index.")
    if size > max_bytes:
        raise _SkipFile(
            "file_too_large",
            f"{size / (1024 * 1024):.2f} MB exceeds the {max_bytes // (1024 * 1024)} MB limit.",
        )

    try:
        with open(path, "rb") as handle:
            raw = handle.read(max_bytes + 1)
    except PermissionError as exc:
        raise _SkipFile(
            "permission_denied", "[Errno 13] Permission denied while opening the file."
        ) from exc
    except IsADirectoryError as exc:
        raise _SkipFile("io_error", "Path is a directory, not a file.") from exc
    except FileNotFoundError as exc:
        raise _SkipFile("broken_symlink", "The file disappeared during the scan.") from exc
    except OSError as exc:
        raise _SkipFile("io_error", str(exc)) from exc

    if not raw:
        raise _SkipFile("empty_file", "0 bytes — nothing to index.")
    if len(raw) > max_bytes:
        raise _SkipFile(
            "file_too_large",
            f"File grew beyond the {max_bytes // (1024 * 1024)} MB limit while reading.",
        )

    text, encoding = _extract_text(raw, suffix, max_bytes)
    if not text.strip():
        if suffix in PDF_EXTENSIONS:
            raise _SkipFile(
                "empty_file",
                "No extractable text — the PDF may be a scan of images.",
            )
        if suffix in DOCX_EXTENSIONS:
            raise _SkipFile("empty_file", "The Word document body contains no text.")
        raise _SkipFile("empty_file", "File contains only whitespace.")

    terms = token_counts(text)
    if not terms:
        raise _SkipFile("empty_file", "File contains no searchable words.")

    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = 0.0

    absolute = os.path.abspath(path)
    try:
        relative = Path(absolute).relative_to(folder).as_posix()
    except ValueError:
        relative = name

    return ExtractedDocument(
        path=absolute,
        relative_path=relative,
        filename=name,
        content=text,
        content_hash=hashlib.sha256(raw).hexdigest(),
        mtime=mtime,
        size_bytes=len(raw),
        encoding=encoding,
        modified_at=datetime.fromtimestamp(
            mtime, tz=timezone.utc
        ).isoformat(timespec="seconds"),
        term_counts=terms,
    )


def scan_folder(
    folder_path: str | Path,
    *,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> ScanResult:
    """Walk a folder and return every readable note plus visible skips."""
    folder = Path(folder_path).expanduser()
    if not folder.exists():
        raise FileNotFoundError(f"Folder does not exist: {folder}")
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a directory: {folder}")
    folder = folder.resolve()

    result = ScanResult(folder_path=str(folder))

    def _on_error(error: OSError) -> None:
        target = getattr(error, "filename", None) or str(folder)
        result.skipped.append(
            SkippedFile(
                path=os.path.abspath(str(target)),
                filename=os.path.basename(str(target)) or str(target),
                reason="io_error",
                detail=str(error),
            )
        )

    for root, dirnames, filenames in os.walk(
        folder, topdown=True, onerror=_on_error, followlinks=False
    ):
        dirnames[:] = sorted(
            name
            for name in dirnames
            if name not in _SKIP_DIRS
            and not name.startswith(".")
            and not os.path.islink(os.path.join(root, name))
        )

        for name in sorted(filenames):
            if name.startswith("."):
                continue
            suffix = Path(name).suffix.lower()
            if suffix not in SUPPORTED_EXTENSIONS:
                continue

            path = os.path.join(root, name)
            result.total_scanned += 1
            result.scanned_paths.add(os.path.abspath(path))
            try:
                result.documents.append(_read_file(path, folder, max_file_bytes, suffix))
            except _SkipFile as skip:
                result.skipped.append(
                    SkippedFile(
                        path=os.path.abspath(path),
                        filename=name,
                        reason=skip.reason,
                        detail=skip.detail,
                    )
                )

    result.skipped.sort(key=lambda item: item.path)
    result.documents.sort(key=lambda item: item.path)
    return result
