"""Windows privacy actions.

All calls use ctypes via the standard library; no third-party dependencies.
On non-Windows platforms they return a failed result with a clear reason so a
dry run on Linux/macOS does not silently pretend to have locked the machine.
"""

from __future__ import annotations

import ctypes
import platform
import uuid
from ctypes import wintypes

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


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _guid(value: str) -> _GUID:
    return _GUID.from_buffer_copy(uuid.UUID(value).bytes_le)


def _vcall(ptr: int, index: int, restype, *argtypes):
    """Resolve a COM vtable slot as a stdcall function pointer."""
    vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p)).contents.value
    addr = ctypes.cast(
        vtable + index * ctypes.sizeof(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p)
    ).contents.value
    return ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(addr)


def _set_windows_mute() -> bool:
    """Force the default render endpoint to muted via Core Audio COM.

    Returns True on success, False when COM is unavailable so the caller can
    fall back to the legacy toggle message.
    """
    HRESULT = ctypes.c_long
    CLSCTX_ALL = 0x17
    CLSID_MM_DEVICE_ENUM = "BCDE0395-E52F-467C-8E3D-C4579291692E"
    IID_IMM_DEVICE_ENUM = "A95664D2-9614-4F35-A746-DE8DB63617E6"
    IID_IAUDIO_ENDPOINT_VOLUME = "5CDF2C82-841E-4546-9722-0CF74078229A"

    ole32 = ctypes.windll.ole32  # type: ignore[attr-defined]
    ole32.CoInitializeEx(None, 0)
    enum_ptr = device_ptr = vol_ptr = ctypes.c_void_p()
    try:
        clsid = _guid(CLSID_MM_DEVICE_ENUM)
        iid_enum = _guid(IID_IMM_DEVICE_ENUM)
        iid_vol = _guid(IID_IAUDIO_ENDPOINT_VOLUME)
        if ole32.CoCreateInstance(
            ctypes.byref(clsid), None, CLSCTX_ALL,
            ctypes.byref(iid_enum), ctypes.byref(enum_ptr),
        ) < 0 or not enum_ptr.value:
            return False
        # IMMDeviceEnumerator::GetDefaultAudioEndpoint(eRender, eConsole, ...)
        get_endpoint = _vcall(
            enum_ptr.value, 4, HRESULT, ctypes.c_int, ctypes.c_int,
            ctypes.POINTER(ctypes.c_void_p),
        )
        if get_endpoint(enum_ptr, 0, 0, ctypes.byref(device_ptr)) < 0 or not device_ptr.value:
            return False
        # IMMDevice::Activate(REFIID, CLSCTX_ALL, nullptr, ...)
        activate = _vcall(
            device_ptr.value, 3, HRESULT, ctypes.POINTER(_GUID),
            wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
        )
        if activate(device_ptr, ctypes.byref(iid_vol), CLSCTX_ALL, None,
                    ctypes.byref(vol_ptr)) < 0 or not vol_ptr.value:
            return False
        # IAudioEndpointVolume::SetMute(BOOL bMute, LPCGUID pguidEventContext)
        set_mute = _vcall(
            vol_ptr.value, 14, HRESULT, wintypes.BOOL, ctypes.c_void_p
        )
        return set_mute(vol_ptr, 1, None) >= 0
    except Exception:
        return False
    finally:
        for ptr in (vol_ptr, device_ptr, enum_ptr):
            if ptr.value:
                try:
                    _vcall(ptr.value, 2, wintypes.ULONG)()  # IUnknown::Release
                except Exception:
                    pass
        ole32.CoUninitialize()


class MuteAudio(ContextAwareAction):
    """Mute audio explicitly; repeated calls keep the system muted."""

    name = "mute_audio"

    def _execute(self) -> ActionResult:
        unavailable = _windows_only(self.name)
        if unavailable:
            return unavailable
        if _set_windows_mute():
            return ActionResult(self.name, True, "muted default output device")
        # Fallback: WM_APPCOMMAND toggles mute, so only use it when Core Audio
        # is unavailable and report the weaker guarantee in the result.
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        WM_APPCOMMAND = 0x0319
        APPCOMMAND_VOLUME_MUTE = 8
        hwnd = user32.GetForegroundWindow()
        result = user32.SendMessageW(hwnd, WM_APPCOMMAND, 0, APPCOMMAND_VOLUME_MUTE << 16)
        return ActionResult(self.name, bool(result), "toggled system mute (fallback)")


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
