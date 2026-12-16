"""Serial frame codec.

Wire format (one JSON object per line, no whitespace required):

    {"v":1,"tag":"T1","d":123,"t":1699999999000,"seq":42}

Fields:
    v    protocol version, currently 1
    tag  tag identifier assigned at provisioning
    d    measured distance in centimetres (float)
    t    anchor monotonic timestamp in milliseconds
    seq  per-tag increasing sequence number
"""

from __future__ import annotations

import json

from ..models import DistanceFrame

VERSION = 1


class FrameError(ValueError):
    """Raised when a line is not a valid range frame."""


def encode_frame(frame: DistanceFrame) -> str:
    payload = {
        "v": VERSION,
        "tag": frame.tag,
        "d": round(frame.distance_cm, 1),
        "t": frame.timestamp_ms,
        "seq": frame.seq,
    }
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=True)


def decode_frame(line: str) -> DistanceFrame:
    try:
        raw = json.loads(line)
    except (TypeError, json.JSONDecodeError) as exc:
        raise FrameError(f"invalid JSON: {exc}") from exc

    if not isinstance(raw, dict):
        raise FrameError("frame must be a JSON object")
    if raw.get("v") != VERSION:
        raise FrameError(f"unsupported protocol version: {raw.get('v')!r}")

    tag = raw.get("tag")
    distance = raw.get("d")
    timestamp = raw.get("t")
    seq = raw.get("seq")

    if not isinstance(tag, str) or not tag:
        raise FrameError("tag must be a non-empty string")
    if not isinstance(distance, (int, float)) or isinstance(distance, bool):
        raise FrameError("d must be a number")
    if not isinstance(timestamp, int) or isinstance(timestamp, bool):
        raise FrameError("t must be an integer")
    if not isinstance(seq, int) or isinstance(seq, bool):
        raise FrameError("seq must be an integer")

    try:
        return DistanceFrame(tag=tag, distance_cm=float(distance), timestamp_ms=timestamp, seq=seq)
    except ValueError as exc:
        raise FrameError(str(exc)) from exc
