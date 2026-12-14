"""One plan end to end: routes -> checkpoints + ETA -> weather at ETA -> risk -> ranking.

Also builds the heatmap for a stored plan. All I/O goes through routing/services.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from django.core.cache import cache

from routing.errors import PlanExpired
from routing.geo.grid import corridor_grid
from routing.geo.polyline import Coord, cumulative_miles, simplify, slice_by_miles
from routing.geo.sampling import sample_checkpoints, vertex_times
from routing.risk.aggregate import RouteRiskSummary, summarize
from routing.risk.intensity import intensity
from routing.risk.recommend import RouteCandidate, rank_routes
from routing.risk.rules import CheckpointRisk, Weather, classify_checkpoint
from routing.services.alternatives import RouteOption, get_three_routes
from routing.services.http import TTL_PLAN_S, TTL_WEATHER_S
from routing.services.weather import fetch_hourly, floor_hour, round_point

HEATMAP_HOURS = 49  # hour 0 .. hour 48
GEOMETRY_TOLERANCE_DEG = 0.0005  # about 50 m
_PLAN_KEY = "plan:{}"
_HEATMAP_KEY = "heatmap:{}"


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float

    @property
    def coord(self) -> Coord:
        return (self.lon, self.lat)


@dataclass(frozen=True)
class PlanRequest:
    origin: Place
    destination: Place
    departure_at: datetime
    load_lb: float
    interval_mi: int


@dataclass(frozen=True)
class CheckpointResult:
    idx: int
    mile: float
    lat: float
    lon: float
    eta: datetime
    weather: Weather | None
    risk: CheckpointRisk


@dataclass(frozen=True)
class RouteResult:
    id: str
    label: str
    rank: int
    recommended: bool
    geometry: tuple[Coord, ...]
    segment_geometries: tuple[tuple[Coord, ...], ...]  # aligned with summary.segments
    distance_mi: float
    duration_s: float
    arrival_at: datetime
    summary: RouteRiskSummary
    checkpoints: tuple[CheckpointResult, ...]


@dataclass(frozen=True)
class PlanResult:
    plan_id: str
    generated_at: datetime
    request: PlanRequest
    status: str
    recommended_route_id: str
    reason: str
    warnings: tuple[str, ...]
    routes: tuple[RouteResult, ...]


@dataclass(frozen=True)
class HeatmapResult:
    plan_id: str
    base_time: datetime
    hours: int
    grid_spacing_deg: float
    points: tuple[tuple[Coord, tuple[float, ...]], ...]


@dataclass(frozen=True)
class _StoredPlan:
    """What /api/heatmap needs from a plan, kept in the cache for TTL_PLAN_S."""

    routes: tuple[tuple[Coord, ...], ...]
    departure_at: datetime
    load_lb: float


@dataclass(frozen=True)
class _Sampled:
    option: RouteOption
    cum_mi: tuple[float, ...]
    miles: tuple[float, ...]
    lonlat: tuple[Coord, ...]
    etas: tuple[datetime, ...]


def _sample(option: RouteOption, departure: datetime, interval_mi: int) -> _Sampled:
    coords = option.route.coords
    cum = cumulative_miles(coords)
    times = vertex_times(coords, option.route.steps)
    points = sample_checkpoints(coords, cum, times, interval_mi)
    return _Sampled(
        option=option,
        cum_mi=tuple(cum),
        miles=tuple(p.mile for p in points),
        lonlat=tuple((p.lon, p.lat) for p in points),
        etas=tuple(departure + timedelta(seconds=p.offset_s) for p in points),
    )


def new_plan_id() -> str:
    return f"pl_{secrets.token_hex(4)}"


def plan(request: PlanRequest, now: datetime | None = None) -> PlanResult:
    now = now or datetime.now(UTC)
    route_set = get_three_routes(request.origin.coord, request.destination.coord, request.load_lb)
    sampled = [_sample(opt, request.departure_at, request.interval_mi) for opt in route_set.options]

    # One batched weather fetch for every checkpoint of every route, deduplicated at 0.1 deg.
    keys = [[round_point(lat, lon) for lon, lat in s.lonlat] for s in sampled]
    last_eta = max(eta for s in sampled for eta in s.etas)
    series = fetch_hourly(
        [k for route_keys in keys for k in route_keys],
        request.departure_at,
        last_eta + timedelta(hours=1),
        now=now,
    )

    candidates: list[RouteCandidate] = []
    details: dict[str, tuple[_Sampled, tuple[CheckpointResult, ...]]] = {}
    for s, route_keys in zip(sampled, keys, strict=True):
        checkpoints = []
        for idx, (mile, (lon, lat), eta, key) in enumerate(
            zip(s.miles, s.lonlat, s.etas, route_keys, strict=True)
        ):
            hourly = series.get(key)
            weather = hourly.at(eta) if hourly is not None else None
            checkpoints.append(
                CheckpointResult(
                    idx=idx,
                    mile=mile,
                    lat=lat,
                    lon=lon,
                    eta=eta,
                    weather=weather,
                    risk=classify_checkpoint(weather, request.load_lb),
                )
            )
        summary = summarize(list(s.miles), [c.risk.level for c in checkpoints])
        candidates.append(
            RouteCandidate(
                id=s.option.id,
                label=s.option.label,
                duration_s=s.option.route.duration_s,
                summary=summary,
            )
        )
        details[s.option.id] = (s, tuple(checkpoints))

    ranking = rank_routes(candidates)
    routes = []
    for rank, cand in enumerate(ranking.ordered, start=1):
        s, checkpoints = details[cand.id]
        route = s.option.route
        routes.append(
            RouteResult(
                id=cand.id,
                label=cand.label,
                rank=rank,
                recommended=cand.id == ranking.recommended_id,
                geometry=tuple(simplify(route.coords, GEOMETRY_TOLERANCE_DEG)),
                segment_geometries=tuple(
                    tuple(
                        simplify(
                            slice_by_miles(route.coords, s.cum_mi, seg.from_mile, seg.to_mile),
                            GEOMETRY_TOLERANCE_DEG,
                        )
                    )
                    for seg in cand.summary.segments
                ),
                distance_mi=route.distance_mi,
                duration_s=route.duration_s,
                arrival_at=request.departure_at + timedelta(seconds=route.duration_s),
                summary=cand.summary,
                checkpoints=checkpoints,
            )
        )

    result = PlanResult(
        plan_id=new_plan_id(),
        generated_at=now,
        request=request,
        status=ranking.status,
        recommended_route_id=ranking.recommended_id,
        reason=ranking.reason,
        warnings=route_set.warnings,
        routes=tuple(routes),
    )
    stored = _StoredPlan(
        routes=tuple(r.geometry for r in routes),
        departure_at=request.departure_at,
        load_lb=request.load_lb,
    )
    cache.set(_PLAN_KEY.format(result.plan_id), stored, TTL_PLAN_S)
    return result


def heatmap(plan_id: str, now: datetime | None = None) -> HeatmapResult:
    stored: _StoredPlan | None = cache.get(_PLAN_KEY.format(plan_id))
    if stored is None:
        raise PlanExpired()
    hit: HeatmapResult | None = cache.get(_HEATMAP_KEY.format(plan_id))
    if hit is not None:
        return hit

    spacing, grid = corridor_grid(stored.routes)
    base = floor_hour(stored.departure_at)
    series = fetch_hourly(
        [(lat, lon) for lon, lat in grid],
        base,
        base + timedelta(hours=HEATMAP_HOURS - 1),
        now=now,
    )
    points = []
    for lon, lat in grid:
        hourly = series.get((round(lat, 4), round(lon, 4)))
        values = []
        for k in range(HEATMAP_HOURS):
            w = hourly.hour(k) if hourly is not None else None
            values.append(
                intensity(w.wind_mph, w.rain_in_hr, w.snow_in_hr, stored.load_lb) if w else 0.0
            )
        points.append(((lon, lat), tuple(values)))

    result = HeatmapResult(
        plan_id=plan_id,
        base_time=base,
        hours=HEATMAP_HOURS,
        grid_spacing_deg=spacing,
        points=tuple(points),
    )
    cache.set(_HEATMAP_KEY.format(plan_id), result, TTL_WEATHER_S)
    return result
