"""Named, ordered action chains.

Each emission maps to one chain so a privacy action never runs twice:
    prepare_privacy -> clear clipboard, stop remote desktop, mute
    lock            -> lock workstation only
"""

from __future__ import annotations

from typing import Iterable, Mapping

from ..models import ActionResult
from .base import Action, ActionContext


class ActionChain:
    def __init__(self, groups: Mapping[str, Iterable[Action]] | None = None) -> None:
        self._groups: dict[str, list[Action]] = {
            name: list(actions) for name, actions in (groups or {}).items()
        }

    def add(self, name: str, *actions: Action) -> ActionChain:
        self._groups.setdefault(name, []).extend(actions)
        return self

    def names(self) -> tuple[str, ...]:
        return tuple(self._groups)

    def run(self, name: str, ctx: ActionContext) -> list[ActionResult]:
        return [action.run(ctx) for action in self._groups.get(name, [])]
