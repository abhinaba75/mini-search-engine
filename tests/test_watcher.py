"""Paths that must never wake the folder watcher."""

from __future__ import annotations

from search_engine.watcher import _ignored


def test_sqlite_sidecars_and_editor_temp_files_are_ignored() -> None:
    for name in (
        "index.db-wal",
        "index.db-shm",
        "index.db-journal",
        "note.txt.swp",
        "note.txt.part",
        "~$draft.txt",
        ".DS_Store",
    ):
        assert _ignored(f"/notes/{name}") is True, name


def test_ordinary_notes_and_hidden_directories_are_treated_as_expected() -> None:
    assert _ignored("/notes/ranking.md") is False
    assert _ignored("/notes/node_modules/pkg/readme.txt") is True
    assert _ignored("/notes/.cache/note.txt") is True


def test_hidden_ancestor_of_the_watched_folder_is_not_ignored(tmp_path) -> None:
    folder = tmp_path / ".notes"
    folder.mkdir()
    note = folder / "ranking.md"
    note.write_text("search note", encoding="utf-8")

    assert _ignored(str(note), root=str(folder)) is False
    assert _ignored(str(folder / ".cache" / "note.txt"), root=str(folder)) is True
