import math

import pytest

from routing.geo.polyline import (
    EARTH_RADIUS_MI,
    cumulative_miles,
    haversine_mi,
    overlap_ratio,
    simplify,
)
from routing.geo.sampling import Step, sample_checkpoints, time_at_mile, vertex_times

DEG_PER_MI_AT_EQUATOR = 180 / (math.pi * EARTH_RADIUS_MI)


def line_at_miles(*miles, lat=0.0):
    return [(m * DEG_PER_MI_AT_EQUATOR, lat) for m in miles]


def test_haversine_chicago_denver():
    assert haversine_mi((-87.6298, 41.8781), (-104.9903, 39.7392)) == pytest.approx(920, abs=5)


def test_eta_uses_per_step_speed():
    # 60 mi at 60 mph, then 30 mi at 30 mph. Mile 75 is 1 h + 15 mi at 30 mph = 1.5 h.
    coords = line_at_miles(0, 30, 60, 75, 90)
    cum = cumulative_miles(coords)
    times = vertex_times(coords, [Step(0, 2, 3600), Step(2, 4, 3600)])
    assert times[-1] == pytest.approx(7200)
    assert time_at_mile(cum, times, 75) == pytest.approx(5400, abs=1)


def test_zero_length_arrive_step_is_harmless():
    coords = line_at_miles(0, 50, 100)
    times = vertex_times(coords, [Step(0, 2, 7200), Step(2, 2, 0)])
    assert times == pytest.approx([0, 3600, 7200])


def test_checkpoints_every_interval_plus_destination():
    coords = line_at_miles(0, 40, 80, 110)
    cum = cumulative_miles(coords)
    times = vertex_times(coords, [Step(0, 3, 110 * 60)])  # 60 mph
    pts = sample_checkpoints(coords, cum, times, 25)
    assert [p.mile for p in pts] == pytest.approx([0, 25, 50, 75, 100, 110], abs=0.01)
    assert pts[2].offset_s == pytest.approx(50 * 60, abs=1)
    assert [p.idx for p in pts] == list(range(6))


def test_destination_not_duplicated_when_on_interval():
    coords = line_at_miles(0, 50)
    cum = cumulative_miles(coords)
    times = vertex_times(coords, [Step(0, 1, 3000)])
    pts = sample_checkpoints(coords, cum, times, 25)
    assert [round(p.mile) for p in pts] == [0, 25, 50]


def test_short_route_still_has_start_and_end():
    coords = line_at_miles(0, 3)
    cum = cumulative_miles(coords)
    pts = sample_checkpoints(coords, cum, vertex_times(coords, [Step(0, 1, 300)]), 50)
    assert len(pts) == 2


def test_overlap_identical_and_disjoint():
    a = line_at_miles(0, 100)
    b = line_at_miles(0, 100, lat=1.0)  # ~69 mi north
    assert overlap_ratio(a, a) == pytest.approx(1.0)
    assert overlap_ratio(a, b) == 0.0


def test_overlap_partial():
    a = line_at_miles(0, 100)
    b = line_at_miles(0, 50)
    assert overlap_ratio(a, b) == pytest.approx(0.5, abs=0.05)


def test_simplify_drops_collinear_points_keeps_corners():
    pts = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)]
    assert simplify(pts, 0.01) == [(0, 0), (2, 0), (2, 2)]


def test_haversine_symmetry():
    a, b = (-90.0, 40.0), (-91.0, 41.0)
    assert haversine_mi(a, b) == pytest.approx(haversine_mi(b, a))


def test_slice_by_miles_interpolates_ends():
    from routing.geo.polyline import cumulative_miles, slice_by_miles

    line = [(0.0, 0.0), (0.0, 1.0), (0.0, 2.0)]
    cum = cumulative_miles(line)
    part = slice_by_miles(line, cum, cum[1] / 2, cum[1] * 1.5)
    assert part[0] == pytest.approx((0.0, 0.5))
    assert part[1] == (0.0, 1.0)
    assert part[-1] == pytest.approx((0.0, 1.5))
    assert slice_by_miles(line, cum, 0, cum[-1])[0] == (0.0, 0.0)
    with pytest.raises(ValueError):
        slice_by_miles(line, cum, 2.0, 1.0)
