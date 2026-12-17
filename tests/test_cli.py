from __future__ import annotations

from pathlib import Path

import pytest

from search_engine import __version__
from search_engine.cli import build_parser, main


def test_cli_index_search_stats(tmp_path: Path, notes_folder: Path, capsys) -> None:
    db = str(tmp_path / "cli.db")

    assert main(["index", str(notes_folder), "--db", db]) == 0
    indexed_out = capsys.readouterr().out
    assert "Indexed" in indexed_out
    assert "indexed 4" in indexed_out

    assert main(["search", "search engine", "--db", db, "--limit", "3"]) == 0
    search_out = capsys.readouterr().out
    assert "Search: search engine" in search_out
    assert "alpha.txt" in search_out
    assert "BM25" in search_out

    assert main(["search", '"search engine"', "--db", db]) == 0
    phrase_out = capsys.readouterr().out
    assert "phrases: search engine" in phrase_out

    assert main(["search", "c++", "--db", db]) == 0
    assert "c++" in capsys.readouterr().out

    assert main(["stats", "--db", db]) == 0
    stats_out = capsys.readouterr().out
    assert "watcher" in stats_out
    assert "scanned 4" in stats_out


def test_cli_errors_are_clean(tmp_path: Path, capsys) -> None:
    assert main(["index", str(tmp_path / "missing")]) == 1
    assert "folder not found" in capsys.readouterr().err

    db = str(tmp_path / "empty.db")
    assert main(["search", "search", "--db", db]) == 1
    assert "No index yet" in capsys.readouterr().out


def test_cli_help_works_without_a_core_import(capsys) -> None:
    try:
        main(["--help"])
    except SystemExit as exit_info:
        assert exit_info.code == 0
    assert "mini-search" in capsys.readouterr().out


def test_version_flag_prints_the_package_version(capsys) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"mini-search {__version__}"


@pytest.mark.parametrize(
    ("port", "message"),
    [
        ("0", "port must be between 1 and 65535"),
        ("65536", "port must be between 1 and 65535"),
        ("-1", "port must be between 1 and 65535"),
        ("eight", "invalid port: 'eight'"),
    ],
)
def test_invalid_ports_are_rejected(port: str, message: str, capsys) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["serve", "--port", port])
    assert exit_info.value.code == 2
    err = capsys.readouterr().err
    assert "argument --port:" in err
    assert message in err


@pytest.mark.parametrize("port", ["1", "65535"])
def test_valid_edge_ports_are_accepted(port: str) -> None:
    args = build_parser().parse_args(["serve", "--port", port])
    assert args.port == int(port)


def test_full_rebuild_indexes_every_file(tmp_path: Path, notes_folder: Path, capsys) -> None:
    db = str(tmp_path / "full.db")
    assert main(["index", str(notes_folder), "--db", db]) == 0
    assert "indexed 4" in capsys.readouterr().out

    assert main(["index", str(notes_folder), "--db", db, "--full"]) == 0
    rebuilt = capsys.readouterr().out
    assert "indexed 4" in rebuilt
    assert "unchanged 0" in rebuilt


def test_cli_reports_a_corrupt_database_cleanly(
    tmp_path: Path, notes_folder: Path, capsys
) -> None:
    db = tmp_path / "corrupt.db"
    db.write_bytes(b"this is not a sqlite database")

    assert main(["search", "search", "--db", str(db)]) == 1
    err = capsys.readouterr().err
    assert "could not read the index" in err
    assert "Traceback" not in err

    assert main(["stats", "--db", str(db)]) == 1
    assert "could not read the index" in capsys.readouterr().err

    assert main(["index", str(notes_folder), "--db", str(db)]) == 1
    assert "could not open the index" in capsys.readouterr().err

    assert main(["serve", "--db", str(db)]) == 1
    assert "could not open the index" in capsys.readouterr().err


def test_cli_stats_before_index_explains_how_to_start(tmp_path: Path, capsys) -> None:
    db = str(tmp_path / "missing.db")
    assert main(["stats", "--db", db]) == 1
    out = capsys.readouterr().out
    assert "No index yet" in out
    assert "Run: mini-search index <folder>" in out


def test_cli_search_limit_zero_is_clamped_to_one_hit(
    tmp_path: Path, notes_folder: Path, capsys
) -> None:
    db = str(tmp_path / "limit.db")
    assert main(["index", str(notes_folder), "--db", db]) == 0
    capsys.readouterr()

    assert main(["search", "search", "--db", db, "--limit", "0"]) == 0
    out = capsys.readouterr().out
    assert " 1. alpha.txt" in out
    assert " 2. " not in out


def test_cli_index_reports_skipped_files(
    tmp_path: Path, capsys
) -> None:
    folder = tmp_path / "mixed"
    folder.mkdir()
    (folder / "good.txt").write_text("search note", encoding="utf-8")
    (folder / "empty.txt").write_bytes(b"")
    db = str(tmp_path / "mixed.db")

    assert main(["index", str(folder), "--db", db]) == 0
    out = capsys.readouterr().out
    assert "Skipped files (1)" in out
    assert "empty_file" in out
    assert "empty.txt" in out
