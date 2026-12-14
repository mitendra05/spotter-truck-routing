from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import parse_qs

import httpx
import pytest

from routing.errors import UpstreamError, UpstreamHTTPError
from routing.services.weather import (
    HOURLY_VARS,
    HourlySeries,
    ceil_hour,
    fetch_hourly,
    floor_hour,
    horizon_end,
    parse_series,
    round_point,
)
from routing.tests.conftest import load_fixture

NOW = datetime(2026, 12, 14, 10, 0, tzinfo=UTC)
T0 = datetime(2026, 12, 15, 3, 0, tzinfo=UTC)


def series(**overrides) -> HourlySeries:
    base = {
        "start": T0,
        "wind_mph": (10.0, 20.0, 30.0),
        "gust_mph": (15.0, 25.0, 35.0),
        "rain_in": (0.0, 0.1, 0.3),
        "showers_in": (0.0, 0.05, 0.0),
        "snow_in": (0.0, 0.2, 0.7),
        "temp_f": (30.0, 32.0, 34.0),
        "weather_code": (3, 61, 71),
    }
    base.update(overrides)
    return HourlySeries(**base)


def params(request: httpx.Request) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(request.url.query.decode()).items()}


# --- fixture facts the code relies on --------------------------------------------------------


def test_fixture_units_are_mph_inch_fahrenheit():
    for item in load_fixture("open_meteo_multi.json"):
        units = item["hourly_units"]
        assert units["wind_speed_10m"] == "mp/h"
        assert units["wind_gusts_10m"] == "mp/h"
        assert units["rain"] == "inch"
        assert units["showers"] == "inch"
        assert units["snowfall"] == "inch"  # verified: snowfall follows precipitation_unit
        assert units["temperature_2m"] == "°F"
        assert set(HOURLY_VARS) <= set(item["hourly"])


def test_fixture_multi_point_is_a_list_in_request_order():
    items = load_fixture("open_meteo_multi.json")
    assert isinstance(items, list) and len(items) == 3
    assert [round(i["latitude"]) for i in items] == [42, 40, 47]


def test_fixture_single_point_is_an_object():
    assert isinstance(load_fixture("open_meteo_single.json"), dict)


def test_fixture_out_of_range_is_an_error_object():
    body = load_fixture("open_meteo_out_of_range.json")
    assert body["error"] is True and "out of allowed range" in body["reason"]


# --- parsing --------------------------------------------------------------------------------


def test_parse_series_from_fixture():
    chicago = parse_series(load_fixture("open_meteo_multi.json")[0])
    assert chicago.start == T0
    assert len(chicago) == 6
    assert chicago.snow_in[2] == pytest.approx(0.11)


def test_parse_series_rejects_bad_shape():
    with pytest.raises(UpstreamError):
        parse_series({"hourly": {"time": []}})


# --- reading at an ETA ----------------------------------------------------------------------


def test_on_the_hour_uses_that_hour():
    w = series().at(datetime(2026, 12, 15, 4, 0, tzinfo=UTC))
    assert w.wind_mph == 20.0
    assert w.rain_in_hr == pytest.approx(0.15)  # rain + showers
    assert w.snow_in_hr == 0.2
    assert w.weather_code == 61


def test_wind_interpolates_precip_uses_ceil_hour():
    w = series().at(datetime(2026, 12, 15, 4, 15, tzinfo=UTC))
    assert w.wind_mph == 22.5
    assert w.gust_mph == 27.5
    assert w.temp_f == 32.5
    assert w.rain_in_hr == 0.3  # hour ending 05:00
    assert w.snow_in_hr == 0.7
    assert w.weather_code == 71


def test_eta_past_last_hour_is_none():
    assert series().at(datetime(2026, 12, 15, 5, 1, tzinfo=UTC)) is None
    assert series().at(datetime(2026, 12, 15, 5, 0, tzinfo=UTC)) is not None


def test_eta_before_start_is_none():
    assert series().at(datetime(2026, 12, 15, 2, 59, tzinfo=UTC)) is None


def test_null_wind_is_none():
    s = series(wind_mph=(10.0, None, 30.0))
    assert s.at(datetime(2026, 12, 15, 3, 30, tzinfo=UTC)) is None


