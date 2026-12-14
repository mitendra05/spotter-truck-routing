"""OpenRouteService (HeiGIT): truck directions, reverse geocode to a town, autocomplete.

Hosts and paths follow the 2026 move from api.openrouteservice.org to api.heigit.org
(docs/08-DECISIONS.md D-14). Response field names are pinned by tests/fixtures/ors_*.json:
directions  features[].geometry.coordinates [lon, lat], properties.summary.{distance, duration},
            properties.segments[].steps[].{duration, way_points}; errors {"error": {code, message}}
pelias      features[].geometry.coordinates [lon, lat], features[].properties.{name, label}
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from django.conf import settings

from routing.errors import RouteNotFound, UpstreamError, UpstreamHTTPError
from routing.geo.polyline import METERS_PER_MILE, Coord
from routing.geo.sampling import Step

from .http import TTL_DIRECTIONS_S, TTL_GEOCODE_S, cache_key, cached, request_json

DIRECTIONS_PATH = "/openrouteservice/v2/directions/driving-hgv/geojson"
REVERSE_PATH = "/pelias/v1/reverse"
AUTOCOMPLETE_PATH = "/pelias/v1/autocomplete"

TARE_LB = 35_000  # typical tractor-trailer empty weight (D-05)
KG_PER_LB = 0.45359237
ALTERNATIVE_ROUTES = {"target_count": 3, "weight_factor": 1.6, "share_factor": 0.6}
STREET_SEARCH_RADIUS_KM = 50
# ORS's alternative-routes algorithm for driving-hgv takes 10.3 to 11.5 s even on a 46 mi trip
# (measured 2026-12-14), past the 10 s default. One longer attempt, no retry (D-26).
ALTERNATIVES_TIMEOUT_S = 20.0

# ORS error codes: 2004 request exceeds server limits, 2009 no route, 2010 point not routable.
_ORS_LIMIT_EXCEEDED = 2004
_ORS_NOT_FOUND = frozenset({2009, 2010})


class OrsLimitExceeded(RouteNotFound):
    """ORS refused the request size, e.g. alternative routes on a route over 100 km."""


@dataclass(frozen=True)
class OrsRoute:
    coords: tuple[Coord, ...]
    distance_m: float
    duration_s: float
    steps: tuple[Step, ...]

    @property
    def distance_mi(self) -> float:
        return self.distance_m / METERS_PER_MILE


@dataclass(frozen=True)
class Town:
    name: str
    label: str
    lon: float
    lat: float


@dataclass(frozen=True)
class GeoResult:
    label: str
    lat: float
    lon: float


def gross_weight_tonnes(load_lb: float) -> float:
    """Cargo + tare, in metric tonnes, for ORS weight restrictions (D-05)."""
    return round((load_lb + TARE_LB) * KG_PER_LB / 1000, 2)


def _headers() -> dict[str, str]:
    if not settings.ORS_API_KEY:
        raise UpstreamError("ORS_API_KEY is not configured on the server.")
    return {"Authorization": settings.ORS_API_KEY}


def _ors_error(exc: UpstreamHTTPError) -> Exception:
    error = exc.payload.get("error") if isinstance(exc.payload, dict) else None
    code = error.get("code") if isinstance(error, dict) else None
    message = error.get("message") if isinstance(error, dict) else None
    if code == _ORS_LIMIT_EXCEEDED:
        return OrsLimitExceeded(message)
    if code in _ORS_NOT_FOUND or exc.status_code == 404:
        return RouteNotFound()
    return exc


def parse_routes(payload: dict[str, Any]) -> list[OrsRoute]:
    try:
        routes = []
        for feature in payload["features"]:
            props = feature["properties"]
            coords = tuple((float(c[0]), float(c[1])) for c in feature["geometry"]["coordinates"])
            steps = tuple(
                Step(
                    start_idx=int(step["way_points"][0]),
                    end_idx=int(step["way_points"][1]),
                    duration_s=float(step["duration"]),
                )
                for segment in props["segments"]
                for step in segment["steps"]
            )
            summary = props["summary"]
            routes.append(
                OrsRoute(
                    coords=coords,
                    distance_m=float(summary.get("distance", 0.0)),
                    duration_s=float(summary.get("duration", 0.0)),
                    steps=steps,
                )
            )
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise UpstreamError("OpenRouteService returned an unexpected route shape.") from exc
    if not routes or any(len(r.coords) < 2 for r in routes):
        raise RouteNotFound()
    return routes


def directions(
    coordinates: Sequence[Coord], load_lb: float, alternatives: bool = False
) -> list[OrsRoute]:
    """Truck routes through `coordinates` ((lon, lat) in order). Several only with alternatives."""
    body: dict[str, Any] = {
        "coordinates": [[round(lon, 6), round(lat, 6)] for lon, lat in coordinates],
        "instructions": True,
        "units": "m",
        "options": {
            "vehicle_type": "hgv",
            "profile_params": {"restrictions": {"weight": gross_weight_tonnes(load_lb)}},
        },
    }
    if alternatives:
        body["alternative_routes"] = ALTERNATIVE_ROUTES

    def fetch() -> list[OrsRoute]:
        try:
            payload = request_json(
                "POST",
                settings.ORS_BASE_URL + DIRECTIONS_PATH,
                service="OpenRouteService",
                json_body=body,
                headers=_headers(),
                timeout_s=ALTERNATIVES_TIMEOUT_S if alternatives else None,
                retry=not alternatives,
            )
        except UpstreamHTTPError as exc:
            raise _ors_error(exc) from exc
        return parse_routes(payload)

    return cached(cache_key("ors-directions", body), TTL_DIRECTIONS_S, fetch)


def _pelias(path: str, params: dict[str, Any]) -> dict[str, Any]:
    payload = request_json(
        "GET",
        settings.ORS_BASE_URL + path,
        service="OpenRouteService geocoder",
        params=params,
        headers=_headers(),
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        raise UpstreamError("OpenRouteService geocoder returned an unexpected shape.")
    return payload


def reverse_locality(lon: float, lat: float) -> Town | None:
    """Nearest town (Pelias `locality` layer) to a point, or None if there is none nearby."""
    point = (round(lon, 2), round(lat, 2))

    def fetch() -> Town | None:
        payload = _pelias(
            REVERSE_PATH,
            {"point.lat": point[1], "point.lon": point[0], "layers": "locality", "size": 1},
        )
        for feature in payload["features"]:
            props = feature.get("properties", {})
            lon_, lat_ = feature["geometry"]["coordinates"][:2]
            name = props.get("name") or props.get("locality")
            if name:
                return Town(name=name, label=props.get("label", name), lon=lon_, lat=lat_)
        return None

    return cached(cache_key("ors-reverse", point), TTL_GEOCODE_S, fetch)


def nearest_road_place(lon: float, lat: float) -> Town | None:
    """Nearest street within 50 km, named after its town, else its county (D-15).

    A `locality`-only reverse is a "coarse" lookup that answers only when the point lies inside a
    town boundary, so it finds nothing for most rural anchors. A `street` reverse searches by
    distance and returns a point on the road network.
    """
    point = (round(lon, 2), round(lat, 2))

    def fetch() -> Town | None:
        payload = _pelias(
            REVERSE_PATH,
            {
                "point.lat": point[1],
                "point.lon": point[0],
                "layers": "street",
                "size": 1,
                "boundary.circle.radius": STREET_SEARCH_RADIUS_KM,
            },
        )
        for feature in payload["features"]:
            props = feature.get("properties", {})
            lon_, lat_ = feature["geometry"]["coordinates"][:2]
            name = props.get("locality") or props.get("localadmin") or props.get("county")
            if name:
                label = ", ".join(p for p in (name, props.get("region_a")) if p)
                return Town(name=name, label=label, lon=lon_, lat=lat_)
        return None

    return cached(cache_key("ors-reverse-street", point), TTL_GEOCODE_S, fetch)


def autocomplete(text: str) -> list[GeoResult]:
    """Place suggestions in the US and Canada."""
    query = " ".join(text.split()).lower()

    def fetch() -> list[GeoResult]:
        payload = _pelias(AUTOCOMPLETE_PATH, {"text": query, "boundary.country": "US,CA"})
        results = []
        for feature in payload["features"]:
            props = feature.get("properties", {})
            lon, lat = feature["geometry"]["coordinates"][:2]
            label = props.get("label") or props.get("name")
            if label:
                results.append(GeoResult(label=label, lat=round(lat, 6), lon=round(lon, 6)))
        return results

    return cached(cache_key("ors-autocomplete", query), TTL_GEOCODE_S, fetch)
