"""HTTP boundary: validate, call the planner or a service, shape JSON, render errors."""

from __future__ import annotations

import logging
from typing import Any

from rest_framework.exceptions import APIException, ParseError, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from routing import planner
from routing.errors import ApiError, ValidationFailed
from routing.serializers import (
    heatmap_to_json,
    parse_geocode_query,
    parse_plan_request,
    plan_to_json,
    validation_message,
)
from routing.services import ors

log = logging.getLogger(__name__)


def _envelope(code: str, message: str, status: int) -> Response:
    return Response({"error": {"code": code, "message": message}}, status=status)


def exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    """Every error leaves as `{"error": {"code", "message"}}` (docs/04-API-SPEC.md)."""
    if isinstance(exc, ApiError):
        if exc.status >= 500:
            log.warning("%s: %s", exc.code, exc)
        return _envelope(exc.code, exc.message, exc.status)
    if isinstance(exc, ValidationError):
        return _envelope(ValidationFailed.code, validation_message(exc.detail), 400)
    if isinstance(exc, ParseError):
        return _envelope(ValidationFailed.code, str(exc.detail), 400)
    if isinstance(exc, APIException):
        return _envelope(str(exc.default_code), str(exc.detail), exc.status_code)
    log.exception("unhandled error", exc_info=exc)
    return _envelope(ApiError.code, ApiError.default_message, ApiError.status)


class HealthView(APIView):
    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class GeocodeView(APIView):
    def get(self, request: Request) -> Response:
        query = parse_geocode_query(request.query_params)
        results = ors.autocomplete(query)
        return Response(
            {"results": [{"label": r.label, "lat": r.lat, "lon": r.lon} for r in results]}
        )


class PlanView(APIView):
    def post(self, request: Request) -> Response:
        plan_request = parse_plan_request(request.data)
        return Response(plan_to_json(planner.plan(plan_request)))


class HeatmapView(APIView):
    def get(self, request: Request) -> Response:
        plan_id = (request.query_params.get("plan_id") or "").strip()
        if not plan_id:
            raise ValidationFailed("plan_id: This parameter is required.")
        return Response(heatmap_to_json(planner.heatmap(plan_id)))
