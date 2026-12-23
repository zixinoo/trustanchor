"""Per-tag presence judgement with smoothing, hysteresis and debounce.

Raw UWB ranges jitter at room boundaries. A tag is only declared NEAR after
``confirm`` consecutive readings below ``near_cm``, and only declared FAR
after ``confirm`` consecutive readings above ``far_cm``. Values in between
keep the previous state (hysteresis), which prevents flapping.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ..models import DistanceFrame, TagState


@dataclass(slots=True)
class _Tracker:
    state: TagState = TagState.UNKNOWN
    streak: int = 0
    smoothed_cm: float | None = None
    last_seen_ms: int = 0
    last_seq: int | None = None


TimeFn = Callable[[], int]


class PresenceJudge:
    def __init__(
        self,
        tags: tuple[str, ...],
        near_cm: float = 150.0,
        far_cm: float = 250.0,
        confirm: int = 3,
        ema_alpha: float = 0.5,
        stale_after_ms: int = 5000,
        clock: TimeFn | None = None,
    ) -> None:
        if near_cm >= far_cm:
            raise ValueError("near_cm must be smaller than far_cm")
        if confirm < 1:
            raise ValueError("confirm must be at least 1")
        if not 0 < ema_alpha <= 1:
            raise ValueError("ema_alpha must be in (0, 1]")
        self.near_cm = near_cm
        self.far_cm = far_cm
        self.confirm = confirm
        self.ema_alpha = ema_alpha
        self.stale_after_ms = stale_after_ms
        self._clock = clock or (lambda: 0)
        self._trackers = {tag: _Tracker() for tag in tags}

    def update(self, frame: DistanceFrame) -> TagState:
        tracker = self._trackers.get(frame.tag)
        if tracker is None:
            return TagState.UNKNOWN

        # Per-tag seq must strictly increase. Replayed or out-of-order frames
        # are dropped before they can influence presence (see docs/protocol.md).
        if tracker.last_seq is not None and frame.seq <= tracker.last_seq:
            return tracker.state
        tracker.last_seq = frame.seq

        # Freshness is measured with the HOST clock, not frame.timestamp_ms.
        # The firmware timestamp is ESP32 millis() (origin at boot), while the
        # host dwell clock is monotonic with a different origin. Subtracting
        # the two yields a huge number and would mark every tag stale instantly.
        # Keep frame.timestamp_ms for diagnostics only, never for decisions.
        tracker.last_seen_ms = int(self._clock())
        value = frame.distance_cm
        if tracker.smoothed_cm is None:
            tracker.smoothed_cm = value
        else:
            tracker.smoothed_cm += self.ema_alpha * (value - tracker.smoothed_cm)

        if tracker.smoothed_cm <= self.near_cm:
            candidate = TagState.NEAR
        elif tracker.smoothed_cm >= self.far_cm:
            candidate = TagState.FAR
        else:
            tracker.streak = 0
            return tracker.state

        if candidate == tracker.state:
            tracker.streak = 0
        else:
            tracker.streak += 1
            if tracker.streak >= self.confirm:
                tracker.state = candidate
                tracker.streak = 0
        return tracker.state

    def expire_stale(self) -> tuple[str, ...]:
        """Fade tags with no recent frames to FAR. Returns tags that changed."""
        now = self._clock()
        changed: list[str] = []
        for tag, tracker in self._trackers.items():
            if tracker.state is TagState.UNKNOWN:
                continue
            if now - tracker.last_seen_ms < self.stale_after_ms:
                continue
            if tracker.state is TagState.NEAR:
                tracker.state = TagState.FAR
                tracker.streak = 0
                tracker.smoothed_cm = None
                changed.append(tag)
        return tuple(changed)

    def present_tags(self) -> tuple[str, ...]:
        return tuple(
            tag for tag, tracker in self._trackers.items() if tracker.state is TagState.NEAR
        )

    def state_of(self, tag: str) -> TagState:
        tracker = self._trackers.get(tag)
        return tracker.state if tracker else TagState.UNKNOWN
