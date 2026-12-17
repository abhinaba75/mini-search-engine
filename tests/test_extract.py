from __future__ import annotations

import html
import io
import struct
import zipfile
from pathlib import Path

from search_engine.ingestion import scan_folder


def _by_name(result) -> dict[str, object]:
    return {document.filename: document for document in result.documents}


def _skip_reasons(result) -> dict[str, str]:
    return {item.filename: item.reason for item in result.skipped}


def _pdf_bytes(stream: bytes) -> bytes:
    """Build a one-page PDF with a Helvetica font and the given content stream."""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode("ascii") + body + b"\nendobj\n"
    xref_offset = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode("ascii")
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n"
        f"{xref_offset}\n%%EOF\n"
    ).encode("ascii")
    return bytes(out)


def _docx_bytes(*paragraphs: str) -> bytes:
    body = "".join(
        f'<w:p><w:r><w:t xml:space="preserve">{html.escape(paragraph)}</w:t></w:r></w:p>'
        for paragraph in paragraphs
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", xml)
    return buffer.getvalue()


def test_html_is_reduced_to_visible_text(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "page.html").write_text(
        "<html><head><title>Search notes</title><style>.hidden{color:red}</style></head>"
        "<body><h1>Ranking</h1><script>alert('not indexed')</script>"
        "<p>BM25 &amp; FTS5</p></body></html>",
        encoding="utf-8",
    )

    result = scan_folder(folder)
    document = _by_name(result)["page.html"]

    assert "Ranking" in document.content
    assert "BM25 & FTS5" in document.content
    assert "alert" not in document.content
    assert ".hidden" not in document.content


def test_docx_paragraphs_are_extracted(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "brief.docx").write_bytes(
        _docx_bytes("Ranking notes", "BM25 & FTS5 in one document")
    )

    result = scan_folder(folder)
    document = _by_name(result)["brief.docx"]

    assert "Ranking notes" in document.content
    assert "BM25 & FTS5 in one document" in document.content
    assert document.encoding == "docx"


def test_docx_without_document_xml_is_skipped(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "broken.docx").write_bytes(b"PK\x03\x04 not actually a zip")

    result = scan_folder(folder)

    assert result.documents == []
    assert _skip_reasons(result) == {"broken.docx": "binary_file"}


def test_pdf_text_is_extracted(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    stream = b"BT /F1 24 Tf 72 720 Td (Hello PDF ranking notes) Tj ET"
    (folder / "paper.pdf").write_bytes(_pdf_bytes(stream))

    result = scan_folder(folder)
    document = _by_name(result)["paper.pdf"]

    assert "Hello" in document.content
    assert "ranking" in document.content
    assert document.encoding == "pdf"


def test_pdf_without_text_is_skipped_as_empty(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "scan.pdf").write_bytes(_pdf_bytes(b"0 0 m 200 200 l S"))

    result = scan_folder(folder)

    assert result.documents == []
    assert _skip_reasons(result) == {"scan.pdf": "empty_file"}


def test_source_code_is_indexed(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "indexer.py").write_text(
        "def build_index(folder):\n    return 'bm25 ranking'\n", encoding="utf-8"
    )
    (folder / "app.ts").write_text("export const search = () => 'fts5';", encoding="utf-8")

    result = scan_folder(folder)
    documents = _by_name(result)

    assert "build_index" in documents["indexer.py"].content
    assert "fts5" in documents["app.ts"].content


def test_docx_tab_and_line_break_elements_stay_separate(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    body = (
        '<w:p><w:r><w:t>Ranking</w:t><w:tab/><w:t>BM25</w:t>'
        "<w:br/><w:t>FTS5</w:t></w:r></w:p>"
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", xml)
    (folder / "table.docx").write_bytes(buffer.getvalue())

    result = scan_folder(folder)
    document = _by_name(result)["table.docx"]

    assert "Ranking BM25 FTS5" in document.content
    assert "RankingBM25" not in document.content


def _encrypted_pdf_bytes() -> bytes:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.encrypt("secret")
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_password_protected_pdf_is_skipped_with_a_clear_detail(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "locked.pdf").write_bytes(_encrypted_pdf_bytes())

    result = scan_folder(folder)

    assert result.documents == []
    assert _skip_reasons(result) == {"locked.pdf": "io_error"}
    assert "password-protected" in result.skipped[0].detail


def test_docx_with_corrupt_compressed_body_is_skipped(tmp_path: Path) -> None:
    raw = bytearray(_docx_bytes("Ranking notes"))
    name_at = raw.find(b"word/document.xml")
    name_len, extra_len = struct.unpack_from("<HH", raw, name_at - 30 + 26)
    data_start = name_at + name_len + extra_len
    raw[data_start + 5] ^= 0xFF

    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "broken-compressed.docx").write_bytes(bytes(raw))

    result = scan_folder(folder)

    assert result.documents == []
    assert _skip_reasons(result) == {"broken-compressed.docx": "binary_file"}


def test_docx_without_document_xml_entry_is_skipped(tmp_path: Path) -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/styles.xml", "<w:styles/>")

    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "missing-body.docx").write_bytes(buffer.getvalue())

    result = scan_folder(folder)

    assert result.documents == []
    assert _skip_reasons(result) == {"missing-body.docx": "binary_file"}
    assert "word/document.xml is missing" in result.skipped[0].detail


def test_empty_docx_body_is_skipped_as_empty(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    (folder / "blank.docx").write_bytes(_docx_bytes(""))

    result = scan_folder(folder)

    assert result.documents == []
    assert _skip_reasons(result) == {"blank.docx": "empty_file"}
    assert result.skipped[0].detail == "The Word document body contains no text."
