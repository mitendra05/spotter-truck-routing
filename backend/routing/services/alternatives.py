"""Three truck route options (docs/02-ARCHITECTURE.md, "The 3-route strategy"; D-08).

ORS alternative routes only work up to 100 km, so:
- base route R0 <= 95 km: one call with native `alternative_routes`;
- otherwise: via-town detours. Anchors are offset perpendicular to the origin->destination
  bearing, snapped to the town they sit in or else the nearest street (D-15), routed
  origin -> town -> destination, and accepted when overlap with every accepted route is <= 80%
  and duration <= 1.6 x R0.
"""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from routing.errors import RouteNotFound, UpstreamError, UpstreamTimeout
from routing.geo.polyline import (
    Coord,
    bearing_deg,
    cumulative_miles,
    destination_point,
    haversine_mi,
    overlap_ratio,
    point_at_mile,
)

from . import ors

log = logging.getLogger(__name__)

TARGET_ROUTES = 3
NATIVE_MAX_M = 95_000
MAX_OVERLAP = 0.80
MAX_DURATION_FACTOR = 1.6
MIN_OFFSET_MI, MAX_OFFSET_MI, OFFSET_SHARE = 20.0, 150.0, 0.15
# (fraction along R0, offset in multiples of d; sign = side of the bearing)
ANCHOR_PLAN = ((0.50, 1.0), (0.50, -1.0), (0.35, 1.0), (0.65, -1.0), (0.50, 1.8), (0.50, -1.8))
WORKERS = 4
WARN_FEWER_ROUTES = "fewer_routes_available"
FASTEST_LABEL = "Fastest"


@dataclass(frozen=True)
class RouteOption:
    id: str
    label: str
    route: ors.OrsRoute


@dataclass(frozen=True)
class RouteSet:
    options: tuple[RouteOption, ...]
    warnings: tuple[str, ...]


def detour_offset_mi(origin: Coord, destination: Coord) -> float:
    straight = haversine_mi(origin, destination)
    return min(max(OFFSET_SHARE * straight, MIN_OFFSET_MI), MAX_OFFSET_MI)


def anchor_points(base: ors.OrsRoute, origin: Coord, destination: Coord) -> list[Coord]:
    """Detour anchors in the order they are tried."""
    cum = cumulative_miles(base.coords)
    bearing = bearing_deg(origin, destination)
    d = detour_offset_mi(origin, destination)
    anchors = []
    for fraction, k in ANCHOR_PLAN:
        on_route = point_at_mile(base.coords, cum, fraction * cum[-1])
        side = bearing + 90 if k > 0 else bearing - 90
        anchors.append(destination_point(on_route, side, abs(k) * d))
    return anchors


def _finish(options: list[RouteOption]) -> RouteSet:
    warnings = (WARN_FEWER_ROUTES,) if len(options) < TARGET_ROUTES else ()
    return RouteSet(options=tuple(options), warnings=warnings)


def _native(origin: Coord, destination: Coord, load_lb: float) -> RouteSet | None:
    try:
        routes = ors.directions([origin, destination], load_lb, alternatives=True)
    except ors.OrsLimitExceeded:
        return None  # ORS measured the trip as too long; fall back to via-town detours
    except UpstreamTimeout:
        log.warning("native alternatives timed out; falling back to via-town detours")
        return None
    routes = sorted(routes, key=lambda r: r.duration_s)[:TARGET_ROUTES]
    options = [RouteOption("r0", FASTEST_LABEL, routes[0])]
    options += [RouteOption(f"r{i}", f"Alternative {i}", r) for i, r in enumerate(routes[1:], 1)]
    return _finish(options)


def _via_town(base: ors.OrsRoute, origin: Coord, destination: Coord, load_lb: float) -> RouteSet:
    accepted = [RouteOption("r0", FASTEST_LABEL, base)]

    def candidate(anchor: Coord) -> tuple[ors.Town, ors.OrsRoute] | None:
        town = ors.reverse_locality(*anchor) or ors.nearest_road_place(*anchor)
        if town is None:
            return None
        route = ors.directions([origin, (town.lon, town.lat), destination], load_lb)[0]
        return town, route

    seen_towns: set[str] = set()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = [pool.submit(candidate, a) for a in anchor_points(base, origin, destination)]
        for future in futures:
            if len(accepted) >= TARGET_ROUTES:
                break
            try:
                result = future.result()
            except (RouteNotFound, UpstreamError) as exc:
                log.info("detour candidate skipped: %s", exc)
                continue
            if result is None:
                continue
            town, route = result
            if town.label in seen_towns:
                continue
            seen_towns.add(town.label)
            if route.duration_s > MAX_DURATION_FACTOR * base.duration_s:
                continue
            if any(overlap_ratio(route.coords, o.route.coords) > MAX_OVERLAP for o in accepted):
                continue
            accepted.append(RouteOption(f"r{len(accepted)}", f"Via {town.name}", route))
        for future in futures:
            future.cancel()
    return _finish(accepted)


def get_three_routes(origin: Coord, destination: Coord, load_lb: float) -> RouteSet:
    base = ors.directions([origin, destination], load_lb)[0]
    if base.distance_m <= NATIVE_MAX_M:
        native = _native(origin, destination, load_lb)
        if native is not None:
            return native
    return _via_town(base, origin, destination, load_lb)
