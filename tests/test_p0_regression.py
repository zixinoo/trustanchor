"""Regression tests for the two P0 defects found in real-hardware review.

1. Firmware frames carry ESP32 millis() (origin at boot), while the host uses
   a monotonic clock with a completely different origin. Freshness must be
   measured with the host clock only.
2. When the user walks away, the anchor emits no frames. Time-driven
   transitions (stale fade + lock dwell) must still advance via the ticker.
"""

import time

from trustanchor.actions.base import ActionContext
from trustanchor.actions.chain import ActionChain
from trustanchor.config import AppConfig, DecisionConfig, SensingConfig
from trustanchor.daemon import Daemon
from trustanchor.decision.shamir import split
from trustanchor.decision.threshold import ThresholdGate
from trustanchor.models import DistanceFrame, SessionState, Share, TagState
from trustanchor.sensing.source import SimulatedSource


def _gate() -> ThresholdGate:
    tags = ("T1", "T2", "T3")
    points = split(777, 2, 3)
    shares = {t: Share(tag=t, x=p.x, y=p.y) for t, p in zip(tags, points)}
    return ThresholdGate(shares, k=2)


def _config() -> AppConfig:
    return AppConfig(
        sensing=SensingConfig(tags=("T1", "T2", "T3"), near_cm=100, far_cm=200,
                              confirm=1, stale_after_ms=500),
        decision=DecisionConfig(k=2, arm_ms=0, lock_ms=300),
        dry_run=True,
    )


def _daemon(clock) -> Daemon:
    return Daemon(_config(), SimulatedSource([]), _gate(), ActionChain(), clock=clock)


def test_firmware_millis_does_not_expire_tags():
    """Frame t=1234 (boot millis) vs host t~1e12 must not look stale."""
    host = [10**12]
    d = _daemon(lambda: host[0])
    for i, tag in enumerate(("T1", "T2")):
        d.on_frame(DistanceFrame(tag, 50.0, 1234 + i, i))
    assert d.judge.state_of("T1") is TagState.NEAR
    assert d.judge.state_of("T2") is TagState.NEAR
    assert d.machine.state is SessionState.AUTHORIZED

    # Advance host time slightly (below stale_after_ms) while firmware t
    # stays tiny. Old code would compute 1e12 - 1234 and fade immediately.
    host[0] += 200
    d.tick()
    assert d.judge.state_of("T1") is TagState.NEAR
    assert d.judge.state_of("T2") is TagState.NEAR
    assert d.machine.state is SessionState.AUTHORIZED


def test_lock_completes_with_no_new_frames():
    """After the user leaves, only ticks happen; the lock must still fire."""
    host = [0]
    emitted: list[str] = []
    d = _daemon(lambda: host[0])
    d.machine._emit = emitted.append
    for i, tag in enumerate(("T1", "T2")):
        d.on_frame(DistanceFrame(tag, 50.0, 0, i))
    assert d.machine.state is SessionState.AUTHORIZED

    # No more frames ever arrive. Time moves forward, ticker calls tick().
    host[0] = 600
    d.tick()  # tags go stale -> PROXIMITY_LOST -> LOCKING
    assert d.machine.state is SessionState.LOCKING

    host[0] = 1000  # lock_ms elapsed
    d.tick()
    assert d.machine.state is SessionState.LOCKED
    assert "lock" in emitted


def test_ticker_thread_drives_lock_without_frames():
    """The background ticker alone must advance the dwell and lock."""
    import threading

    # Real monotonic clock so the ticker sees time actually moving.
    cfg = AppConfig(
        sensing=SensingConfig(tags=("T1", "T2", "T3"), near_cm=100, far_cm=200,
                              confirm=1, stale_after_ms=150),
        decision=DecisionConfig(k=2, arm_ms=0, lock_ms=150),
        dry_run=True,
    )
    d = Daemon(cfg, SimulatedSource([]), _gate(), ActionChain(), tick_interval_ms=10)
    for i, tag in enumerate(("T1", "T2")):
        d.on_frame(DistanceFrame(tag, 50.0, 0, i))
    assert d.machine.state is SessionState.AUTHORIZED

    thread = threading.Thread(target=d._ticker_loop, daemon=True)
    thread.start()
    try:
        # No frames from here on. Only ticks advance the state machine.
        deadline = time.monotonic() + 2
        while d.machine.state is not SessionState.LOCKED and time.monotonic() < deadline:
            time.sleep(0.01)
        assert d.machine.state is SessionState.LOCKED
    finally:
        d._stop.set()
        thread.join(timeout=1)
