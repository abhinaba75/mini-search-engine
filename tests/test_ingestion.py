from __future__ import annotations

import codecs
import os
from pathlib import Path

import pytest

from search_engine.ingestion import scan_folder


def _by_name(result) -> dict[str, object]:
    return {document.filename: document for document in result.documents}


def _skip_reasons(result) -> dict[str, str]:
    return {item.filename: item.reason for item in result.skipped}


def test_utf16_and_utf32_bom_notes_are_indexed(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    utf16_text = "Phrase search keeps the search engine honest."
    utf32_text = "A UTF-32 note that mentions the inverted index."
    (folder / "u16.txt").write_bytes(
        codecs.BOM_UTF16_LE + utf16_text.encode("utf-16-le")
    )
    (folder / "u32.txt").write_bytes(
        codecs.BOM_UTF32_BE + utf32_text.encode("utf-32-be")
    )

    result = scan_folder(folder)
    documents = _by_name(result)

    assert set(documents) == {"u16.txt", "u32.txt"}
    assert documents["u16.txt"].content == utf16_text
    assert documents["u16.txt"].encoding == "utf-16"
    assert documents["u32.txt"].content == utf32_text
    assert documents["u32.txt"].encoding == "utf-32"
    assert result.skipped == []


def test_binary_file_disguised_as_text_is_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "fake_image.txt").write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x10"
    )
    result = scan_folder(folder)
    assert result.documents == []
    assert _skip_reasons(result) == {"fake_image.txt": "binary_file"}


def test_empty_and_whitespace_files_are_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "empty.txt").write_bytes(b"")
    (folder / "whitespace.txt").write_text("  \n\t \n", encoding="utf-8")
    result = scan_folder(folder)
    assert result.documents == []
    assert _skip_reasons(result) == {
        "empty.txt": "empty_file",
        "whitespace.txt": "empty_file",
    }


def test_latin1_note_is_decoded(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "cafe.txt").write_bytes("Le café crème note about search.".encode("latin-1"))
    result = scan_folder(folder)
    documents = _by_name(result)
    assert "cafe.txt" in documents
    assert "café" in documents["cafe.txt"].content
    assert "search" in documents["cafe.txt"].content


def test_nested_directories_are_scanned(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    nested = folder / "deep" / "deeper"
    nested.mkdir(parents=True)
    (nested / "note.txt").write_text("nested search note", encoding="utf-8")
    result = scan_folder(folder)
    documents = _by_name(result)
    assert documents["note.txt"].relative_path == "deep/deeper/note.txt"


def test_broken_symlink_is_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    link = folder / "broken.txt"
    try:
        os.symlink(folder / "missing-target.txt", link)
    except (OSError, NotImplementedError):  # pragma: no cover - platform without symlinks
        pytest.skip("symlinks are unavailable on this platform")
    result = scan_folder(folder)
    assert _skip_reasons(result) == {"broken.txt": "broken_symlink"}


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read chmod-000 files")
def test_permission_denied_is_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    secret = folder / "secret.txt"
    secret.write_text("unreadable search note", encoding="utf-8")
    secret.chmod(0)
    try:
        result = scan_folder(folder)
        assert result.documents == []
        assert _skip_reasons(result) == {"secret.txt": "permission_denied"}
    finally:
        secret.chmod(0o644)


def test_oversized_file_is_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "big.txt").write_text("search " * 100, encoding="utf-8")
    result = scan_folder(folder, max_file_bytes=50)
    assert _skip_reasons(result) == {"big.txt": "file_too_large"}


def test_unsupported_extensions_are_ignored_silently(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "image.png").write_bytes(b"\x89PNG")
    (folder / "note.txt").write_text("search note", encoding="utf-8")
    result = scan_folder(folder)
    assert result.total_scanned == 1
    assert [document.filename for document in result.documents] == ["note.txt"]


