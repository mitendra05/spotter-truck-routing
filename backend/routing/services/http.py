"""The one way out to the network: shared httpx client, 10 s timeout, one retry, cache helpers."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from collections.abc import Callable
from typing import Any

import httpx
from django.conf import settings
from django.core.cache import cache

from routing.errors import UpstreamError, UpstreamHTTPError, UpstreamRateLimited, UpstreamTimeout

log = logging.getLogger(__name__)

TTL_DIRECTIONS_S = 6 * 3600
TTL_GEOCODE_S = 24 * 3600
TTL_WEATHER_S = 30 * 60
TTL_PLAN_S = 3600

_ATTEMPTS = 2  # first try + one retry
_RETRY_STATUSES = frozenset({500, 502, 503, 504})
_MISSING = object()

_client: httpx.Client | None = None
_client_lock = threading.Lock()


def get_client() -> httpx.Client:
    global _client
    with _client_lock:
        if _client is None:
            _client = httpx.Client(
                timeout=settings.HTTP_TIMEOUT_S,
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            )
        return _client


def _payload(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except ValueError:
        return resp.text[:500]


def request_json(
    method: str,
    url: str,
    *,
    service: str,
    params: dict[str, Any] | None = None,
    json_body: Any = None,
    headers: dict[str, str] | None = None,
    timeout_s: float | None = None,
    retry: bool = True,
) -> Any:
    """Send one request and return the decoded JSON body.

    Timeouts, connection errors and 5xx are retried once. A 429 is never retried (it would only
    burn quota). Any other 4xx raises `UpstreamHTTPError` for the caller to map.

    `timeout_s` and `retry=False` exist only for the documented exception in CLAUDE.md rule 5
    (ORS native alternatives, D-26); every other call uses the 10 s default with one retry.
    """
    client = get_client()
    attempts = _ATTEMPTS if retry else 1
    timeout = httpx.Timeout(timeout_s) if timeout_s is not None else httpx.USE_CLIENT_DEFAULT
    for attempt in range(1, attempts + 1):
        last = attempt == attempts
        try:
            resp = client.request(
                method, url, params=params, json=json_body, headers=headers, timeout=timeout
            )
        except httpx.TimeoutException as exc:
            log.warning("%s timeout (attempt %d): %s", service, attempt, exc)
            if last:
                raise UpstreamTimeout() from exc
            continue
        except httpx.TransportError as exc:
            log.warning("%s transport error (attempt %d): %s", service, attempt, exc)
            if last:
                raise UpstreamError(f"Could not reach {service}.") from exc
            continue

        if resp.status_code == 429:
            raise UpstreamRateLimited()
        if resp.status_code in _RETRY_STATUSES and not last:
            log.warning("%s HTTP %d (attempt %d), retrying", service, resp.status_code, attempt)
            continue
        if resp.status_code >= 400:
            raise UpstreamHTTPError(service, resp.status_code, _payload(resp))
        try:
            return resp.json()
        except ValueError as exc:
            raise UpstreamError(f"{service} returned a body that is not JSON.") from exc
    raise AssertionError("unreachable")


def cache_key(namespace: str, payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return f"{namespace}:{hashlib.sha256(raw.encode()).hexdigest()[:40]}"


def cached[T](key: str, ttl_s: int, produce: Callable[[], T]) -> T:
    """Return the cached value for `key`, or compute it, store it and return it."""
    hit = cache.get(key, _MISSING)
    if hit is not _MISSING:
        return hit
    value = produce()
    cache.set(key, value, ttl_s)
    return value
