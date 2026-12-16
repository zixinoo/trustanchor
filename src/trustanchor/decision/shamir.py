"""Shamir secret sharing over the prime field GF(2^31 - 1).

2^31 - 1 is a Mersenne prime, which lets us use Fermat's little theorem for
inversion: inv(a) = a^(p-2) mod p. All arithmetic stays in Python ints.

Security note: a share is a static credential. Shamir prevents a single
stolen tag from authorizing, but it does not by itself prove the tag is
physically present -- that is the job of UWB ranging in the sensing layer.
Do not feed a share into this module unless the tag passed a fresh UWB range
check.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

PRIME = 2**31 - 1


class ShareError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class SharePoint:
    x: int
    y: int

    def __post_init__(self) -> None:
        if not 1 <= self.x < PRIME:
            raise ShareError(f"x out of range: {self.x}")
        if not 0 <= self.y < PRIME:
            raise ShareError(f"y out of range: {self.y}")


def _poly_eval(coefficients: Sequence[int], x: int) -> int:
    value = 0
    for coefficient in reversed(coefficients):
        value = (value * x + coefficient) % PRIME
    return value


def split(secret: int, k: int, n: int, rng=None) -> tuple[SharePoint, ...]:
    """Split ``secret`` into ``n`` shares, any ``k`` of which reconstruct it."""
    import random

    if not 2 <= k <= n:
        raise ShareError("require 2 <= k <= n")
    if n >= PRIME:
        raise ShareError("too many shares for this field")
    if not 0 <= secret < PRIME:
        raise ShareError("secret out of range")
    generator = rng or random.SystemRandom()

    coefficients = [secret] + [generator.randrange(1, PRIME) for _ in range(k - 1)]
    return tuple(SharePoint(x=i, y=_poly_eval(coefficients, i)) for i in range(1, n + 1))


def reconstruct(shares: Sequence[SharePoint]) -> int:
    """Lagrange interpolation at x=0. Needs at least k shares from split()."""
    if not shares:
        raise ShareError("no shares supplied")

    points = list(shares)
    xs = [p.x for p in points]
    if len(set(xs)) != len(xs):
        raise ShareError("duplicate x values are not allowed")

    secret = 0
    for i, point in enumerate(points):
        numerator = 1
        denominator = 1
        for j, other in enumerate(points):
            if i == j:
                continue
            numerator = (numerator * (-other.x)) % PRIME
            denominator = (denominator * (point.x - other.x)) % PRIME
        if denominator == 0:
            raise ShareError("zero denominator in interpolation")
        term = point.y * numerator * pow(denominator, PRIME - 2, PRIME)
        secret = (secret + term) % PRIME
    return secret
