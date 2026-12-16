"""Action layer: privacy actions executed on lock transitions."""

from .base import Action, ActionContext, ContextAwareAction
from .chain import ActionChain
from .windows import ClearClipboard, LockWorkstation, MuteAudio, StopRemoteDesktop

__all__ = [
    "Action",
    "ActionChain",
    "ActionContext",
    "ClearClipboard",
    "ContextAwareAction",
    "LockWorkstation",
    "MuteAudio",
    "StopRemoteDesktop",
]
