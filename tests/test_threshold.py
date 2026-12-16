import pytest

from trustanchor.decision.threshold import ThresholdGate
from trustanchor.models import Share
from trustanchor.decision.shamir import split


@pytest.fixture
def gate():
    tags = ("T1", "T2", "T3")
    points = split(777, 2, 3)
    shares = {tag: Share(tag=tag, x=p.x, y=p.y) for tag, p in zip(tags, points)}
    return ThresholdGate(shares, k=2)


def test_two_tags_grant(gate):
    result = gate.evaluate(("T1", "T2"))
    assert result.granted is True
    assert len(result.used_tags) == 2


def test_one_tag_denies(gate):
    assert gate.evaluate(("T1",)).granted is False


def test_unknown_tag_does_not_count(gate):
    assert gate.evaluate(("T1", "GHOST")).granted is False


def test_corrupt_share_set_is_rejected():
    shares = {
        "T1": Share("T1", 1, 100),
        "T2": Share("T2", 2, 200),
        "T3": Share("T3", 3, 999999),
    }
    with pytest.raises(ValueError):
        ThresholdGate(shares, k=2)
