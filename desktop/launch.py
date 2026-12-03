"""Packaging entry point. Kept separate from app.py for frozen builds."""

from __future__ import annotations

from desktop.app import main

if __name__ == "__main__":  # pragma: no cover - entry point
    raise SystemExit(main())
