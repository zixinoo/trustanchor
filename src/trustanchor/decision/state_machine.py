"""Session state machine.

MVP policy: automatic LOCK on absence, but NO automatic unlock. Reaching
AUTHORIZED means "credentials are valid and the user is present"; the host
may use that to show a readiness hint, but unlocking still needs an explicit
user action (PIN / Hello). A Credential Provider can be added later without
changing this state machine -- it would consume the ``authorize`` emission.
"""

from __future__ import annotations

from typing import Callable

from ..models import Decision, Event, SessionState

EmitFn = Callable[[str], None]
TimeFn = Callable[[], int]


class StateMachine:
    def __init__(
        self,
        arm_ms: int = 3000,
        lock_ms: int = 2000,
        clock: TimeFn | None = None,
        emit: EmitFn | None = None,
    ) -> None:
        if arm_ms < 0 or lock_ms < 0:
            raise ValueError("dwell times must be non-negative")
        self.arm_ms = arm_ms
        self.lock_ms = lock_ms
        self._clock = clock or (lambda: 0)
        self._emit = emit or (lambda name: None)
        self.state = SessionState.LOCKED
        self._ok_since: int | None = None
        self._lost_since: int | None = None
        self._privacy_prepared = False

    def handle(
        self,
        event: Event,
        present_tags: tuple[str, ...] = (),
        now: int | None = None,
    ) -> Decision:
        now = self._clock() if now is None else now

        if event is Event.DURESS_PIN:
            self.state = SessionState.DURESS
            self._emit("duress")
            self._emit("prepare_privacy")
            self._emit("lock")
            self.state = SessionState.LOCKED
            self._reset_timers()
            return Decision(self.state, False, present_tags, "duress pin")

        if event is Event.USER_LOCK:
            self._emit("prepare_privacy")
            self._emit("lock")
            self.state = SessionState.LOCKED
            self._reset_timers()
            return Decision(self.state, False, present_tags, "manual lock")

        if event is Event.PROXIMITY_OK:
            self._lost_since = None
            if self.state in (SessionState.LOCKED, SessionState.ARMING):
                if self._ok_since is None:
                    self._ok_since = now
                    self.state = SessionState.ARMING
                if now - self._ok_since >= self.arm_ms:
                    self.state = SessionState.AUTHORIZED
                    self._emit("authorize")
            elif self.state is SessionState.LOCKING:
                # User came back before the lock fired: cancel the lock.
                self.state = SessionState.ARMING
                self._privacy_prepared = False
                self._ok_since = now
            return Decision(self.state, self.state is SessionState.AUTHORIZED, present_tags, "proximity ok")

        if event is Event.PROXIMITY_LOST:
            self._ok_since = None
            if self.state in (SessionState.AUTHORIZED, SessionState.ARMING):
                self.state = SessionState.LOCKING
                self._lost_since = now
                if not self._privacy_prepared:
                    self._emit("prepare_privacy")
                    self._privacy_prepared = True
            return Decision(self.state, False, present_tags, "proximity lost")

        # TICK: advance dwell timers.
        if self.state is SessionState.ARMING and self._ok_since is not None:
            if now - self._ok_since >= self.arm_ms:
                self.state = SessionState.AUTHORIZED
                self._emit("authorize")
        elif self.state is SessionState.LOCKING and self._lost_since is not None:
            if now - self._lost_since >= self.lock_ms:
                self._emit("lock")
                self.state = SessionState.LOCKED
                self._reset_timers()
        return Decision(self.state, self.state is SessionState.AUTHORIZED, present_tags, "tick")

    def _reset_timers(self) -> None:
        self._ok_since = None
        self._lost_since = None
        self._privacy_prepared = False
