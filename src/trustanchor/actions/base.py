"""Action interface.

Actions are small, idempotent and side-effect only. The daemon owns logging
and dry-run control through ``ActionContext``, so individual actions stay easy
to test on any platform.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from ..models import ActionResult


@dataclass(frozen=True, slots=True)
class ActionContext:
    dry_run: bool = False


@runtime_checkable
class Action(Protocol):
    name: str

    def run(self, ctx: ActionContext) -> ActionResult:
        ...


class ContextAwareAction:
    """Base class that short-circuits execution in dry-run mode."""

    name = "unnamed"

    def run(self, ctx: ActionContext) -> ActionResult:
        if ctx.dry_run:
            return ActionResult(self.name, True, "dry-run, not executed")
        return self._execute()

    def _execute(self) -> ActionResult:
        raise NotImplementedError
