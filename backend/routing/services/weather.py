"""Open-Meteo hourly forecasts: batched multi-point fetch, cached, read at a checkpoint's ETA.

Units are pinned by the request (verified in tests/fixtures/open_meteo_*.json `hourly_units`):
wind mph, rain/showers/snowfall inch per hour (each value is the sum over the preceding hour),
temperature deg F, times GMT.

Matching a value to an ETA (docs/08-DECISIONS.md D-09):
- wind, gust, temperature are instantaneous: linear interpolation between the two hours around
  the ETA;
- rain, showers, snowfall and weather code describe the preceding hour: use the value at
  ceil(ETA), the hour the truck is driving through.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from django.conf import settings
from django.core.cache import cache

from routing.errors import UpstreamError
from routing.risk.rules import Weather

from .http import TTL_WEATHER_S, cache_key, request_json

LatLon = tuple[float, float]

HOURLY_VARS = (
    "wind_speed_10m",
    "wind_gusts_10m",
    "rain",
    "showers",
    "snowfall",
    "temperature_2m",
    "weather_code",
)
BATCH_SIZE = 50
FORECAST_HORIZON_DAYS = 15  # Open-Meteo rejects hours after today + 15 days with HTTP 400
_TIME_FORMAT = "%Y-%m-%dT%H:%M"
_WORKERS = 4

Values = tuple[float | None, ...]


def floor_hour(t: datetime) -> datetime:
    return t.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


def ceil_hour(t: datetime) -> datetime:
    floored = floor_hour(t)
    return floored if floored == t.astimezone(UTC) else floored + timedelta(hours=1)


def horizon_end(now: datetime) -> datetime:
    """Last hour Open-Meteo accepts for `end_hour`."""
    last_day = now.astimezone(UTC).date() + timedelta(days=FORECAST_HORIZON_DAYS)
    return datetime(last_day.year, last_day.month, last_day.day, 23, tzinfo=UTC)


def round_point(lat: float, lon: float, step: float = 0.1) -> LatLon:
    """Snap to a `step` degree grid (0.1 deg is about 7 mi) so nearby checkpoints share a fetch."""
    return (round(round(lat / step) * step, 4), round(round(lon / step) * step, 4))


def _lerp(a: float | None, b: float | None, t: float) -> float | None:
    if a is None or b is None:
        return None
    return a + (b - a) * t


@dataclass(frozen=True)
class HourlySeries:
    """One location's hourly values, starting at `start` (UTC, on the hour), one per hour."""

    start: datetime
    wind_mph: Values
    gust_mph: Values
    rain_in: Values
    showers_in: Values
    snow_in: Values
    temp_f: Values
    weather_code: Values

    def __len__(self) -> int:
        return len(self.wind_mph)

    def at(self, eta: datetime) -> Weather | None:
        """Weather at `eta`, or None when the ETA is outside the series (beyond the forecast)."""
        x = (eta - self.start).total_seconds() / 3600
        if x < 0:
            return None
        i0 = math.floor(x)
        frac = x - i0
        i1 = i0 if frac == 0 else i0 + 1
        if i1 >= len(self):
            return None
        return self._weather(i0, i1, frac)

    def hour(self, k: int) -> Weather | None:
        """Weather exactly at `start + k` hours."""
        if not 0 <= k < len(self):
            return None
        return self._weather(k, k, 0.0)

    def _weather(self, i0: int, i1: int, frac: float) -> Weather | None:
        wind = _lerp(self.wind_mph[i0], self.wind_mph[i1], frac)
        rain, showers, snow = self.rain_in[i1], self.showers_in[i1], self.snow_in[i1]
        if wind is None or rain is None or snow is None:
            return None
        gust = _lerp(self.gust_mph[i0], self.gust_mph[i1], frac)
        temp = _lerp(self.temp_f[i0], self.temp_f[i1], frac)
        code = self.weather_code[i1]
        return Weather(
            wind_mph=round(wind, 1),
            rain_in_hr=round(rain + (showers or 0.0), 3),
            snow_in_hr=round(snow, 3),
            gust_mph=round(gust, 1) if gust is not None else None,
            temp_f=round(temp, 1) if temp is not None else None,
            weather_code=int(code) if code is not None else None,
        )


def parse_series(item: dict[str, Any]) -> HourlySeries:
    """Build a series from one Open-Meteo location object."""
    try:
        hourly = item["hourly"]
        times = hourly["time"]
        start = datetime.strptime(times[0], _TIME_FORMAT).replace(tzinfo=UTC)
        columns = {name: tuple(hourly[name]) for name in HOURLY_VARS}
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise UpstreamError("Open-Meteo returned an unexpected forecast shape.") from exc
    if any(len(col) != len(times) for col in columns.values()):
        raise UpstreamError("Open-Meteo returned columns of different lengths.")
    return HourlySeries(
        start=start,
        wind_mph=columns["wind_speed_10m"],
        gust_mph=columns["wind_gusts_10m"],
        rain_in=columns["rain"],
        showers_in=columns["showers"],
        snow_in=columns["snowfall"],
        temp_f=columns["temperature_2m"],
        weather_code=columns["weather_code"],
    )


def _fetch_batch(points: Sequence[LatLon], start: datetime, end: datetime) -> list[HourlySeries]:
    params = {
        "latitude": ",".join(f"{lat:.4f}" for lat, _ in points),
        "longitude": ",".join(f"{lon:.4f}" for _, lon in points),
        "hourly": ",".join(HOURLY_VARS),
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "temperature_unit": "fahrenheit",
        "timezone": "GMT",
        "start_hour": start.strftime(_TIME_FORMAT),
        "end_hour": end.strftime(_TIME_FORMAT),
    }
    data = request_json("GET", settings.OPEN_METEO_BASE_URL, service="Open-Meteo", params=params)
    items = data if isinstance(data, list) else [data]  # one point returns an object, not a list
    if len(items) != len(points):
        raise UpstreamError("Open-Meteo returned a different number of locations than asked.")
    return [parse_series(item) for item in items]


def fetch_hourly(
    points: Sequence[LatLon],
    start: datetime,
    end: datetime,
    now: datetime | None = None,
) -> dict[LatLon, HourlySeries | None]:
    """Hourly series for each (lat, lon) from floor(start) to ceil(end), clamped to the horizon.

    A point maps to None when the whole window lies beyond the forecast horizon.
    """
    unique = list(dict.fromkeys((round(lat, 4), round(lon, 4)) for lat, lon in points))
    start_h = floor_hour(start)
    end_h = min(ceil_hour(end), horizon_end(now or datetime.now(UTC)))
    if end_h < start_h:
        return dict.fromkeys(unique)

    window = (start_h.strftime(_TIME_FORMAT), end_h.strftime(_TIME_FORMAT))
    result: dict[LatLon, HourlySeries | None] = {}
    misses: list[LatLon] = []
    for point in unique:
        hit = cache.get(cache_key("open-meteo", [point, window]))
        if hit is None:
            misses.append(point)
        else:
            result[point] = hit

    batches = [misses[i : i + BATCH_SIZE] for i in range(0, len(misses), BATCH_SIZE)]
    with ThreadPoolExecutor(max_workers=_WORKERS) as pool:
        fetched = list(pool.map(lambda batch: _fetch_batch(batch, start_h, end_h), batches))
    for batch, series_list in zip(batches, fetched, strict=True):
        for point, series in zip(batch, series_list, strict=True):
            cache.set(cache_key("open-meteo", [point, window]), series, TTL_WEATHER_S)
            result[point] = series
    return result
