"""Small, atomic, forward-compatible desktop settings store.

The engine and ``/api/stats`` remain the source of truth for what is indexed.
This file only remembers the last folder for convenience, plus window
preferences. Search queries and note contents are never stored here.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any


@dataclass
class DesktopSettings:
    last_folder: str = ""
    window_width: int = 1200
    window_height: int = 800
    version: int = 1


class SettingsStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> DesktopSettings:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return DesktopSettings()
        if not isinstance(payload, dict):
            return DesktopSettings()

        known = {field.name for field in fields(DesktopSettings)}
        clean: dict[str, Any] = {
            key: value for key, value in payload.items() if key in known
        }
        settings = DesktopSettings()
        if isinstance(clean.get("last_folder"), str):
            settings.last_folder = clean["last_folder"]
        for key in ("window_width", "window_height"):
            value = clean.get(key)
            if isinstance(value, int) and 600 <= value <= 5000:
                setattr(settings, key, value)
        if isinstance(clean.get("version"), int) and clean["version"] > 0:
            settings.version = clean["version"]
        return settings

    def save(self, settings: DesktopSettings) -> None:
        """Write atomically so a crash cannot leave half a JSON document."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(self.path.suffix + ".tmp")
        payload = json.dumps(asdict(settings), indent=2, ensure_ascii=False) + "\n"
        temp.write_text(payload, encoding="utf-8")
        os.replace(temp, self.path)

    def remember_folder(self, folder: str) -> DesktopSettings:
        settings = self.load()
        settings.last_folder = folder.strip()
        self.save(settings)
        return settings
