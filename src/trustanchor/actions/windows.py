"""Windows privacy actions.

All calls use ctypes via the standard library; no third-party dependencies.
On non-Windows platforms they return a failed result with a clear reason so a
dry run on Linux/macOS does not silently pretend to have locked the machine.
"""

from __future__ import annotations

import ctypes
import platform
import subprocess

from ..models import ActionResult
from .base import ContextAwareAction


def _windows_only(name: str) -> ActionResult | None:
    if platform.system() != "Windows":
        return ActionResult(name, False, "requires Windows")
    return None


class LockWorkstation(ContextAwareAction):
    name = "lock_workstation"

    def _execute(self) -> ActionResult:
        unavailable = _windows_only(self.name)
        if unavailable:
            return unavailable
        ctypes.windll.user32.LockWorkStation()  # type: ignore[attr-defined]
        return ActionResult(self.name, True)


class ClearClipboard(ContextAwareAction):
    name = "clear_clipboard"

    def _execute(self) -> ActionResult:
        unavailable = _windows_only(self.name)
        if unavailable:
            return unavailable
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        for _ in range(3):
            if user32.EmptyClipboard():
                return ActionResult(self.name, True)
        return ActionResult(self.name, False, "EmptyClipboard failed")


class MuteAudio(ContextAwareAction):
    name = "mute_audio"

    def _execute(self) -> ActionResult:
        unavailable = _windows_only(self.name)
        if unavailable:
            return unavailable
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        WM_APPCOMMAND = 0x0319
        APPCOMMAND_VOLUME_MUTE = 8
        hwnd = user32.GetForegroundWindow()
        result = user32.SendMessageW(hwnd, WM_APPCOMMAND, 0, APPCOMMAND_VOLUME_MUTE << 16)
        return ActionResult(self.name, bool(result), "toggled system mute")


class StopRemoteDesktop(ContextAwareAction):
    """Sends a configurable hotkey to disconnect a remote-desktop session.

    Default is ToDesk's Ctrl+Shift+Alt+D. Override the key sequence in config.
    """

    name = "stop_remote_desktop"

    def __init__(self, keys: tuple[str, ...] = ("ctrl", "shift", "alt", "d")) -> None:
        self.keys = keys

    def _execute(self) -> ActionResult:
        unavailable = _windows_only(self.name)
        if unavailable:
            return unavailable
        try:
            import pyautogui  # type: ignore[import-not-found]

            pyautogui.hotkey(*self.keys)
        except ImportError:
            return ActionResult(self.name, False, "pyautogui not installed; install with [desktop] extra")
        return ActionResult(self.name, True, "+".join(self.keys))
