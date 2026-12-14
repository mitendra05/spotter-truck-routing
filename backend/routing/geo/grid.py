"""Heatmap corridor grid: regular lat/lon points within a distance of any route.

Bounding box of all routes padded by 0.5 deg; spacing starts at 0.25 deg and grows until at most
`max_points` remain inside the corridor (docs/02-ARCHITECTURE.md, heatmap corridor).
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from .polyline import Coord, densify, haversine_mi

PAD_DEG = 0.5
START_SPACING_DEG = 0.25
SPACING_STEP_DEG = 0.05
CORRIDOR_MI = 40.0
MAX_POINTS = 400
_ROUTE_SAMPLE_MI = 5.0
_BUCKET_DEG = 1.0


def _route_buckets(routes: Sequence[Sequence[Coord]]) -> dict[tuple[int, int], list[Coord]]:
    buckets: dict[tuple[int, int], list[Coord]] = {}
    for route in routes:
        for p in densify(route, _ROUTE_SAMPLE_MI):
            buckets.setdefault((math.floor(p[0]), math.floor(p[1])), []).append(p)
    return buckets


def _near(point: Coord, buckets: dict[tuple[int, int], list[Coord]], corridor_mi: float) -> bool:
    lon_cells = 1 + math.ceil(corridor_mi / (69.0 * max(math.cos(math.radians(point[1])), 0.2)))
    cx, cy = math.floor(point[0]), math.floor(point[1])
    for dx in range(-lon_cells, lon_cells + 1):
        for dy in (-1, 0, 1):
            for q in buckets.get((cx + dx, cy + dy), ()):
                if haversine_mi(point, q) <= corridor_mi:
                    return True
    return False


def _grid(bbox: tuple[float, float, float, float], spacing: float) -> list[Coord]:
    min_lon, min_lat, max_lon, max_lat = bbox
    i0, i1 = math.floor(min_lon / spacing), math.ceil(max_lon / spacing)
    j0, j1 = math.floor(min_lat / spacing), math.ceil(max_lat / spacing)
    return [
        (round(i * spacing, 4), round(j * spacing, 4))
        for j in range(j0, j1 + 1)
        for i in range(i0, i1 + 1)
    ]


def corridor_grid(
    routes: Sequence[Sequence[Coord]],
    max_points: int = MAX_POINTS,
    corridor_mi: float = CORRIDOR_MI,
) -> tuple[float, list[Coord]]:
    """Return (spacing_deg, points) with len(points) <= max_points, all within the corridor."""
    all_pts = [p for route in routes for p in route]
    if not all_pts:
        raise ValueError("need at least one route")
    bbox = (
        min(p[0] for p in all_pts) - PAD_DEG,
        min(p[1] for p in all_pts) - PAD_DEG,
        max(p[0] for p in all_pts) + PAD_DEG,
        max(p[1] for p in all_pts) + PAD_DEG,
    )
    buckets = _route_buckets(routes)
    spacing = START_SPACING_DEG
    while True:
        points = [p for p in _grid(bbox, spacing) if _near(p, buckets, corridor_mi)]
        if len(points) <= max_points:
            return round(spacing, 4), points
        spacing += SPACING_STEP_DEG
