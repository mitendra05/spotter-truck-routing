"""Turn checkpoint levels into miles per level and a distance-weighted average risk.

Each stretch between two consecutive checkpoints takes the worse of its two endpoint levels
(docs/08-DECISIONS.md D-03). A missing level (beyond forecast) defers to the other end; if both
ends are missing the miles are UNKNOWN.
"""

from __future__ import annotations

from dataclasses import dataclass

from .levels import LEVEL_KEYS, UNKNOWN, RiskLevel


@dataclass(frozen=True)
class Segment:
    from_mile: float
    to_mile: float
    level: RiskLevel | None

    @property
    def miles(self) -> float:
        return self.to_mile - self.from_mile

    @property
    def label(self) -> str:
        return self.level.name if self.level is not None else UNKNOWN


@dataclass(frozen=True)
class RouteRiskSummary:
    miles_by_level: dict[str, float]
    avg_risk: float | None
    max_level: RiskLevel | None
    segments: tuple[Segment, ...]

    def miles(self, level: RiskLevel) -> float:
        return self.miles_by_level[level.name]


def segment_level(a: RiskLevel | None, b: RiskLevel | None) -> RiskLevel | None:
    if a is None:
        return b
    if b is None:
        return a
    return max(a, b)


def summarize(checkpoint_miles: list[float], levels: list[RiskLevel | None]) -> RouteRiskSummary:
    if len(checkpoint_miles) != len(levels):
        raise ValueError("checkpoint_miles and levels must have the same length")
    if len(checkpoint_miles) < 2:
        raise ValueError("a route needs at least two checkpoints")

    segments = tuple(
        Segment(
            checkpoint_miles[i], checkpoint_miles[i + 1], segment_level(levels[i], levels[i + 1])
        )
        for i in range(len(levels) - 1)
    )

    miles_by_level = dict.fromkeys(LEVEL_KEYS, 0.0)
    weighted = 0.0
    known_miles = 0.0
    for seg in segments:
        miles_by_level[seg.label] += seg.miles
        if seg.level is not None:
            weighted += int(seg.level) * seg.miles
            known_miles += seg.miles

    known_levels = [lvl for lvl in levels if lvl is not None]
    return RouteRiskSummary(
        miles_by_level={k: round(v, 2) for k, v in miles_by_level.items()},
        avg_risk=round(weighted / known_miles, 3) if known_miles > 0 else None,
        max_level=max(known_levels) if known_levels else None,
        segments=segments,
    )
