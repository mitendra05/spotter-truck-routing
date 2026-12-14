from __future__ import annotations

import pytest

from routing.geo.grid import corridor_grid
from routing.geo.polyline import densify, haversine_mi

CHICAGO = (-87.6298, 41.8781)
DENVER = (-104.9903, 39.7392)
OMAHA = (-95.9345, 41.2565)
MILWAUKEE = (-87.9065, 43.0389)


def _min_dist(p, routes):
    return min(haversine_mi(p, q) for r in routes for q in densify(r, 1.0))


def test_long_route_respects_cap_and_corridor():
    routes = [[CHICAGO, OMAHA, DENVER], [CHICAGO, (-96.0, 40.0), DENVER]]
    spacing, points = corridor_grid(routes)
    assert 0 < len(points) <= 400
    assert spacing >= 0.25
    assert all(_min_dist(p, routes) <= 40.5 for p in points)  # 5 mi route sampling slack


def test_short_route_keeps_start_spacing():
    spacing, points = corridor_grid([[MILWAUKEE, CHICAGO]])
    assert spacing == 0.25
    assert 0 < len(points) <= 400


def test_points_are_on_the_spacing_grid():
    spacing, points = corridor_grid([[CHICAGO, DENVER]])
    for lon, lat in points:
        assert lon / spacing == pytest.approx(round(lon / spacing), abs=1e-6)
        assert lat / spacing == pytest.approx(round(lat / spacing), abs=1e-6)


def test_tighter_cap_grows_spacing():
    s1, p1 = corridor_grid([[CHICAGO, DENVER]], max_points=400)
    s2, p2 = corridor_grid([[CHICAGO, DENVER]], max_points=100)
    assert s2 > s1 and len(p2) <= 100


def test_empty_routes_rejected():
    with pytest.raises(ValueError):
        corridor_grid([])
