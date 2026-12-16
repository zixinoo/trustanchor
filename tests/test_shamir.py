import pytest

from trustanchor.decision.shamir import ShareError, reconstruct, split


def test_any_two_of_three_reconstruct():
    points = split(123456789, 2, 3)
    for pair in [(0, 1), (1, 2), (0, 2)]:
        assert reconstruct([points[pair[0]], points[pair[1]]]) == 123456789


def test_single_share_cannot_authorize():
    points = split(999, 2, 3)
    # A one-share Lagrange interpolation yields a constant, not the secret.
    assert reconstruct([points[0]]) != 999


def test_three_of_five():
    points = split(424242, 3, 5)
    assert reconstruct([points[0], points[2], points[4]]) == 424242
    assert reconstruct([points[1], points[2]]) != 424242


def test_rejects_bad_parameters():
    with pytest.raises(ShareError):
        split(1, 1, 3)
    with pytest.raises(ShareError):
        split(1, 4, 3)


def test_rejects_duplicate_x():
    points = split(1, 2, 3)
    with pytest.raises(ShareError):
        reconstruct([points[0], points[0]])
