"""Bind Shamir shares to tag identities and gate authorization on k-of-n."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Mapping

from ..models import Share
from .shamir import ShareError, SharePoint, reconstruct


@dataclass(frozen=True, slots=True)
class GateResult:
    granted: bool
    reason: str
    used_tags: tuple[str, ...]


class ThresholdGate:
    def __init__(self, shares: Mapping[str, Share], k: int) -> None:
        if k < 2:
            raise ValueError("k must be at least 2 (a single tag must never authorize)")
        if len(shares) < k:
            raise ValueError("fewer shares than k")
        self.k = k
        self._shares = dict(shares)
        self._secret = self._validate_consistency()

    def _validate_consistency(self) -> int:
        """Every k-subset must reconstruct the same secret, else the file is corrupt."""
        points = {tag: SharePoint(share.x, share.y) for tag, share in self._shares.items()}
        secrets: set[int] = set()
        for subset in combinations(sorted(points), self.k):
            try:
                secrets.add(reconstruct([points[tag] for tag in subset]))
            except ShareError as exc:
                raise ValueError(f"invalid share set: {exc}") from exc
        if len(secrets) != 1:
            raise ValueError("share set is inconsistent: subsets reconstruct different secrets")
        return secrets.pop()

    @property
    def secret(self) -> int:
        return self._secret

    def evaluate(self, present_tags: tuple[str, ...]) -> GateResult:
        eligible = tuple(tag for tag in present_tags if tag in self._shares)
        if len(eligible) < self.k:
            return GateResult(
                granted=False,
                reason=f"only {len(eligible)} of {self.k} required tags present",
                used_tags=eligible,
            )
        points = [SharePoint(self._shares[tag].x, self._shares[tag].y) for tag in eligible[: self.k]]
        try:
            recovered = reconstruct(points)
        except ShareError as exc:
            return GateResult(granted=False, reason=str(exc), used_tags=eligible)
        if recovered != self._secret:
            return GateResult(granted=False, reason="share mismatch", used_tags=eligible)
        return GateResult(granted=True, reason="threshold satisfied", used_tags=eligible[: self.k])
