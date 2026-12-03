from __future__ import annotations

import subprocess
import sys
import types
from pathlib import Path

import pytest

import desktop.bridge as bridge_module
from desktop.bridge import DesktopBridge
from desktop.settings import SettingsStore
from search_engine.mock_engine import MockSearchEngine


class FakeWindow:
    def __init__(self, selection):
        self.selection = selection
        self.calls = 0
        self.directories: list[str] = []

    def create_file_dialog(self, dialog_type, **kwargs):
        self.calls += 1
        self.directories.append(kwargs.get("directory", ""))
        return self.selection


class FakePanel:
    """Stands in for AppKit.NSOpenPanel."""

    def __init__(self, accepted: bool, path: str = "") -> None:
        self.accepted = accepted
        self.path = path
        self.flags: dict[str, bool] = {}
        self.directory: str | None = None
        self.title: str | None = None
        self.prompt: str | None = None

    def setCanChooseFiles_(self, value: bool) -> None:
        self.flags["files"] = value

    def setCanChooseDirectories_(self, value: bool) -> None:
        self.flags["directories"] = value

    def setAllowsMultipleSelection_(self, value: bool) -> None:
        self.flags["multiple"] = value

    def setCanCreateDirectories_(self, value: bool) -> None:
        self.flags["create"] = value

    def setResolvesAliases_(self, value: bool) -> None:
        self.flags["aliases"] = value

    def setTitle_(self, value: str) -> None:
        self.title = value

    def setPrompt_(self, value: str) -> None:
        self.prompt = value

    def setDirectoryURL_(self, value) -> None:
        self.directory = value.path() if value is not None else None

    def runModal(self) -> int:
        return 1 if self.accepted else 0

    def URL(self):
        return _FakeURL(self.path) if self.accepted else None


class _FakeURL:
    def __init__(self, path: str) -> None:
        self._path = path

    def path(self) -> str:
        return self._path


def install_fake_appkit(monkeypatch, panel: FakePanel, activated: list, *, schedule: bool = True):
    """Install minimal AppKit/Foundation/PyObjCTools modules for the panel glue."""
    appkit = types.ModuleType("AppKit")
    appkit.NSApplicationActivateIgnoringOtherApps = 2
    appkit.NSFileHandlingPanelOKButton = 1
    appkit.NSModalResponseOK = 1

    class _Application:
        @staticmethod
        def sharedApplication():
            return object()

    class _RunningApplication:
        @staticmethod
        def currentApplication():
            return _Activator()

    class _Activator:
        def activateWithOptions_(self, options: int) -> None:
            activated.append(options)

    class _Thread:
        @staticmethod
        def isMainThread() -> bool:
            return False

    class _OpenPanel:
        @staticmethod
        def openPanel():
            return panel

    appkit.NSApplication = _Application
    appkit.NSRunningApplication = _RunningApplication
    appkit.NSThread = _Thread
    appkit.NSOpenPanel = _OpenPanel

    foundation = types.ModuleType("Foundation")
    foundation.NSURL = types.SimpleNamespace(fileURLWithPath_=_FakeURL)

    pyobjc = types.ModuleType("PyObjCTools")
    apphelper = types.ModuleType("PyObjCTools.AppHelper")
    apphelper.callAfter = (
        (lambda func, *args: func(*args)) if schedule else (lambda *args, **kwargs: None)
    )
    pyobjc.AppHelper = apphelper

    monkeypatch.setitem(sys.modules, "AppKit", appkit)
    monkeypatch.setitem(sys.modules, "Foundation", foundation)
    monkeypatch.setitem(sys.modules, "PyObjCTools", pyobjc)
    monkeypatch.setitem(sys.modules, "PyObjCTools.AppHelper", apphelper)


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


def no_native_panel(monkeypatch) -> None:
    monkeypatch.setattr(
        bridge_module, "_show_macos_open_panel", lambda start: (False, None)
    )


# ------------------------------------------------------------------ native panel


