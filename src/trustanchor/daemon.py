"""Wires sensing -> decision -> actions into one event loop.

Two things advance the loop independently:
  * frames arrive from the anchor (data-driven)
  * a ticker thread fires on a fixed interval (time-driven)

The ticker is essential. When the user walks away no tag answers, the anchor
stops producing frames, and a purely frame-driven loop would freeze with the
session stuck in LOCKING -- exactly when the lock must happen. Time-based
transitions (staleness, lock dwell) must therefore be driven by monotonic
time, not by frame arrival.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Iterable

from .actions.base import ActionContext
from .actions.chain import ActionChain
from .config import AppConfig
from .decision.state_machine import StateMachine
from .decision.threshold import ThresholdGate
from .models import DistanceFrame, Event
from .sensing.filter import PresenceJudge
from .sensing.source import DistanceSource

logger = logging.getLogger("trustanchor")


class Daemon:
    def __init__(
        self,
        config: AppConfig,
        source: DistanceSource,
        gate: ThresholdGate,
        chain: ActionChain,
        clock: Callable[[], int] | None = None,
        tick_interval_ms: int = 250,
    ) -> None:
        self.config = config
        self.source = source
        self.gate = gate
        self.chain = chain
        self.emitted: list[str] = []
        self.tick_interval_ms = tick_interval_ms
        self._external_clock = clock is not None

        # A monotonic clock is immune to NTP steps and manual time changes.
        # Both the judge (freshness) and the state machine (dwell) share it,
        # so their arithmetic is always on the same time base.
        self._clock_ms = clock or self._monotonic_now

        self.judge = PresenceJudge(
            tags=config.sensing.tags,
            near_cm=config.sensing.near_cm,
            far_cm=config.sensing.far_cm,
            confirm=config.sensing.confirm,
            stale_after_ms=config.sensing.stale_after_ms,
            clock=self._clock_ms,
        )
        self.machine = StateMachine(
            arm_ms=config.decision.arm_ms,
            lock_ms=config.decision.lock_ms,
            clock=self._clock_ms,
            emit=self.emitted.append,
        )
        self.ctx = ActionContext(dry_run=config.dry_run)

        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._ticker: threading.Thread | None = None

    @staticmethod
    def _monotonic_now() -> int:
        return time.monotonic_ns() // 1_000_000

    def _flush_emissions(self) -> None:
        while self.emitted:
            name = self.emitted.pop(0)
            logger.info("emit: %s", name)
            if name == "authorize":
                # MVP: log only. A future Credential Provider hooks in here.
                logger.info("authorization valid; automatic unlock is disabled in MVP")
            else:
                for result in self.chain.run(name, self.ctx):
                    logger.info("action %s: ok=%s %s", result.name, result.ok, result.detail)

    def on_frame(self, frame: DistanceFrame) -> None:
        with self._lock:
            # frame.timestamp_ms is deliberately NOT used for time arithmetic.
            self.judge.update(frame)
            present = self.judge.present_tags()
            decision = self.gate.evaluate(present)

            if decision.granted:
                self.machine.handle(Event.PROXIMITY_OK, present)
            else:
                self.machine.handle(Event.PROXIMITY_LOST, present)
            self._flush_emissions()
            logger.debug(
                "tag=%s state=%s d=%.1fcm present=%s granted=%s session=%s",
                frame.tag,
                self.judge.state_of(frame.tag).value,
                frame.distance_cm,
                present,
                decision.granted,
                self.machine.state.value,
            )

    def tick(self) -> None:
        with self._lock:
            expired = self.judge.expire_stale()
            present = self.judge.present_tags()
            decision = self.gate.evaluate(present)
            if expired and not decision.granted:
                self.machine.handle(Event.PROXIMITY_LOST, present)
            else:
                self.machine.handle(Event.TICK, present)
            self._flush_emissions()

    def _ticker_loop(self) -> None:
        while not self._stop.wait(self.tick_interval_ms / 1000):
            try:
                self.tick()
            except Exception:
                logger.exception("ticker cycle failed")

    def run(self, frames: Iterable[DistanceFrame]) -> None:
        # Scripted/replayed sources advance time themselves: no real-time
        # ticker, and tick() must be driven synchronously after each frame or
        # time-based transitions (dwell) would never advance.
        if not self._external_clock:
            self._ticker = threading.Thread(target=self._ticker_loop, daemon=True)
            self._ticker.start()
        try:
            for frame in frames:
                self.on_frame(frame)
                if self._external_clock:
                    self.tick()
        finally:
            self._stop.set()
            if self._ticker is not None:
                self._ticker.join(timeout=2)
            self.source.close()
