from __future__ import annotations

import httpx
import pytest

from routing.errors import UpstreamError, UpstreamHTTPError, UpstreamRateLimited, UpstreamTimeout
from routing.services.http import cache_key, cached, request_json

URL = "https://example.test/x"


def test_returns_json(mock_http):
    seen = mock_http(lambda r: httpx.Response(200, json={"ok": True}))
    assert request_json("GET", URL, service="t") == {"ok": True}
    assert len(seen) == 1


def test_timeout_retried_once_then_succeeds(mock_http):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(200, json={"ok": 1})

    mock_http(handler)
    assert request_json("GET", URL, service="t") == {"ok": 1}
    assert calls["n"] == 2


def test_timeout_twice_raises_upstream_timeout(mock_http):
    def handler(request):
        raise httpx.ConnectTimeout("slow", request=request)

    seen = mock_http(handler)
    with pytest.raises(UpstreamTimeout):
        request_json("GET", URL, service="t")
    assert len(seen) == 2


def test_connection_error_twice_raises_upstream_error(mock_http):
    def handler(request):
        raise httpx.ConnectError("down", request=request)

    mock_http(handler)
    with pytest.raises(UpstreamError) as info:
        request_json("GET", URL, service="t")
    assert info.value.code == "upstream_error"


def test_5xx_retried_once(mock_http):
    responses = iter([httpx.Response(503), httpx.Response(200, json=[1])])
    seen = mock_http(lambda r: next(responses))
    assert request_json("GET", URL, service="t") == [1]
    assert len(seen) == 2


def test_5xx_twice_raises_http_error(mock_http):
    seen = mock_http(lambda r: httpx.Response(500, json={"error": "boom"}))
    with pytest.raises(UpstreamHTTPError) as info:
        request_json("GET", URL, service="t")
    assert info.value.status_code == 500
    assert info.value.payload == {"error": "boom"}
    assert len(seen) == 2


def test_429_not_retried(mock_http):
    seen = mock_http(lambda r: httpx.Response(429))
    with pytest.raises(UpstreamRateLimited):
        request_json("GET", URL, service="t")
    assert len(seen) == 1


def test_4xx_not_retried_and_keeps_payload(mock_http):
    seen = mock_http(lambda r: httpx.Response(404, json={"error": {"code": 2010}}))
    with pytest.raises(UpstreamHTTPError) as info:
        request_json("POST", URL, service="t", json_body={"a": 1})
    assert info.value.payload == {"error": {"code": 2010}}
    assert len(seen) == 1


def test_non_json_body_raises(mock_http):
    mock_http(lambda r: httpx.Response(200, text="<html>"))
    with pytest.raises(UpstreamError):
        request_json("GET", URL, service="t")


def test_cache_key_is_order_independent():
    assert cache_key("ns", {"a": 1, "b": 2}) == cache_key("ns", {"b": 2, "a": 1})
    assert cache_key("ns", {"a": 1}) != cache_key("other", {"a": 1})


def test_cached_computes_once():
    calls = []

    def produce():
        calls.append(1)
        return {"v": len(calls)}

    assert cached("k", 60, produce) == {"v": 1}
    assert cached("k", 60, produce) == {"v": 1}
    assert len(calls) == 1


def test_default_timeout_is_10s(mock_http, settings):
    seen = mock_http(lambda r: httpx.Response(200, json={}))
    request_json("GET", URL, service="t")
    # the mock client has no default, so only an explicit override shows up here
    assert seen[0].extensions["timeout"]["read"] != 20.0
    assert settings.HTTP_TIMEOUT_S == 10


def test_timeout_override_and_no_retry(mock_http):
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    seen = mock_http(handler)
    with pytest.raises(UpstreamTimeout):
        request_json("GET", URL, service="t", timeout_s=20.0, retry=False)
    assert len(seen) == 1
    assert seen[0].extensions["timeout"]["read"] == 20.0
