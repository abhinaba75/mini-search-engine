"""Materialize the read-only starter corpus inside the user's data directory."""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def copy_sample_notes(source: Path, target: Path) -> None:
    """Copy the sample corpus, preserving broken links and unreadable cases.

    ``shutil.copytree`` cannot copy a chmod-000 file as the owning user or a
    broken symlink without special flags, and both are part of the demo's
    folder-health story. Recreate the edge cases deliberately.
    """
    target.mkdir(parents=True, exist_ok=True)
    for current, _dirs, files in os.walk(source, followlinks=False):
        current_path = Path(current)
        relative = current_path.relative_to(source)
        destination_dir = target / relative
        destination_dir.mkdir(parents=True, exist_ok=True)
        for name in files:
            src = current_path / name
            dest = destination_dir / name
            if dest.exists() or dest.is_symlink():
                try:
                    dest.unlink()
                except OSError:
                    continue
            if src.is_symlink():
                try:
                    dest.symlink_to(os.readlink(src))
                except OSError:
                    # Symlinks may be unavailable on Windows without developer
                    # mode. A tiny placeholder keeps the folder non-empty.
                    dest.write_text("sample symlink placeholder\n", encoding="utf-8")
                continue
            try:
                shutil.copy2(src, dest)
            except PermissionError:
                dest.write_text("", encoding="utf-8")
                try:
                    os.chmod(dest, 0)
                except OSError:
                    pass


def add_runtime_edge_cases(target: Path) -> None:
    """Add skips that cannot be represented safely inside a build artifact."""
    unreadable = target / "unreadable.txt"
    if not unreadable.exists():
        unreadable.write_text(
            "This file exists so Folder Health can explain it.\n", encoding="utf-8"
        )
        try:
            os.chmod(unreadable, 0)
        except OSError:
            pass

    broken = target / "broken_link.txt"
    if not broken.exists() and not broken.is_symlink():
        try:
            broken.symlink_to("missing_target_that_does_not_exist.md")
        except OSError:
            pass
