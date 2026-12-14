"""API error types. Each one maps to the `{"error": {"code", "message"}}` envelope.

See docs/04-API-SPEC.md. Plain Python so services and the planner can raise them; the DRF
exception handler in views.py renders them.
"""

from __future__ import annotations

from typing import Any


class ApiError(Exception):
    code = "internal_error"
    status = 500
    default_message = "Something went wrong on our side."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class ValidationFailed(ApiError):
    code = "validation_error"
    status = 400
    default_message = "The request is not valid."


class DepartureInPast(ApiError):
    code = "departure_in_past"
    status = 400
    default_message = "Departure time is in the past."


class GeocodeNotFound(ApiError):
    code = "geocode_not_found"
    status = 404
    default_message = "No place found for that search."


class RouteNotFound(ApiError):
    code = "route_not_found"
    status = 404
    default_message = "No truck route found between these points."


class PlanExpired(ApiError):
    code = "plan_expired"
    status = 410
    default_message = "This plan has expired. Plan the route again."


class UpstreamError(ApiError):
    code = "upstream_error"
    status = 502
    default_message = "A routing or weather provider returned an error."


class UpstreamRateLimited(UpstreamError):
    code = "upstream_rate_limited"
    status = 429
    default_message = "The routing or weather provider is rate limiting us. Try again in a minute."


class UpstreamTimeout(UpstreamError):
    code = "upstream_timeout"
    status = 504
    default_message = "The routing or weather provider did not answer in time."


class UpstreamHTTPError(UpstreamError):
    """A 4xx/5xx from a provider. Services inspect `payload` to map it to a precise error."""

    def __init__(self, service: str, status_code: int, payload: Any) -> None:
        super().__init__(f"{service} returned HTTP {status_code}.")
        self.service = service
        self.status_code = status_code
        self.payload = payload
