from __future__ import annotations

import pytest

from routing.errors import RouteNotFound, UpstreamTimeout
from routing.geo.polyline import bearing_deg, densify, destination_point, haversine_mi
from routing.geo.sampling import Step
from routing.services import alternatives as alt
from routing.services import ors
from routing.tests.conftest import load_fixture

ORIGIN, DEST = (-100.0, 40.0), (-90.0, 40.0)


def line(*points, duration_s: float) -> ors.OrsRoute:
    coords = tuple(densify(points, 1.0))
    miles = sum(haversine_mi(a, b) for a, b in zip(points, points[1:], strict=False))
    return ors.OrsRoute(
        coords=coords,
        distance_m=miles * 1609.344,
        duration_s=duration_s,
        steps=(Step(0, len(coords) - 1, duration_s),),
    )


BASE = line(ORIGIN, DEST, duration_s=36_000)


class FakeOrs:
    """Towns are named after the anchor's side and longitude; routes go through the town."""

    def __init__(self, monkeypatch, slow=(), same_as_base=(), unroutable=()):
        self.slow, self.same, self.unroutable = slow, same_as_base, unroutable
        self.via_calls: list[str] = []
        monkeypatch.setattr(ors, "directions", self.directions)
        monkeypatch.setattr(ors, "reverse_locality", self.reverse)
        monkeypatch.setattr(ors, "nearest_road_place", lambda lon, lat: None)

    def reverse(self, lon, lat):
        name = f"{'N' if lat > 40 else 'S'}{round(-lon)}"
        return ors.Town(name, f"{name}, XX, USA", round(lon), 41.0 if lat > 40 else 39.0)

    def directions(self, coords, load_lb, alternatives=False):
        if len(coords) == 2:
            return [BASE]
        town = coords[1]
        name = f"{'N' if town[1] > 40 else 'S'}{round(-town[0])}"
        self.via_calls.append(name)
        if name in self.unroutable:
            raise RouteNotFound()
        if name in self.same:
            return [BASE]
        duration = 36_000 * (1.7 if name in self.slow else 1.1)
        return [line(ORIGIN, town, DEST, duration_s=duration)]


# --- geometry of the anchors ----------------------------------------------------------------


@pytest.mark.parametrize(("miles", "expected"), [(50, 20.0), (400, 60.0), (2000, 150.0)])
def test_detour_offset_clamped(miles, expected):
    far = destination_point(ORIGIN, 90, miles)
    assert alt.detour_offset_mi(ORIGIN, far) == pytest.approx(expected, rel=1e-6)


def test_anchors_are_perpendicular_in_plan_order():
    anchors = alt.anchor_points(BASE, ORIGIN, DEST)
    d = alt.detour_offset_mi(ORIGIN, DEST)
    assert len(anchors) == 6
    # Bearing east: +90 deg is south, so the first anchor sits south of the midpoint.
    assert bearing_deg(ORIGIN, DEST) == pytest.approx(86.8, abs=0.5)
    assert anchors[0][1] < 40 < anchors[1][1]
    for anchor, (_, k) in zip(anchors, alt.ANCHOR_PLAN, strict=True):
        nearest = min(haversine_mi(anchor, p) for p in BASE.coords)
        assert nearest == pytest.approx(abs(k) * d, rel=0.05)
    assert anchors[2][0] < anchors[0][0] < anchors[3][0]  # 35%, 50%, 65% along the route


# --- via-town strategy ----------------------------------------------------------------------


def test_via_town_takes_first_two_valid_detours(monkeypatch):
    FakeOrs(monkeypatch)
    result = alt.get_three_routes(ORIGIN, DEST, 42_000)
    assert [o.label for o in result.options] == ["Fastest", "Via S95", "Via N95"]
    assert [o.id for o in result.options] == ["r0", "r1", "r2"]
    assert result.warnings == ()


def test_rejects_slow_overlapping_and_unroutable(monkeypatch):
    fake = FakeOrs(monkeypatch, slow={"S95"}, same_as_base={"N95"}, unroutable={"S97"})
    result = alt.get_three_routes(ORIGIN, DEST, 42_000)
    labels = [o.label for o in result.options]
    assert "Via S95" not in labels  # > 1.6 x fastest
    assert "Via N95" not in labels  # 100% overlap with fastest
    assert "Via S97" not in labels  # no route
    assert labels[0] == "Fastest" and len(labels) == 3
    assert "S95" in fake.via_calls


