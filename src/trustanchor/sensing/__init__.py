"""Sensing layer: parse range frames, feed sources, judge presence."""

from .filter import PresenceJudge
from .frame import decode_frame, encode_frame
from .source import DistanceSource, SimulatedSource

__all__ = [
    "DistanceSource",
    "PresenceJudge",
    "SimulatedSource",
    "decode_frame",
    "encode_frame",
]
