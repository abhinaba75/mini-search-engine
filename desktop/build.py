#!/usr/bin/env python3
"""Build a portable MiniSearch desktop artifact for the current OS.

Usage:
    python desktop/build.py                 # current platform
    python desktop/build.py --target linux  # verify target before building

The script intentionally does not sign or notarize. Those steps need a real
Apple Developer ID or Windows certificate and belong in the release workflow.
"""

from __future__ import annotations

import argparse
import hashlib
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"


def _target() -> str:
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform.startswith("linux"):
        return "linux"
    return sys.platform


def _archive(source: Path, destination: Path) -> None:
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(source.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(source.parent))


def _checksum(path: Path) -> None:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    (path.parent / "SHA256SUMS.txt").open("a", encoding="utf-8").write(
        f"{digest}  {path.name}\n"
    )


def build_pyinstaller(arch: str) -> Path:
    try:
        import PyInstaller  # noqa: F401
    except ImportError as exc:
        raise SystemExit(
            "PyInstaller is not installed. Run: pip install -r desktop/requirements.txt"
        ) from exc

    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            str(ROOT / "desktop" / "pyinstaller.spec"),
        ],
        cwd=ROOT,
        check=True,
    )
    source = DIST / "MiniSearch"
    if not source.is_dir():
        raise SystemExit(f"Expected build output at {source}")
    archive = DIST / f"MiniSearch-{_target()}-{arch}.zip"
    _archive(source, archive)
    _checksum(archive)
    print(f"Built {archive}")
    return archive


def build_py2app(arch: str) -> Path:
    if sys.platform != "darwin":
        raise SystemExit("The macOS .app must be built on macOS with py2app.")
    subprocess.run(
        [sys.executable, str(ROOT / "desktop" / "setup_py2app.py"), "py2app"],
        cwd=ROOT,
        check=True,
    )
    app = DIST / "MiniSearch.app"
    if not app.is_dir():
        raise SystemExit(f"Expected app bundle at {app}")
    archive = DIST / f"MiniSearch-macos-{arch}.zip"
    # A .app contains framework symlinks. zipfile.rglob would flatten those
    # into regular files, producing a bundle that cannot launch. ditto is the
    # macOS-native way to preserve bundle metadata and links in a ZIP.
    if not shutil.which("ditto"):
        raise SystemExit("ditto was not found; refusing to create a lossy .app ZIP.")
    subprocess.run(
        ["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", str(app), str(archive)],
        check=True,
    )
    _checksum(archive)
    print(f"Built {archive}")

    if shutil.which("hdiutil"):
        dmg = DIST / f"MiniSearch-macos-{arch}.dmg"
        subprocess.run(
            [
                "hdiutil",
                "create",
                "-volname",
                "MiniSearch",
                "-srcfolder",
                str(app),
                "-ov",
                "-format",
                "UDZO",
                str(dmg),
            ],
            check=True,
        )
        _checksum(dmg)
        print(f"Built {dmg}")
    return archive


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--target",
        choices=["linux", "windows", "macos"],
        default=_target(),
        help="target platform (must match the build host)",
    )
    args = parser.parse_args()
    actual = _target()
    if args.target != actual:
        raise SystemExit(f"Cannot build {args.target} on {actual}; use the CI matrix or a VM.")
    arch = platform.machine().lower() or "unknown"
    DIST.mkdir(exist_ok=True)
    (DIST / "SHA256SUMS.txt").unlink(missing_ok=True)
    if actual == "macos":
        build_py2app(arch)
    else:
        build_pyinstaller(arch)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
