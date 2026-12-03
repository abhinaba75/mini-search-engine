from __future__ import annotations

import subprocess
from pathlib import Path

import desktop.bridge as bridge_module
from desktop.bridge import DesktopBridge
from desktop.settings import SettingsStore
from search_engine.mock_engine import MockSearchEngine


class FakeWindow:
    def __init__(self, selection):
        self.selection = selection
        self.calls = 0

    def create_file_dialog(self, dialog_type, **kwargs):
        self.calls += 1
        return self.selection


def make_bridge(tmp_path: Path, window: FakeWindow | None = None) -> DesktopBridge:
    bridge = DesktopBridge(
        engine=MockSearchEngine(),
        settings_store=SettingsStore(tmp_path / "settings.json"),
        sample_source=None,
        data_dir=tmp_path,
        log_path=tmp_path / "minisearch.log",
    )
    bridge.window = window
    return bridge


def test_macos_picker_uses_the_system_chooser(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    window = FakeWindow(None)
    bridge = make_bridge(tmp_path, window)
    captured = {}

    def fake_run(args, **kwargs):
        captured["args"] = args
        return subprocess.CompletedProcess(args, 0, stdout=f"{folder}\n", stderr="")

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")
    monkeypatch.setattr(bridge_module.subprocess, "run", fake_run)

    assert bridge.pick_folder() == str(folder)
    assert captured["args"][0] == "osascript"
    assert captured["args"][-1] == str(Path.home())
    assert window.calls == 0
    assert bridge.settings_store.load().last_folder == str(folder)


def test_macos_cancel_does_not_open_a_second_dialog(tmp_path: Path, monkeypatch) -> None:
    window = FakeWindow([str(tmp_path)])
    bridge = make_bridge(tmp_path, window)

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")
    monkeypatch.setattr(
        bridge_module.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args, 0, stdout="", stderr=""
        ),
    )

    assert bridge.pick_folder() is None
    assert window.calls == 0


def test_macos_chooser_failure_falls_back_to_the_webview(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "picked"
    folder.mkdir()
    window = FakeWindow([str(folder)])
    bridge = make_bridge(tmp_path, window)

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")
    monkeypatch.setattr(
        bridge_module.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args, 1, stdout="", stderr="osascript failed"
        ),
    )

    assert bridge.pick_folder() == str(folder)
    assert window.calls == 1


def test_webview_picker_accepts_a_directory(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    window = FakeWindow((str(folder),))
    bridge = make_bridge(tmp_path, window)

    monkeypatch.setattr(bridge_module.sys, "platform", "linux")

    assert bridge.pick_folder() == str(folder)
    assert window.calls == 1
    assert bridge.settings_store.load().last_folder == str(folder)