def test_missing_or_non_directory_paths_raise(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        scan_folder(tmp_path / "missing")
    file_path = tmp_path / "file.txt"
    file_path.write_text("search", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        scan_folder(file_path)


def test_hidden_files_and_build_directories_are_ignored(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    (folder / "node_modules" / "dep").mkdir(parents=True)
    (folder / "node_modules" / "dep" / "note.txt").write_text(
        "dependency search note", encoding="utf-8"
    )
    (folder / ".git").mkdir()
    (folder / ".git" / "note.txt").write_text("git search note", encoding="utf-8")
    (folder / ".hidden.txt").write_text("hidden search note", encoding="utf-8")
    (folder / "visible.txt").write_text("visible search note", encoding="utf-8")

    result = scan_folder(folder)

    assert [document.filename for document in result.documents] == ["visible.txt"]
    assert result.total_scanned == 1
    assert result.skipped == []


def test_symlink_that_escapes_the_folder_is_skipped(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    target = outside / "secret.txt"
    target.write_text("a note the user did not select", encoding="utf-8")

    folder = tmp_path / "notes"
    folder.mkdir()
    link = folder / "leak.txt"
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):  # pragma: no cover - no symlink support
        pytest.skip("symlinks are unavailable on this platform")

    result = scan_folder(folder)

    assert result.documents == []
    assert _skip_reasons(result) == {"leak.txt": "io_error"}
    detail = result.skipped[0].detail
    assert "outside the indexed folder" in detail


def test_file_without_searchable_words_is_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "symbols.txt").write_text("--- *** !!! ... ---\n", encoding="utf-8")

    result = scan_folder(folder)

    assert result.documents == []
    assert _skip_reasons(result) == {"symbols.txt": "empty_file"}
    assert result.skipped[0].detail == "File contains no searchable words."


def test_symlink_to_a_file_inside_the_folder_is_indexed(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    target = folder / "real.txt"
    target.write_text("search inside the selected folder", encoding="utf-8")
    link = folder / "alias.txt"
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):  # pragma: no cover
        pytest.skip("symlinks are unavailable on this platform")

    result = scan_folder(folder)
    documents = _by_name(result)

    assert set(documents) == {"real.txt", "alias.txt"}
    assert documents["alias.txt"].content == "search inside the selected folder"
    assert documents["alias.txt"].relative_path == "alias.txt"
    assert result.skipped == []


def test_symlinked_directory_is_not_followed(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "hidden.txt").write_text("outside note", encoding="utf-8")

    folder = tmp_path / "notes"
    folder.mkdir()
    link = folder / "linked"
    try:
        os.symlink(outside, link, target_is_directory=True)
    except (OSError, NotImplementedError):  # pragma: no cover
        pytest.skip("symlinks are unavailable on this platform")

    result = scan_folder(folder)

    assert result.documents == []
    assert result.skipped == []
    assert result.total_scanned == 0


def test_utf16_be_and_utf32_le_bom_notes_are_indexed(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    utf16_text = "Big-endian UTF-16 search note."
    utf32_text = "Little-endian UTF-32 ranking note."
    (folder / "u16be.txt").write_bytes(
        codecs.BOM_UTF16_BE + utf16_text.encode("utf-16-be")
    )
    (folder / "u32le.txt").write_bytes(
        codecs.BOM_UTF32_LE + utf32_text.encode("utf-32-le")
    )

    result = scan_folder(folder)
    documents = _by_name(result)

    assert set(documents) == {"u16be.txt", "u32le.txt"}
    assert documents["u16be.txt"].content == utf16_text
    assert documents["u16be.txt"].encoding == "utf-16"
    assert documents["u32le.txt"].content == utf32_text
    assert documents["u32le.txt"].encoding == "utf-32"


def test_declared_bom_that_cannot_decode_is_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "bad-bom.txt").write_bytes(codecs.BOM_UTF16_LE + b"A\x00B")

    result = scan_folder(folder)

    assert result.documents == []
    assert _skip_reasons(result) == {"bad-bom.txt": "unreadable_encoding"}
    assert "BOM found but decoding failed" in result.skipped[0].detail


def test_control_bytes_without_nul_are_treated_as_binary(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "controls.txt").write_bytes(b"\x01" * 40 + b" readable text")

    result = scan_folder(folder)

    assert result.documents == []
    assert _skip_reasons(result) == {"controls.txt": "binary_file"}
    assert "non-text control bytes" in result.skipped[0].detail


def test_uppercase_extensions_are_indexed(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "NOTE.MD").write_text("uppercase extension search note", encoding="utf-8")

    result = scan_folder(folder)
    documents = _by_name(result)

    assert set(documents) == {"NOTE.MD"}
    assert documents["NOTE.MD"].content == "uppercase extension search note"
