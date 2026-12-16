from trustanchor.decision.state_machine import StateMachine
from trustanchor.models import Event, SessionState


def test_arm_requires_dwell_then_authorizes():
    emitted = []
    m = StateMachine(arm_ms=1000, lock_ms=500, clock=lambda: 0, emit=emitted.append)
    m.handle(Event.PROXIMITY_OK, ("T1", "T2"), now=0)
    assert m.state is SessionState.ARMING
    m.handle(Event.TICK, ("T1", "T2"), now=500)
    assert m.state is SessionState.ARMING
    m.handle(Event.TICK, ("T1", "T2"), now=1000)
    assert m.state is SessionState.AUTHORIZED
    assert "authorize" in emitted


def test_loss_triggers_privacy_then_lock_after_dwell():
    emitted = []
    m = StateMachine(arm_ms=0, lock_ms=500, clock=lambda: 0, emit=emitted.append)
    m.handle(Event.PROXIMITY_OK, ("T1", "T2"), now=0)
    assert m.state is SessionState.AUTHORIZED
    m.handle(Event.PROXIMITY_LOST, (), now=100)
    assert m.state is SessionState.LOCKING
    assert emitted.count("prepare_privacy") == 1
    m.handle(Event.TICK, (), now=599)
    assert m.state is SessionState.LOCKING
    m.handle(Event.TICK, (), now=600)
    assert m.state is SessionState.LOCKED
    assert emitted.count("lock") == 1


def test_return_before_lock_cancels_it():
    emitted = []
    m = StateMachine(arm_ms=0, lock_ms=500, emit=emitted.append)
    m.handle(Event.PROXIMITY_OK, ("T1", "T2"), now=0)
    m.handle(Event.PROXIMITY_LOST, (), now=100)
    m.handle(Event.PROXIMITY_OK, ("T1", "T2"), now=200)
    assert m.state is SessionState.ARMING
    m.handle(Event.TICK, ("T1", "T2"), now=300)
    assert "lock" not in emitted


def test_duress_and_manual_lock_emit_privacy():
    emitted = []
    m = StateMachine(emit=emitted.append)
    m.handle(Event.DURESS_PIN, now=0)
    assert m.state is SessionState.LOCKED
    assert "duress" in emitted and "lock" in emitted
    emitted.clear()
    m.handle(Event.USER_LOCK, now=0)
    assert "prepare_privacy" in emitted and "lock" in emitted
