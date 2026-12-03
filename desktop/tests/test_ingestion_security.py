from __future__ import annotations

from pathlib import Path

import pytest

from search_engine.ingestion import scan_folder


def test_symlink_outside_the_selected_folder_is_not_indexed(tmp_path: Path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    outside = tmp_path / "outside-secret.md"
    outside.write_text("OUTSIDE SECRET ranking", encoding="utf-8")
    link = folder / "leak.md"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are unavailable on this platform")

    result = scan_folder(folder)

    assert result.documents == []
    assert len(result.skipped) == 1
    assert result.skipped[0].filename == "leak.md"
    assert result.skipped[0].reason == "io_error"
    assert "outside" in result.skipped[0].detail.lower()