def test_fewer_than_three_warns(monkeypatch):
    FakeOrs(monkeypatch)
    monkeypatch.setattr(ors, "reverse_locality", lambda lon, lat: None)
    result = alt.get_three_routes(ORIGIN, DEST, 42_000)
    assert [o.label for o in result.options] == ["Fastest"]
    assert result.warnings == (alt.WARN_FEWER_ROUTES,)


def test_duplicate_town_counted_once(monkeypatch):
    FakeOrs(monkeypatch)
    monkeypatch.setattr(
        ors, "reverse_locality", lambda lon, lat: ors.Town("Same", "Same, XX, USA", -95, 41.0)
    )
    result = alt.get_three_routes(ORIGIN, DEST, 42_000)
    assert [o.label for o in result.options] == ["Fastest", "Via Same"]
    assert result.warnings == (alt.WARN_FEWER_ROUTES,)


# --- native strategy ------------------------------------------------------------------------


def test_short_trip_uses_native_alternatives(monkeypatch):
    routes = ors.parse_routes(load_fixture("ors_directions_alternatives_chicago_joliet.json"))
    calls = []

    def directions(coords, load_lb, alternatives=False):
        calls.append(alternatives)
        return list(reversed(routes)) if alternatives else [routes[0]]

    monkeypatch.setattr(ors, "directions", directions)
    result = alt.get_three_routes((-87.6298, 41.8781), (-88.0817, 41.525), 42_000)
    assert calls == [False, True]
    assert [o.label for o in result.options] == ["Fastest", "Alternative 1", "Alternative 2"]
    durations = [o.route.duration_s for o in result.options]
    assert durations == sorted(durations)
    assert result.warnings == ()


def test_native_limit_falls_back_to_via_town(monkeypatch):
    short_base = line((-88.0, 41.0), (-87.0, 41.0), duration_s=3600)
    assert short_base.distance_m < alt.NATIVE_MAX_M

    def directions(coords, load_lb, alternatives=False):
        if alternatives:
            raise ors.OrsLimitExceeded("too long")
        if len(coords) == 2:
            return [short_base]
        return [line(coords[0], coords[1], coords[2], duration_s=4000)]

    monkeypatch.setattr(ors, "directions", directions)
    monkeypatch.setattr(
        ors,
        "reverse_locality",
        lambda lon, lat: ors.Town(f"T{lat:.1f}", f"T{lat:.1f}", lon, lat),
    )
    result = alt.get_three_routes((-88.0, 41.0), (-87.0, 41.0), 42_000)
    assert result.options[0].label == "Fastest"
    assert all(o.label.startswith("Via ") for o in result.options[1:])


def test_falls_back_to_nearest_road_when_no_town(monkeypatch):
    FakeOrs(monkeypatch)
    monkeypatch.setattr(ors, "reverse_locality", lambda lon, lat: None)

    def road(lon, lat):
        north = lat > 40
        name = "North County" if north else "South County"
        return ors.Town(name, f"{name}, XX", round(lon), 41.0 if north else 39.0)

    monkeypatch.setattr(ors, "nearest_road_place", road)
    result = alt.get_three_routes(ORIGIN, DEST, 42_000)
    assert [o.label for o in result.options] == ["Fastest", "Via South County", "Via North County"]


def test_native_timeout_falls_back_to_via_town(monkeypatch):
    short_base = line((-88.0, 41.0), (-87.0, 41.0), duration_s=3600)

    def directions(coords, load_lb, alternatives=False):
        if alternatives:
            raise UpstreamTimeout()
        if len(coords) == 2:
            return [short_base]
        return [line(coords[0], coords[1], coords[2], duration_s=4000)]

    monkeypatch.setattr(ors, "directions", directions)
    monkeypatch.setattr(
        ors,
        "reverse_locality",
        lambda lon, lat: ors.Town(f"T{lat:.1f}", f"T{lat:.1f}", lon, lat),
    )
    result = alt.get_three_routes((-88.0, 41.0), (-87.0, 41.0), 42_000)
    assert result.options[0].label == "Fastest"
    assert len(result.options) == 3