def test_missing_gust_is_allowed():
    s = series(gust_mph=(None, None, None))
    assert s.at(T0).gust_mph is None


def test_hour_index():
    assert series().hour(2).wind_mph == 30.0
    assert series().hour(3) is None


# --- time helpers ---------------------------------------------------------------------------


def test_floor_and_ceil_hour():
    t = datetime(2026, 12, 15, 3, 30, tzinfo=UTC)
    assert floor_hour(t) == T0
    assert ceil_hour(t) == datetime(2026, 12, 15, 4, 0, tzinfo=UTC)
    assert ceil_hour(T0) == T0


def test_horizon_end_is_today_plus_15_days_2300():
    assert horizon_end(NOW) == datetime(2026, 12, 29, 23, 0, tzinfo=UTC)


def test_round_point():
    assert round_point(41.8781, -87.6298) == (41.9, -87.6)
    assert round_point(41.84, -87.66) == (41.8, -87.7)


# --- fetching -------------------------------------------------------------------------------


def _om_handler(request: httpx.Request) -> httpx.Response:
    p = params(request)
    lats = p["latitude"].split(",")
    item = load_fixture("open_meteo_single.json")
    return httpx.Response(200, json=item if len(lats) == 1 else [item] * len(lats))


def test_fetch_sends_pinned_units_and_window(mock_http):
    seen = mock_http(_om_handler)
    out = fetch_hourly(
        [(41.88, -87.63)],
        datetime(2026, 12, 15, 3, 20, tzinfo=UTC),
        datetime(2026, 12, 15, 3, 50, tzinfo=UTC),
        now=NOW,
    )
    p = params(seen[0])
    assert p["wind_speed_unit"] == "mph"
    assert p["precipitation_unit"] == "inch"
    assert p["temperature_unit"] == "fahrenheit"
    assert p["timezone"] == "GMT"
    assert p["start_hour"] == "2026-12-15T03:00"
    assert p["end_hour"] == "2026-12-15T04:00"
    assert p["hourly"] == ",".join(HOURLY_VARS)
    assert out[(41.88, -87.63)].start == T0


def test_fetch_batches_by_50_and_dedupes(mock_http):
    seen = mock_http(_om_handler)
    points = [(40.0 + i * 0.1, -90.0) for i in range(60)] + [(40.0, -90.0)]
    out = fetch_hourly(points, T0, T0, now=NOW)
    assert len(out) == 60
    sizes = sorted(len(params(r)["latitude"].split(",")) for r in seen)
    assert sizes == [10, 50]


def test_fetch_uses_cache(mock_http):
    seen = mock_http(_om_handler)
    fetch_hourly([(41.88, -87.63)], T0, T0, now=NOW)
    fetch_hourly([(41.88, -87.63)], T0, T0, now=NOW)
    assert len(seen) == 1


def test_fetch_clamps_end_to_horizon(mock_http):
    seen = mock_http(_om_handler)
    fetch_hourly(
        [(41.88, -87.63)],
        datetime(2026, 12, 29, 20, tzinfo=UTC),
        datetime(2026, 12, 31, 5, tzinfo=UTC),
        now=NOW,
    )
    assert params(seen[0])["end_hour"] == "2026-12-29T23:00"


def test_fetch_window_fully_beyond_horizon_makes_no_call(mock_http):
    seen = mock_http(_om_handler)
    out = fetch_hourly(
        [(41.88, -87.63)],
        datetime(2027, 1, 2, tzinfo=UTC),
        datetime(2027, 1, 3, tzinfo=UTC),
        now=NOW,
    )
    assert out == {(41.88, -87.63): None}
    assert seen == []


def test_fetch_count_mismatch_raises(mock_http):
    mock_http(lambda r: httpx.Response(200, json=[load_fixture("open_meteo_single.json")]))
    with pytest.raises(UpstreamError):
        fetch_hourly([(41.0, -87.0), (42.0, -88.0)], T0, T0, now=NOW)


def test_fetch_400_propagates(mock_http):
    mock_http(lambda r: httpx.Response(400, json=load_fixture("open_meteo_out_of_range.json")))
    with pytest.raises(UpstreamHTTPError):
        fetch_hourly([(41.0, -87.0)], T0, T0, now=NOW)
