"""Planner + HTTP endpoints with ORS and Open-Meteo faked at the service boundary."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from django.core.cache import cache

from routing import planner
from routing.errors import UpstreamRateLimited, UpstreamTimeout
from routing.geo.polyline import densify, haversine_mi
from routing.geo.sampling import Step
from routing.services import ors
from routing.services.alternatives import RouteOption, RouteSet
from routing.services.weather import HourlySeries, floor_hour
from routing.tests.conftest import load_fixture

ORIGIN, DEST = (-100.0, 40.0), (-90.0, 40.0)
DEPART = (datetime.now(UTC) + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)


def line(*points, duration_s: float) -> ors.OrsRoute:
    coords = tuple(densify(points, 1.0))
    miles = sum(haversine_mi(a, b) for a, b in zip(points, points[1:], strict=False))
    return ors.OrsRoute(
        coords, miles * 1609.344, duration_s, (Step(0, len(coords) - 1, duration_s),)
    )


FASTEST = line(ORIGIN, DEST, duration_s=30_000)  # straight along lat 40: windy
NORTH = line(ORIGIN, (-95.0, 41.5), DEST, duration_s=33_000)  # through calm air
SOUTH = line(ORIGIN, (-95.0, 38.5), DEST, duration_s=34_000)


def route_set() -> RouteSet:
    return RouteSet(
        options=(
            RouteOption("r0", "Fastest", FASTEST),
            RouteOption("r1", "Via North", NORTH),
            RouteOption("r2", "Via South", SOUTH),
        ),
        warnings=(),
    )


def constant(start: datetime, hours: int, wind: float) -> HourlySeries:
    n = hours
    return HourlySeries(
        start=start,
        wind_mph=(wind,) * n,
        gust_mph=(wind + 10,) * n,
        rain_in=(0.0,) * n,
        showers_in=(0.0,) * n,
        snow_in=(0.0,) * n,
        temp_f=(30.0,) * n,
        weather_code=(3,) * n,
    )


def windy(lat: float, lon: float) -> bool:
    return abs(lat - 40) < 0.3 and -97 <= lon <= -93


def fake_fetch(horizon_hours: int | None = None):
    """Wind 40 mph on the middle of the fastest route (lat 40, lon -97..-93), 10 mph elsewhere."""

    def fetch(points, start, end, now=None):
        base = floor_hour(start)
        hours = int((end - base).total_seconds() // 3600) + 2
        if horizon_hours is not None:
            hours = min(hours, horizon_hours)
        return {
            (round(lat, 4), round(lon, 4)): constant(base, hours, 40.0 if windy(lat, lon) else 10.0)
            for lat, lon in points
        }

    return fetch


@pytest.fixture
def fakes(monkeypatch):
    monkeypatch.setattr(planner, "get_three_routes", lambda o, d, load: route_set())
    monkeypatch.setattr(planner, "fetch_hourly", fake_fetch())


def body(**overrides):
    data = {
        "origin": {"label": "A", "lat": ORIGIN[1], "lon": ORIGIN[0]},
        "destination": {"label": "B", "lat": DEST[1], "lon": DEST[0]},
        "departure_at": DEPART.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "load_lb": 42_000,
        "interval_mi": 25,
    }
    data.update(overrides)
    return data


def post_plan(client, data):
    return client.post("/api/plan", data, content_type="application/json")


def error_of(resp):
    return resp.json()["error"]["code"]


# --- planner --------------------------------------------------------------------------------


def test_plan_avoids_windy_fastest_route(fakes):
    req = planner.PlanRequest(
        planner.Place("A", ORIGIN[1], ORIGIN[0]),
        planner.Place("B", DEST[1], DEST[0]),
        DEPART,
        42_000,
        25,
    )
    result = planner.plan(req)
    assert result.status == "recommended"
    assert result.recommended_route_id == "r1"  # calm and faster than Via South
    assert [r.id for r in result.routes] == ["r1", "r2", "r0"]
    assert [r.rank for r in result.routes] == [1, 2, 3]
    fastest = result.routes[-1]
    # 40 mph wind with 42,000 lb load: the load rule raises HIGH to SEVERE
    assert fastest.summary.max_level.name == "SEVERE"
    middle = next(c for c in fastest.checkpoints if windy(c.lat, c.lon))
    assert middle.risk.load_rule == "wind_35_44_load_over_40k"
    assert fastest.checkpoints[0].risk.level.name == "LOW"
    assert result.reason == "Equal weather risk, fastest by 17 min."  # vs runner-up Via South


def test_light_load_keeps_wind_high(fakes):
    req = planner.PlanRequest(
        planner.Place("A", ORIGIN[1], ORIGIN[0]),
        planner.Place("B", DEST[1], DEST[0]),
        DEPART,
        10_000,
        50,
    )
    fastest = next(r for r in planner.plan(req).routes if r.id == "r0")
    assert fastest.summary.max_level.name == "HIGH"


def test_checkpoint_etas_follow_route_timing(fakes):
    req = planner.PlanRequest(
        planner.Place("A", ORIGIN[1], ORIGIN[0]),
        planner.Place("B", DEST[1], DEST[0]),
        DEPART,
        0,
        10,
    )
    fastest = next(r for r in planner.plan(req).routes if r.id == "r0")
    first, last = fastest.checkpoints[0], fastest.checkpoints[-1]
    assert first.eta == DEPART and first.mile == 0
    assert last.eta == DEPART + timedelta(seconds=30_000)
    assert fastest.arrival_at == last.eta
    assert all(
        b.mile - a.mile <= 10.0001
        for a, b in zip(fastest.checkpoints, fastest.checkpoints[1:], strict=False)
    )


def test_beyond_forecast_checkpoints_are_unknown(monkeypatch):
    monkeypatch.setattr(planner, "get_three_routes", lambda o, d, load: route_set())
    monkeypatch.setattr(planner, "fetch_hourly", fake_fetch(horizon_hours=3))
    req = planner.PlanRequest(
        planner.Place("A", ORIGIN[1], ORIGIN[0]),
        planner.Place("B", DEST[1], DEST[0]),
        DEPART,
        0,
        25,
    )
    route = planner.plan(req).routes[0]
    last = route.checkpoints[-1]
    assert last.risk.level is None and last.risk.reasons == ("beyond_forecast",)
    assert route.summary.miles_by_level["UNKNOWN"] > 0


# --- API: plan ------------------------------------------------------------------------------


def test_plan_endpoint_shape(client, fakes):
    resp = post_plan(client, body())
    assert resp.status_code == 200
    data = resp.json()
    assert data["plan_id"].startswith("pl_")
    assert data["status"] == "recommended"
    assert data["recommended_route_id"] == data["routes"][0]["id"]
    assert data["inputs"]["interval_mi"] == 25
    route = data["routes"][0]
    assert set(route) == {
        "id", "label", "rank", "recommended", "geometry", "distance_mi", "duration_s",
        "arrival_at", "summary", "segments", "checkpoints",
    }  # fmt: skip
    assert route["recommended"] is True and route["rank"] == 1
    assert route["geometry"]["type"] == "LineString"
    assert set(route["summary"]["miles_by_level"]) == {
        "LOW", "MODERATE", "HIGH", "SEVERE", "NO_TRAVEL", "UNKNOWN",
    }  # fmt: skip
    cp = route["checkpoints"][0]
    assert set(cp) == {
        "idx", "mile", "lat", "lon", "eta", "weather", "factor_levels", "level", "load_rule",
        "reasons",
    }  # fmt: skip
    assert set(cp["weather"]) == {
        "wind_mph", "gust_mph", "rain_in_hr", "snow_in_hr", "temp_f", "weather_code",
    }  # fmt: skip
    assert cp["eta"].endswith("Z")
    seg = route["segments"][0]
    assert {k: seg[k] for k in ("from_mile", "to_mile", "level")} == {
        "from_mile": 0,
        "to_mile": 25,
        "level": "LOW",
    }
    assert seg["geometry"]["type"] == "LineString"
    assert seg["geometry"]["coordinates"][0] == route["geometry"]["coordinates"][0]
    for a, b in zip(route["segments"], route["segments"][1:], strict=False):
        assert a["geometry"]["coordinates"][-1] == b["geometry"]["coordinates"][0]
    last_end = route["segments"][-1]["geometry"]["coordinates"][-1]
    assert last_end == pytest.approx(route["geometry"]["coordinates"][-1], abs=1e-4)  # 0.001 mi


@pytest.mark.parametrize(
    ("overrides", "code", "fragment"),
    [
        ({"origin": {"lat": 91, "lon": 0}}, "validation_error", "origin.lat"),
        ({"load_lb": 80_001}, "validation_error", "load_lb"),
        ({"load_lb": -1}, "validation_error", "load_lb"),
        ({"interval_mi": 30}, "validation_error", "interval_mi"),
        ({"destination": {"lat": 40.0, "lon": -100.0}}, "validation_error", "same point"),
        ({"departure_at": "2020-01-01T00:00:00Z"}, "departure_in_past", "past"),
        ({"departure_at": "2099-01-01T00:00:00Z"}, "validation_error", "7 days"),
        ({"departure_at": "not a date"}, "validation_error", "departure_at"),
    ],
)
def test_plan_validation(client, fakes, overrides, code, fragment):
    resp = post_plan(client, body(**overrides))
    assert resp.status_code == 400
    assert error_of(resp) == code
    assert fragment in resp.json()["error"]["message"]


def test_plan_default_interval(client, fakes):
    data = body()
    del data["interval_mi"]
    assert post_plan(client, data).json()["inputs"]["interval_mi"] == 25


def test_departure_up_to_one_hour_late_is_allowed(client, fakes):
    late = (datetime.now(UTC) - timedelta(minutes=50)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert post_plan(client, body(departure_at=late)).status_code == 200


def test_malformed_json(client):
    resp = client.post("/api/plan", "{nope", content_type="application/json")
    assert resp.status_code == 400 and error_of(resp) == "validation_error"


@pytest.mark.parametrize(
    ("exc", "status", "code"),
    [
        (UpstreamTimeout(), 504, "upstream_timeout"),
        (UpstreamRateLimited(), 429, "upstream_rate_limited"),
        (ors.RouteNotFound(), 404, "route_not_found"),
    ],
)
def test_upstream_errors_use_envelope(client, monkeypatch, exc, status, code):
    def boom(*args):
        raise exc

    monkeypatch.setattr(planner, "get_three_routes", boom)
    resp = post_plan(client, body())
    assert resp.status_code == status
    assert resp.json() == {"error": {"code": code, "message": exc.message}}


def test_unexpected_error_uses_envelope(client, monkeypatch):
    def boom(*args):
        raise RuntimeError("bug")

    monkeypatch.setattr(planner, "get_three_routes", boom)
    resp = post_plan(client, body())
    assert resp.status_code == 500 and error_of(resp) == "internal_error"


# --- API: heatmap ---------------------------------------------------------------------------


def test_heatmap_after_plan(client, fakes):
    plan_id = post_plan(client, body()).json()["plan_id"]
    resp = client.get(f"/api/heatmap?plan_id={plan_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["plan_id"] == plan_id
    assert data["hours"] == 49
    assert data["base_time"] == DEPART.strftime("%Y-%m-%dT%H:%M:%SZ")
    features = data["features"]["features"]
    assert 0 < len(features) <= 400
    props = features[0]["properties"]
    assert list(props) == [f"h{k}" for k in range(49)]
    windy_pts = [f for f in features if windy(*reversed(f["geometry"]["coordinates"]))]
    assert windy_pts and all(f["properties"]["h0"] >= 3.0 for f in windy_pts)  # 40 mph + 42k lb


def test_heatmap_expired_plan(client):
    resp = client.get("/api/heatmap?plan_id=pl_missing")
    assert resp.status_code == 410 and error_of(resp) == "plan_expired"


def test_heatmap_expires_with_cache(client, fakes):
    plan_id = post_plan(client, body()).json()["plan_id"]
    cache.clear()
    assert client.get(f"/api/heatmap?plan_id={plan_id}").status_code == 410


def test_heatmap_requires_plan_id(client):
    resp = client.get("/api/heatmap")
    assert resp.status_code == 400 and error_of(resp) == "validation_error"


# --- API: geocode + health ------------------------------------------------------------------


def test_geocode(client, settings, mock_http):
    settings.ORS_API_KEY = "test-key"
    mock_http(lambda r: httpx.Response(200, json=load_fixture("ors_autocomplete_chicago.json")))
    resp = client.get("/api/geocode?q=Chicago")
    assert resp.status_code == 200
    assert resp.json()["results"][0] == {
        "label": "Chicago, IL, USA",
        "lat": 41.87897,
        "lon": -87.66063,
    }


def test_geocode_short_query(client):
    resp = client.get("/api/geocode?q=a")
    assert resp.status_code == 400 and error_of(resp) == "validation_error"


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200 and resp.json() == {"status": "ok"}
