from __future__ import annotations

import json
from urllib.parse import parse_qs

import httpx
import pytest

from routing.errors import RouteNotFound, UpstreamError, UpstreamHTTPError, UpstreamTimeout
from routing.geo.polyline import cumulative_miles
from routing.geo.sampling import vertex_times
from routing.services import ors
from routing.tests.conftest import load_fixture

CHI, DEN = (-87.6298, 41.8781), (-104.9903, 39.7392)


@pytest.fixture(autouse=True)
def _key(settings):
    settings.ORS_API_KEY = "test-key"
    settings.ORS_BASE_URL = "https://api.heigit.org"


def respond(fixture: str, status: int = 200):
    return lambda request: httpx.Response(status, json=load_fixture(fixture))


# --- directions -----------------------------------------------------------------------------


def test_parse_long_route_fixture():
    (route,) = ors.parse_routes(load_fixture("ors_directions_chicago_denver.json"))
    assert route.distance_mi == pytest.approx(1004.1, abs=0.1)
    assert route.duration_s == pytest.approx(68845.0)
    assert route.coords[0] == pytest.approx((-87.629798, 41.878094), abs=1e-3)
    assert route.steps[-1].end_idx == len(route.coords) - 1


def test_step_way_points_are_global_across_via_segments():
    (route,) = ors.parse_routes(load_fixture("ors_directions_chicago_desmoines_denver.json"))
    assert route.steps[-1].end_idx == len(route.coords) - 1
    starts = [s.start_idx for s in route.steps]
    assert starts == sorted(starts)


def test_step_durations_reproduce_route_duration():
    (route,) = ors.parse_routes(load_fixture("ors_directions_chicago_desmoines_denver.json"))
    times = vertex_times(route.coords, route.steps)
    assert times[-1] == pytest.approx(route.duration_s, rel=1e-3)
    assert cumulative_miles(route.coords)[-1] == pytest.approx(route.distance_mi, rel=0.01)


def test_parse_native_alternatives_fixture():
    routes = ors.parse_routes(load_fixture("ors_directions_alternatives_chicago_joliet.json"))
    assert len(routes) == 3
    assert all(r.distance_m < 100_000 for r in routes)


def test_parse_bad_shape_raises():
    with pytest.raises(UpstreamError):
        ors.parse_routes({"features": [{"properties": {}}]})


def test_gross_weight_adds_tare_and_converts_to_tonnes():
    assert ors.gross_weight_tonnes(42_000) == 34.93
    assert ors.gross_weight_tonnes(0) == 15.88


def test_directions_request_shape(mock_http):
    seen = mock_http(respond("ors_directions_chicago_denver.json"))
    ors.directions([CHI, DEN], 42_000)
    req = seen[0]
    assert (
        str(req.url) == "https://api.heigit.org/openrouteservice/v2/directions/driving-hgv/geojson"
    )
    assert req.headers["Authorization"] == "test-key"
    body = json.loads(req.content)
    assert body["coordinates"] == [list(CHI), list(DEN)]
    assert body["instructions"] is True and body["units"] == "m"
    assert body["options"] == {
        "vehicle_type": "hgv",
        "profile_params": {"restrictions": {"weight": 34.93}},
    }
    assert "alternative_routes" not in body


def test_directions_alternatives_body(mock_http):
    seen = mock_http(respond("ors_directions_alternatives_chicago_joliet.json"))
    routes = ors.directions([CHI, (-88.0817, 41.525)], 42_000, alternatives=True)
    assert json.loads(seen[0].content)["alternative_routes"] == {
        "target_count": 3,
        "weight_factor": 1.6,
        "share_factor": 0.6,
    }
    assert len(routes) == 3


def test_alternatives_call_gets_20s_and_one_attempt(mock_http):
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    seen = mock_http(handler)
    with pytest.raises(UpstreamTimeout):
        ors.directions([CHI, (-88.0817, 41.525)], 42_000, alternatives=True)
    assert len(seen) == 1
    assert seen[0].extensions["timeout"]["read"] == ors.ALTERNATIVES_TIMEOUT_S == 20.0


