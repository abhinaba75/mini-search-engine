"""The package version must have a single source of truth."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from search_engine import __version__

if sys.version_info >= (3, 11):
    import tomllib
else:  # Python 3.10 has no tomllib; the test below is skipped there.
    tomllib = None  # type: ignore[assignment]

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"

pytestmark = pytest.mark.skipif(
    tomllib is None, reason="tomllib requires Python 3.11 or newer"
)


def test_pyproject_reads_the_version_from_the_package() -> None:
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    project = data["project"]
    assert "version" not in project, "pyproject must not hard-code a version"
    assert project["dynamic"] == ["version"]
    assert data["tool"]["setuptools"]["dynamic"]["version"] == {
        "attr": "search_engine.__version__"
    }


def test_package_version_is_a_release_version() -> None:
    parts = __version__.split(".")
    assert len(parts) == 3
    assert all(part.isdigit() for part in parts)