def test_native_panel_sets_folder_options_and_returns_the_path(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    panel = FakePanel(accepted=True, path=str(folder))
    activated: list[int] = []
    install_fake_appkit(monkeypatch, panel, activated)

    handled, path = bridge_module._show_macos_open_panel(str(tmp_path))

    assert (handled, path) == (True, str(folder))
    assert panel.flags == {
        "files": False,
        "directories": True,
        "multiple": False,
        "create": True,
        "aliases": True,
    }
    assert panel.directory == str(tmp_path)
    assert panel.title == "Choose a folder to index"
    # The panel must come to the front even when the bridge thread is not active.
    assert activated == [2]


def test_native_panel_cancel_is_handled_without_a_path(tmp_path: Path, monkeypatch) -> None:
    panel = FakePanel(accepted=False)
    install_fake_appkit(monkeypatch, panel, [])

    assert bridge_module._show_macos_open_panel(str(tmp_path)) == (True, None)


def test_native_panel_reports_unavailable_when_the_run_loop_never_starts(
    tmp_path: Path, monkeypatch
) -> None:
    panel = FakePanel(accepted=True, path=str(tmp_path))
    install_fake_appkit(monkeypatch, panel, [], schedule=False)
    monkeypatch.setattr(bridge_module, "_MAC_PANEL_START_TIMEOUT", 0.05)

    # Rather than blocking the JS bridge forever, the picker gives up.
    assert bridge_module._show_macos_open_panel(str(tmp_path)) == (False, None)


def test_native_panel_failure_before_it_appears_is_not_a_cancel(
    tmp_path: Path, monkeypatch
) -> None:
    class ExplodingPanel(FakePanel):
        def runModal(self) -> int:  # pragma: no cover - must not be reached
            raise AssertionError("the panel should fail before running")

    def exploding_open_panel():
        raise RuntimeError("NSOpenPanel is unavailable")

    panel = ExplodingPanel(accepted=False)
    install_fake_appkit(monkeypatch, panel, [])
    monkeypatch.setattr(
        sys.modules["AppKit"], "NSOpenPanel", types.SimpleNamespace(openPanel=exploding_open_panel)
    )

    # A panel that never appeared must let the next mechanism run.
    assert bridge_module._show_macos_open_panel(str(tmp_path)) == (False, None)


def test_native_panel_without_appkit_is_unavailable(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "AppKit", None)
    assert bridge_module._show_macos_open_panel(str(tmp_path)) == (False, None)


# ------------------------------------------------------------------- bridge flow


def test_macos_picker_prefers_the_native_panel(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    window = FakeWindow(None)
    bridge = make_bridge(tmp_path, window)

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")
    monkeypatch.setattr(
        bridge_module, "_show_macos_open_panel", lambda start: (True, str(folder))
    )

    def unexpected_run(*args, **kwargs):  # pragma: no cover - must not be called
        raise AssertionError("osascript should not run when the panel handled it")

    monkeypatch.setattr(bridge_module.subprocess, "run", unexpected_run)

    assert bridge.pick_folder() == str(folder)
    assert window.calls == 0
    assert bridge.settings_store.load().last_folder == str(folder)


def test_macos_native_cancel_does_not_open_a_second_dialog(tmp_path: Path, monkeypatch) -> None:
    window = FakeWindow([str(tmp_path)])
    bridge = make_bridge(tmp_path, window)

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")
    monkeypatch.setattr(bridge_module, "_show_macos_open_panel", lambda start: (True, None))

    def unexpected_run(*args, **kwargs):  # pragma: no cover - must not be called
        raise AssertionError("a cancel must not fall through to osascript")

    monkeypatch.setattr(bridge_module.subprocess, "run", unexpected_run)

    assert bridge.pick_folder() is None
    assert window.calls == 0


def test_macos_picker_uses_the_system_chooser(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    window = FakeWindow(None)
    bridge = make_bridge(tmp_path, window)
    captured = {}
    no_native_panel(monkeypatch)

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
    no_native_panel(monkeypatch)

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")
    monkeypatch.setattr(
        bridge_module.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, stdout="", stderr=""),
    )

    assert bridge.pick_folder() is None
    assert window.calls == 0


def test_macos_reports_when_every_chooser_fails(tmp_path: Path, monkeypatch) -> None:
    # pywebview's own dialog can block the bridge forever on macOS, so it is
    # never used there; an error is surfaced instead of a silent no-op.
    window = FakeWindow([str(tmp_path)])
    bridge = make_bridge(tmp_path, window)
    no_native_panel(monkeypatch)

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")
    monkeypatch.setattr(
        bridge_module.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args, 1, stdout="", stderr="osascript failed"
        ),
    )

    with pytest.raises(RuntimeError, match="folder chooser could not be opened"):
        bridge.pick_folder()
    assert window.calls == 0


def test_macos_osascript_that_cannot_start_also_reports(tmp_path: Path, monkeypatch) -> None:
    window = FakeWindow(None)
    bridge = make_bridge(tmp_path, window)
    no_native_panel(monkeypatch)

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")

    def missing_osascript(*args, **kwargs):
        raise FileNotFoundError("osascript")

    monkeypatch.setattr(bridge_module.subprocess, "run", missing_osascript)

    with pytest.raises(RuntimeError):
        bridge.pick_folder()
    assert window.calls == 0


def test_webview_picker_accepts_a_directory(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    window = FakeWindow((str(folder),))
    bridge = make_bridge(tmp_path, window)

    monkeypatch.setattr(bridge_module.sys, "platform", "linux")

    assert bridge.pick_folder() == str(folder)
    assert window.calls == 1
    assert bridge.settings_store.load().last_folder == str(folder)


def test_webview_picker_opens_in_the_remembered_folder(tmp_path: Path, monkeypatch) -> None:
    remembered = tmp_path / "remembered"
    remembered.mkdir()
    window = FakeWindow(None)
    bridge = make_bridge(tmp_path, window)
    bridge.settings_store.remember_folder(str(remembered))

    monkeypatch.setattr(bridge_module.sys, "platform", "linux")

    assert bridge.pick_folder() is None
    assert window.directories == [str(remembered)]
