"""Request validation (DRF) and conversion to the planner's domain objects."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from rest_framework import serializers

from routing.errors import DepartureInPast, ValidationFailed
from routing.geo.polyline import Coord, haversine_mi
from routing.geo.sampling import ALLOWED_INTERVALS_MI
from routing.planner import (
    CheckpointResult,
    HeatmapResult,
    Place,
    PlanRequest,
    PlanResult,
    RouteResult,
)
from routing.risk.rules import Weather

MAX_LOAD_LB = 80_000
PAST_GRACE = timedelta(hours=1)
MAX_AHEAD = timedelta(days=7)
SAME_POINT_MI = 0.1
MIN_QUERY_LEN = 2


class PlaceSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)


class PlanRequestSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    departure_at = serializers.DateTimeField()
    load_lb = serializers.FloatField(min_value=0, max_value=MAX_LOAD_LB)
    interval_mi = serializers.ChoiceField(choices=list(ALLOWED_INTERVALS_MI), default=25)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        o, d = attrs["origin"], attrs["destination"]
        if haversine_mi((o["lon"], o["lat"]), (d["lon"], d["lat"])) < SAME_POINT_MI:
            raise serializers.ValidationError("Origin and destination are the same point.")
        return attrs


def _first_error(detail: Any, path: str = "") -> str:
    if isinstance(detail, dict):
        key, value = next(iter(detail.items()))
        prefix = "" if key == "non_field_errors" else f"{path}{key}"
        return _first_error(value, f"{prefix}." if prefix else "")
    if isinstance(detail, list) and detail:
        return _first_error(detail[0], path)
    message = str(detail)
    return f"{path[:-1]}: {message}" if path else message


def validation_message(detail: Any) -> str:
    """Flatten DRF error detail to one readable line, e.g. 'origin.lat: Ensure ...'."""
    return _first_error(detail)


def parse_plan_request(data: Any, now: datetime | None = None) -> PlanRequest:
    serializer = PlanRequestSerializer(data=data)
    if not serializer.is_valid():
        raise ValidationFailed(validation_message(serializer.errors))
    v = serializer.validated_data
    departure = v["departure_at"].astimezone(UTC)
    now = now or datetime.now(UTC)
    if departure < now - PAST_GRACE:
        raise DepartureInPast("Departure time is more than 1 hour in the past.")
    if departure > now + MAX_AHEAD:
        raise ValidationFailed("departure_at: Departure must be within the next 7 days.")
    return PlanRequest(
        origin=Place(**v["origin"]),
        destination=Place(**v["destination"]),
        departure_at=departure,
        load_lb=v["load_lb"],
        interval_mi=int(v["interval_mi"]),
    )


def parse_geocode_query(params: Any) -> str:
    q = (params.get("q") or "").strip()
    if len(q) < MIN_QUERY_LEN:
        raise ValidationFailed(f"q: Enter at least {MIN_QUERY_LEN} characters.")
    return q[:200]


# --- response shaping -------------------------------------------------------------------------


def iso_z(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _place_json(p: Place) -> dict[str, Any]:
    return {"label": p.label, "lat": p.lat, "lon": p.lon}


def _weather_json(w: Weather | None) -> dict[str, Any] | None:
    if w is None:
        return None
    return {
        "wind_mph": w.wind_mph,
        "gust_mph": w.gust_mph,
        "rain_in_hr": w.rain_in_hr,
        "snow_in_hr": w.snow_in_hr,
        "temp_f": w.temp_f,
        "weather_code": w.weather_code,
    }


def _checkpoint_json(c: CheckpointResult) -> dict[str, Any]:
    risk = c.risk
    return {
        "idx": c.idx,
        "mile": round(c.mile, 2),
        "lat": round(c.lat, 5),
        "lon": round(c.lon, 5),
        "eta": iso_z(c.eta),
        "weather": _weather_json(c.weather),
        "factor_levels": (
            {k: v.name for k, v in risk.factor_levels.items()} if risk.factor_levels else None
        ),
        "level": risk.level.name if risk.level is not None else None,
        "load_rule": risk.load_rule,
        "reasons": list(risk.reasons),
    }


def _line_json(coords: Sequence[Coord]) -> dict[str, Any]:
    return {
        "type": "LineString",
        "coordinates": [[round(lon, 5), round(lat, 5)] for lon, lat in coords],
    }


def _route_json(r: RouteResult) -> dict[str, Any]:
    s = r.summary
    return {
        "id": r.id,
        "label": r.label,
        "rank": r.rank,
        "recommended": r.recommended,
        "geometry": _line_json(r.geometry),
        "distance_mi": round(r.distance_mi, 1),
        "duration_s": round(r.duration_s),
        "arrival_at": iso_z(r.arrival_at),
        "summary": {
            "miles_by_level": {k: round(v, 1) for k, v in s.miles_by_level.items()},
            "avg_risk": round(s.avg_risk, 2) if s.avg_risk is not None else None,
            "max_level": s.max_level.name if s.max_level is not None else None,
        },
        "segments": [
            {
                "from_mile": round(g.from_mile, 2),
                "to_mile": round(g.to_mile, 2),
                "level": g.label,
                "geometry": _line_json(coords),
            }
            for g, coords in zip(s.segments, r.segment_geometries, strict=True)
        ],
        "checkpoints": [_checkpoint_json(c) for c in r.checkpoints],
    }


def plan_to_json(result: PlanResult) -> dict[str, Any]:
    req = result.request
    return {
        "plan_id": result.plan_id,
        "generated_at": iso_z(result.generated_at),
        "inputs": {
            "origin": _place_json(req.origin),
            "destination": _place_json(req.destination),
            "departure_at": iso_z(req.departure_at),
            "load_lb": req.load_lb,
            "interval_mi": req.interval_mi,
        },
        "status": result.status,
        "recommended_route_id": result.recommended_route_id,
        "reason": result.reason,
        "warnings": list(result.warnings),
        "routes": [_route_json(r) for r in result.routes],
    }


def heatmap_to_json(result: HeatmapResult) -> dict[str, Any]:
    return {
        "plan_id": result.plan_id,
        "base_time": iso_z(result.base_time),
        "hours": result.hours,
        "grid_spacing_deg": result.grid_spacing_deg,
        "features": {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [lon, lat]},
                    "properties": {f"h{k}": round(v, 2) for k, v in enumerate(values)},
                }
                for (lon, lat), values in result.points
            ],
        },
    }
