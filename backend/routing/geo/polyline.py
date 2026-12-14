"""Geometry helpers. Coordinates are (lon, lat) tuples, as in GeoJSON."""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Sequence

Coord = tuple[float, float]

EARTH_RADIUS_MI = 3958.7613
METERS_PER_MILE = 1609.344


def haversine_mi(a: Coord, b: Coord) -> float:
    lon1, lat1 = math.radians(a[0]), math.radians(a[1])
    lon2, lat2 = math.radians(b[0]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MI * math.asin(min(1.0, math.sqrt(h)))


def bearing_deg(a: Coord, b: Coord) -> float:
    """Initial great-circle bearing from a to b, degrees clockwise from north."""
    lat1, lat2 = math.radians(a[1]), math.radians(b[1])
    dlon = math.radians(b[0] - a[0])
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return math.degrees(math.atan2(x, y)) % 360


def destination_point(start: Coord, bearing: float, miles: float) -> Coord:
    """Point `miles` from `start` along `bearing` (degrees clockwise from north)."""
    lat1, lon1 = math.radians(start[1]), math.radians(start[0])
    brg, ang = math.radians(bearing), miles / EARTH_RADIUS_MI
    lat2 = math.asin(
        math.sin(lat1) * math.cos(ang) + math.cos(lat1) * math.sin(ang) * math.cos(brg)
    )
    lon2 = lon1 + math.atan2(
        math.sin(brg) * math.sin(ang) * math.cos(lat1),
        math.cos(ang) - math.sin(lat1) * math.sin(lat2),
    )
    return ((math.degrees(lon2) + 540) % 360 - 180, math.degrees(lat2))


def cumulative_miles(coords: Sequence[Coord]) -> list[float]:
    out = [0.0]
    for i in range(1, len(coords)):
        out.append(out[-1] + haversine_mi(coords[i - 1], coords[i]))
    return out


def locate(cum: Sequence[float], mile: float) -> tuple[int, float]:
    """Index i and fraction t so that `mile` lies t of the way from vertex i to vertex i+1."""
    if mile <= 0:
        return 0, 0.0
    if mile >= cum[-1]:
        return len(cum) - 2, 1.0
    i = bisect_right(cum, mile) - 1
    span = cum[i + 1] - cum[i]
    return i, (mile - cum[i]) / span if span > 0 else 0.0


def point_at_mile(coords: Sequence[Coord], cum: Sequence[float], mile: float) -> Coord:
    i, t = locate(cum, mile)
    a, b = coords[i], coords[i + 1]
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def slice_by_miles(
    coords: Sequence[Coord], cum: Sequence[float], from_mile: float, to_mile: float
) -> list[Coord]:
    """The part of the line between two distances, with interpolated end points."""
    if to_mile < from_mile:
        raise ValueError("to_mile must not be less than from_mile")
    start = point_at_mile(coords, cum, from_mile)
    end = point_at_mile(coords, cum, to_mile)
    inner = [tuple(coords[i]) for i in range(len(coords)) if from_mile < cum[i] < to_mile]
    return [start, *inner, end]


def densify(coords: Sequence[Coord], step_mi: float) -> list[Coord]:
    """Points every `step_mi` along the line (plus the end point)."""
    cum = cumulative_miles(coords)
    total = cum[-1]
    n = max(1, int(total // step_mi))
    pts = [point_at_mile(coords, cum, k * step_mi) for k in range(n + 1)]
    if total - n * step_mi > 1e-6:
        pts.append(tuple(coords[-1]))
    return pts


def overlap_ratio(
    candidate: Sequence[Coord],
    other: Sequence[Coord],
    tolerance_mi: float = 0.62,
    sample_mi: float = 2.0,
) -> float:
    """Share of the candidate's length that runs within `tolerance_mi` of `other` (1 km default)."""
    cell = 0.02  # degrees, roughly 1.4 mi; neighbour search covers the tolerance
    grid: dict[tuple[int, int], list[Coord]] = {}
    for p in densify(other, 0.3):
        grid.setdefault((int(p[0] // cell), int(p[1] // cell)), []).append(p)

    samples = densify(candidate, sample_mi)
    if not samples:
        return 0.0
    hits = 0
    for p in samples:
        cx, cy = int(p[0] // cell), int(p[1] // cell)
        near = (
            q for dx in (-1, 0, 1) for dy in (-1, 0, 1) for q in grid.get((cx + dx, cy + dy), ())
        )
        if any(haversine_mi(p, q) <= tolerance_mi for q in near):
            hits += 1
    return hits / len(samples)


def simplify(coords: Sequence[Coord], tolerance_deg: float = 0.0005) -> list[Coord]:
    """Iterative Douglas-Peucker. 0.0005 deg is roughly 50 m."""
    n = len(coords)
    if n < 3:
        return list(coords)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    tol2 = tolerance_deg**2
    while stack:
        start, end = stack.pop()
        ax, ay = coords[start]
        bx, by = coords[end]
        dx, dy = bx - ax, by - ay
        seg2 = dx * dx + dy * dy
        max_d2, index = -1.0, -1
        for i in range(start + 1, end):
            px, py = coords[i]
            if seg2 == 0:
                d2 = (px - ax) ** 2 + (py - ay) ** 2
            else:
                t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg2))
                d2 = (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2
            if d2 > max_d2:
                max_d2, index = d2, i
        if index != -1 and max_d2 > tol2:
            keep[index] = True
            stack.append((start, index))
            stack.append((index, end))
    return [c for c, k in zip(coords, keep, strict=True) if k]
