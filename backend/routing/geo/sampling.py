"""Checkpoints every N miles with an ETA for each.

ETA uses the routing engine's per-step durations spread along the geometry in proportion to
distance, so slow city streets stay slow and interstates stay fast (docs/08-DECISIONS.md D-10).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .polyline import Coord, haversine_mi, locate, point_at_mile

ALLOWED_INTERVALS_MI = (10, 25, 50)
_MIN_TAIL_MI = 0.1  # skip a separate destination checkpoint if it is this close to the last one


@dataclass(frozen=True)
class Step:
    """One routing step: geometry vertex range [start_idx, end_idx] and its duration."""

    start_idx: int
    end_idx: int
    duration_s: float


@dataclass(frozen=True)
class SampledPoint:
    idx: int
    mile: float
    lon: float
    lat: float
    offset_s: float  # seconds after departure


def vertex_times(coords: Sequence[Coord], steps: Sequence[Step]) -> list[float]:
    """Cumulative seconds from departure at every geometry vertex."""
    n = len(coords)
    delta = [0.0] * n  # time spent arriving at vertex i from vertex i-1
    for step in steps:
        s, e = max(0, step.start_idx), min(n - 1, step.end_idx)
        if e <= s:
            if 0 <= e < n:
                delta[e] += step.duration_s
            continue
        legs = [haversine_mi(coords[i], coords[i + 1]) for i in range(s, e)]
        total = sum(legs)
        for k, leg in enumerate(legs):
            share = leg / total if total > 0 else 1.0 / len(legs)
            delta[s + k + 1] += step.duration_s * share

    times = [0.0] * n
    for i in range(1, n):
        times[i] = times[i - 1] + delta[i]
    return times


def time_at_mile(cum_mi: Sequence[float], times: Sequence[float], mile: float) -> float:
    i, t = locate(cum_mi, mile)
    return times[i] + (times[i + 1] - times[i]) * t


def sample_checkpoints(
    coords: Sequence[Coord],
    cum_mi: Sequence[float],
    times: Sequence[float],
    interval_mi: float,
) -> list[SampledPoint]:
    """Mile 0, every `interval_mi`, and the destination."""
    if interval_mi <= 0:
        raise ValueError("interval_mi must be positive")
    if len(coords) < 2:
        raise ValueError("route geometry needs at least two points")

    total = cum_mi[-1]
    miles: list[float] = []
    m = 0.0
    while m < total:
        miles.append(m)
        m += interval_mi
    if not miles or total - miles[-1] > _MIN_TAIL_MI:
        miles.append(total)
    else:
        miles[-1] = total

    points = []
    for idx, mile in enumerate(miles):
        lon, lat = point_at_mile(coords, cum_mi, mile)
        points.append(
            SampledPoint(
                idx=idx,
                mile=round(mile, 3),
                lon=lon,
                lat=lat,
                offset_s=time_at_mile(cum_mi, times, mile),
            )
        )
    return points