def test_plain_directions_keep_default_timeout_and_retry(mock_http):
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    seen = mock_http(handler)
    with pytest.raises(UpstreamTimeout):
        ors.directions([CHI, DEN], 42_000)
    assert len(seen) == 2
    assert all(r.extensions["timeout"]["read"] != 20.0 for r in seen)


def test_directions_cached(mock_http):
    seen = mock_http(respond("ors_directions_chicago_denver.json"))
    ors.directions([CHI, DEN], 42_000)
    ors.directions([CHI, DEN], 42_000)
    assert len(seen) == 1


def test_alternatives_limit_maps_to_limit_exceeded(mock_http):
    mock_http(respond("ors_error_alternatives_limit.json", 400))
    with pytest.raises(ors.OrsLimitExceeded):
        ors.directions([CHI, DEN], 42_000, alternatives=True)


def test_unroutable_point_maps_to_route_not_found(mock_http):
    mock_http(respond("ors_error_unroutable.json", 404))
    with pytest.raises(RouteNotFound) as info:
        ors.directions([(-60.0, 35.0), CHI], 42_000)
    assert info.value.code == "route_not_found"


def test_other_ors_error_propagates(mock_http):
    mock_http(lambda r: httpx.Response(400, json={"error": {"code": 2003, "message": "bad"}}))
    with pytest.raises(UpstreamHTTPError):
        ors.directions([CHI, DEN], 42_000)


def test_missing_key_is_an_upstream_error(settings, mock_http):
    settings.ORS_API_KEY = ""
    seen = mock_http(respond("ors_directions_chicago_denver.json"))
    with pytest.raises(UpstreamError):
        ors.directions([CHI, DEN], 42_000)
    assert seen == []


# --- geocoding ------------------------------------------------------------------------------


def test_reverse_locality(mock_http):
    seen = mock_http(respond("ors_reverse_locality.json"))
    town = ors.reverse_locality(-93.6, 41.6)
    assert town == ors.Town("Des Moines", "Des Moines, IA, USA", -93.610372, 41.572501)
    req = seen[0]
    assert req.url.path == "/pelias/v1/reverse"
    q = parse_qs(req.url.query.decode())
    assert q["layers"] == ["locality"] and q["size"] == ["1"]
    assert req.headers["Authorization"] == "test-key"


def test_reverse_locality_none_when_empty(mock_http):
    mock_http(respond("ors_reverse_empty.json"))
    assert ors.reverse_locality(-60.0, 35.0) is None


def test_locality_reverse_is_empty_outside_town_boundaries():
    # Coarse reverse: a rural point near Wenatchee, WA finds no locality at all.
    assert load_fixture("ors_reverse_locality_empty_sparse.json")["features"] == []


def test_nearest_road_place_named_after_county(mock_http):
    seen = mock_http(respond("ors_reverse_street_county.json"))
    town = ors.nearest_road_place(-120.0, 47.48)
    assert town == ors.Town("Douglas County", "Douglas County, WA", -119.99147, 47.481179)
    q = parse_qs(seen[0].url.query.decode())
    assert q["layers"] == ["street"] and q["boundary.circle.radius"] == ["50"]


def test_nearest_road_place_prefers_locality(mock_http):
    mock_http(respond("ors_reverse_street_locality.json"))
    town = ors.nearest_road_place(-101.2, 42.3)
    assert town is not None and town.name == "Wells" and town.label == "Wells, NE"


def test_nearest_road_place_none_when_empty(mock_http):
    mock_http(respond("ors_reverse_empty.json"))
    assert ors.nearest_road_place(-60.0, 35.0) is None


def test_autocomplete(mock_http):
    seen = mock_http(respond("ors_autocomplete_chicago.json"))
    results = ors.autocomplete("  Chicago ")
    assert results[0] == ors.GeoResult("Chicago, IL, USA", 41.87897, -87.66063)
    assert len(results) == 10
    q = parse_qs(seen[0].url.query.decode())
    assert seen[0].url.path == "/pelias/v1/autocomplete"
    assert q["text"] == ["chicago"] and q["boundary.country"] == ["US,CA"]


def test_autocomplete_cached_case_insensitive(mock_http):
    seen = mock_http(respond("ors_autocomplete_chicago.json"))
    ors.autocomplete("Chicago")
    ors.autocomplete("chicago")
    assert len(seen) == 1
