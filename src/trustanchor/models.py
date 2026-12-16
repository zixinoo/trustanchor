"""Shared data types for the sensing, decision and action layers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class TagState(Enum):
    NEAR = "near"
    FAR = "far"
    UNKNOWN = "unknown"


class SessionState(Enum):
    LOCKED = "locked"
    ARMING = "arming"
    AUTHORIZED = "authorized"
    LOCKING = "locking"
    DURESS = "duress"


class Event(Enum):
    PROXIMITY_OK = "proximity_ok"
    PROXIMITY_LOST = "proximity_lost"
    TICK = "tick"
    USER_LOCK = "user_lock"
    DURESS_PIN = "duress_pin"


@dataclass(frozen=True, slots=True)
class DistanceFrame:
    """One UWB range measurement produced by the anchor firmware."""

    tag: str
    distance_cm: float
    timestamp_ms: int
    seq: int

    def __post_init__(self) -> None:
        if not self.tag:
            raise ValueError("tag id must not be empty")
        if self.distance_cm < 0:
            raise ValueError("distance_cm must be non-negative")
        if self.seq < 0:
            raise ValueError("seq must be non-negative")


@dataclass(frozen=True, slots=True)
class Share:
    """A Shamir share bound to one physical tag."""

    tag: str
    x: int
    y: int


@dataclass(frozen=True, slots=True)
class Decision:
    """Output of one decision cycle."""

    state: SessionState
    granted: bool
    present_tags: tuple[str, ...]
    reason: str


@dataclass(frozen=True, slots=True)
class ActionResult:
    name: str
    ok: bool
    detail: str = ""
