import pytest

from trustanchor.models import DistanceFrame, TagState
from trustanchor.sensing.filter import PresenceJudge
from trustanchor.sensing.frame import FrameError, decode_frame, encode_frame


def test_frame_roundtrip():
    frame = DistanceFrame("T1", 123.4, 999, 3)
    assert decode_frame(encode_frame(frame)) == frame


@pytest.mark.parametrize(
    "line",
    ['{"v":2,"tag":"T1","d":1,"t":1,"seq":1}', '{"v":1,"tag":"","d":1,"t":1,"seq":1}', "not json"],
)
def test_malformed_frames_rejected(line):
    with pytest.raises(FrameError):
        decode_frame(line)


def test_hysteresis_and_debounce():
    judge = PresenceJudge(tags=("T1",), near_cm=100, far_cm=200, confirm=2)
    assert judge.state_of("T1") is TagState.UNKNOWN
    judge.update(DistanceFrame("T1", 90, 1, 1))
    assert judge.state_of("T1") is TagState.UNKNOWN
    judge.update(DistanceFrame("T1", 90, 2, 2))
    assert judge.state_of("T1") is TagState.NEAR
    # Middle zone keeps previous state
    judge.update(DistanceFrame("T1", 150, 3, 3))
    assert judge.state_of("T1") is TagState.NEAR
    judge.update(DistanceFrame("T1", 300, 4, 4))
    assert judge.state_of("T1") is TagState.NEAR
    judge.update(DistanceFrame("T1", 300, 5, 5))
    assert judge.state_of("T1") is TagState.FAR


def test_stale_tag_fades_to_far():
    now = [0]
    judge = PresenceJudge(
        tags=("T1",), near_cm=100, far_cm=200, confirm=1, stale_after_ms=1000, clock=lambda: now[0]
    )
    judge.update(DistanceFrame("T1", 50, 0, 1))
    assert judge.state_of("T1") is TagState.NEAR
    now[0] = 2000
    assert judge.expire_stale() == ("T1",)
    assert judge.state_of("T1") is TagState.FAR
