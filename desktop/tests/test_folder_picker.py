from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

import desktop.bridge as bridge_module
import desktop.macos_panel as panel_module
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

    def __init__(
        self, accepted: bool, path: str = "", *, fail_modal: bool = False
    ) -> None:
        self.accepted = accepted
        self.path = path
        self.fail_modal = fail_modal
        self.run_modal_calls = 0
        self.visible = False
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
        self.run_modal_calls += 1
        if self.fail_modal:
            raise RuntimeError("the panel could not be presented")
        return 1 if self.accepted else 0

    def isVisible(self) -> bool:
        return self.visible

    def URL(self):
        return _FakeURL(self.path) if self.accepted else None


class _FakeURL:
    def __init__(self, path: str) -> None:
        self._path = path

    def path(self) -> str:
        return self._path


def install_fake_appkit(
    monkeypatch,
    panel: FakePanel,
    activated: list,
    *,
    schedule: bool = True,
    queue: list | None = None,
):
    """Install minimal AppKit/Foundation/PyObjCTools modules for the panel glue.

    ``schedule`` runs a scheduled callback immediately, ``queue`` stores it so a
    test can run it late, and both record every scheduling request.
    """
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

    calls: list = []

    def call_after(func, *args):
        calls.append(func)
        if schedule:
            func(*args)
        elif queue is not None:
            queue.append((func, args))

    pyobjc = types.ModuleType("PyObjCTools")
    apphelper = types.ModuleType("PyObjCTools.AppHelper")
    apphelper.callAfter = call_after
    apphelper.calls = calls
    pyobjc.AppHelper = apphelper

    monkeypatch.setitem(sys.modules, "AppKit", appkit)
    monkeypatch.setitem(sys.modules, "Foundation", foundation)
    monkeypatch.setitem(sys.modules, "PyObjCTools", pyobjc)
    monkeypatch.setitem(sys.modules, "PyObjCTools.AppHelper", apphelper)
    return apphelper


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


# ------------------------------------------------------------------ native panel


def test_native_panel_sets_folder_options_and_returns_the_path(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    panel = FakePanel(accepted=True, path=str(folder))
    activated: list[int] = []
    install_fake_appkit(monkeypatch, panel, activated)

    handled, path = panel_module.show_folder_panel(str(tmp_path))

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


def test_panel_is_marshaled_to_the_main_thread(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    panel = FakePanel(accepted=True, path=str(folder))
    helper = install_fake_appkit(monkeypatch, panel, [])

    assert panel_module.show_folder_panel(str(tmp_path)) == (True, str(folder))
    # NSThread.isMainThread() is False in the fake, so the only way the panel
    # could have run is through the scheduled main-thread callback.
    assert len(helper.calls) == 1


def test_native_panel_cancel_is_handled_without_a_path(tmp_path: Path, monkeypatch) -> None:
    panel = FakePanel(accepted=False)
    install_fake_appkit(monkeypatch, panel, [])

    assert panel_module.show_folder_panel(str(tmp_path)) == (True, None)


def test_native_panel_reports_unavailable_when_the_run_loop_never_starts(
    tmp_path: Path, monkeypatch
) -> None:
    panel = FakePanel(accepted=True, path=str(tmp_path))
    install_fake_appkit(monkeypatch, panel, [], schedule=False)
    monkeypatch.setattr(panel_module, "PANEL_START_TIMEOUT", 0.05)

    # Rather than blocking the JS bridge forever, the picker gives up.
    assert panel_module.show_folder_panel(str(tmp_path)) == (False, None)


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

    # A panel that never appeared must be reported as such, not as a cancel.
    assert panel_module.show_folder_panel(str(tmp_path)) == (False, None)


def test_native_panel_without_appkit_is_unavailable(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "AppKit", None)
    assert panel_module.show_folder_panel(str(tmp_path)) == (False, None)


def test_a_panel_that_cannot_be_presented_is_unavailable(
    tmp_path: Path, monkeypatch
) -> None:
    panel = FakePanel(accepted=False, fail_modal=True)
    install_fake_appkit(monkeypatch, panel, [])

    assert panel_module.show_folder_panel(str(tmp_path)) == (False, None)


def test_a_late_panel_does_not_open_after_the_start_timeout(
    tmp_path: Path, monkeypatch
) -> None:
    panel = FakePanel(accepted=True, path=str(tmp_path))
    queue: list = []
    install_fake_appkit(monkeypatch, panel, [], schedule=False, queue=queue)
    monkeypatch.setattr(panel_module, "PANEL_START_TIMEOUT", 0.05)

    assert panel_module.show_folder_panel(str(tmp_path)) == (False, None)
    for func, args in queue:
        func(*args)  # the main loop unblocks after the failure was reported
    assert panel.run_modal_calls == 0


# ------------------------------------------------------------------- bridge flow


def test_macos_picker_uses_the_native_panel(tmp_path: Path, monkeypatch) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    window = FakeWindow([str(tmp_path)])
    bridge = make_bridge(tmp_path, window)

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")
    monkeypatch.setattr(bridge_module, "show_folder_panel", lambda start: (True, str(folder)))

    assert bridge.pick_folder() == str(folder)
    assert window.calls == 0
    assert bridge.settings_store.load().last_folder == str(folder)


def test_macos_native_cancel_does_not_open_a_second_dialog(
    tmp_path: Path, monkeypatch
) -> None:
    window = FakeWindow([str(tmp_path)])
    bridge = make_bridge(tmp_path, window)

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")
    monkeypatch.setattr(bridge_module, "show_folder_panel", lambda start: (True, None))

    assert bridge.pick_folder() is None
    assert window.calls == 0


def test_macos_reports_a_panel_that_never_appeared(tmp_path: Path, monkeypatch) -> None:
    # pywebview's own dialog can block the bridge forever on macOS, so it is
    # never used there; an error is surfaced instead of a silent no-op.
    window = FakeWindow([str(tmp_path)])
    bridge = make_bridge(tmp_path, window)

    monkeypatch.setattr(bridge_module.sys, "platform", "darwin")
    monkeypatch.setattr(bridge_module, "show_folder_panel", lambda start: (False, None))

    with pytest.raises(RuntimeError, match="folder chooser could not be opened"):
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


def test_native_panel_without_legacy_ok_constant_and_url_fallback(
    tmp_path: Path, monkeypatch
) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()

    class URLsOnlyPanel(FakePanel):
        def URL(self):
            return None

        def URLs(self):
            return [_FakeURL(str(folder))]

    panel = URLsOnlyPanel(accepted=True, path=str(folder))
    install_fake_appkit(monkeypatch, panel, [])
    monkeypatch.delattr(sys.modules["AppKit"], "NSFileHandlingPanelOKButton")

    assert panel_module.show_folder_panel(str(tmp_path)) == (True, str(folder))


def test_webview_picker_opens_in_the_remembered_folder(tmp_path: Path, monkeypatch) -> None:
    remembered = tmp_path / "remembered"
    remembered.mkdir()
    window = FakeWindow(None)
    bridge = make_bridge(tmp_path, window)
    bridge.settings_store.remember_folder(str(remembered))

    monkeypatch.setattr(bridge_module.sys, "platform", "linux")

    assert bridge.pick_folder() is None
    assert window.directories == [str(remembered)]
