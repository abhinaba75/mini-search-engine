from __future__ import annotations

from types import SimpleNamespace

from search_engine.watcher import _should_reindex


def _event(
    event_type: str,
    src_path: str = "",
    dest_path: str = "",
    *,
    is_directory: bool = False,
):
    return SimpleNamespace(
        event_type=event_type,
        src_path=src_path,
        dest_path=dest_path,
        is_directory=is_directory,
    )


def test_file_and_directory_changes_trigger_reindex(tmp_path) -> None:
    folder = tmp_path / ".notes"
    folder.mkdir()
    root = str(folder)

    assert _should_reindex(_event("modified", str(folder / "note.md")), root=root)
    assert _should_reindex(
        _event("moved", str(folder / "old.md"), str(folder / "new.md")), root=root
    )
    assert _should_reindex(
        _event("created", str(folder / "sub"), is_directory=True), root=root
    )
    assert _should_reindex(
        _event(
            "moved",
            str(folder / "sub"),
            str(folder / "sub2"),
            is_directory=True,
        ),
        root=root,
    )
    assert _should_reindex(
        _event("deleted", str(folder / "sub"), is_directory=True), root=root
    )


def test_ignored_events_and_directory_modifications_do_not_trigger(tmp_path) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    root = str(folder)

    assert not _should_reindex(
        _event("modified", str(folder / "sub"), is_directory=True), root=root
    )
    assert not _should_reindex(
        _event("modified", str(folder / ".hidden.md")), root=root
    )
    assert not _should_reindex(
        _event("modified", str(folder / ".cache" / "note.md")), root=root
    )
    assert not _should_reindex(_event("opened", str(folder / "note.md")), root=root)
    # Moving a visible note into a hidden folder still removes it from the index.
    assert _should_reindex(
        _event(
            "moved",
            str(folder / "note.md"),
            str(folder / ".cache" / "note.md"),
        ),
        root=root,
    )
