# 04 · API spec

Base URL: `/api`. JSON uses snake_case. Times are ISO 8601 UTC (`Z`). Distances are in miles and durations in seconds.

## GET /api/health

`200 {"status": "ok"}`

## GET /api/geocode?q=Chicago

Proxies ORS autocomplete (US + CA). Debounced client-side at 250 ms, cached 24 h. `q` needs at least 2 characters (`validation_error`). No match returns `200 {"results": []}`, not an error (D-18).

```json
{
  "results": [
    { "label": "Chicago, IL, USA", "lat": 41.8781, "lon": -87.6298 }
  ]
}
```

## POST /api/plan

### Request

```json
{
  "origin":      { "label": "Chicago, IL, USA", "lat": 41.8781, "lon": -87.6298 },
  "destination": { "label": "Denver, CO, USA",  "lat": 39.7392, "lon": -104.9903 },
  "departure_at": "2026-12-15T03:30:00Z",
  "load_lb": 42000,
  "interval_mi": 25
}
```

Validation:

| Field | Rule |
|---|---|
| `origin`, `destination` | lat in [-90, 90], lon in [-180, 180], not the same point |
| `departure_at` | ≥ now − 1 h (earlier → `departure_in_past`), ≤ now + 7 days |
| `load_lb` | 0 to 80,000 |
| `interval_mi` | one of `10`, `25`, `50` (default 25) |

### Response 200

```json
{
  "plan_id": "pl_8f3a2c",
  "generated_at": "2026-12-14T10:30:00Z",
  "inputs": { "...echo of request..." : true },
  "status": "recommended",
  "recommended_route_id": "r1",
  "reason": "0 Severe miles vs 42 on Fastest.",
  "warnings": [],
  "routes": [
    {
      "id": "r0",
      "label": "Fastest",
      "rank": 2,
      "recommended": false,
      "geometry": { "type": "LineString", "coordinates": [[-87.62, 41.87], "..."] },
      "distance_mi": 1003.4,
      "duration_s": 55320,
      "arrival_at": "2026-12-15T18:52:00Z",
      "summary": {
        "miles_by_level": { "LOW": 780.1, "MODERATE": 140.0, "HIGH": 41.3, "SEVERE": 42.0, "NO_TRAVEL": 0, "UNKNOWN": 0 },
        "avg_risk": 0.41,
        "max_level": "SEVERE"
      },
      "segments": [
        {
          "from_mile": 0, "to_mile": 25, "level": "LOW",
          "geometry": { "type": "LineString", "coordinates": [[-87.62, 41.87], "..."] }
        }
      ],
      "checkpoints": [
        {
          "idx": 0,
          "mile": 0,
          "lat": 41.8781,
          "lon": -87.6298,
          "eta": "2026-12-15T03:30:00Z",
          "weather": {
            "wind_mph": 12.4, "gust_mph": 21.0,
            "rain_in_hr": 0.0, "snow_in_hr": 0.0,
            "temp_f": 28.1, "weather_code": 3
          },
          "factor_levels": { "wind": "LOW", "rain": "LOW", "snow": "LOW" },
          "level": "LOW",
          "load_rule": null,
          "reasons": []
        }
      ]
    }
  ]
}
```

Notes:

- `routes` is ordered **by rank** (recommended first).
- `segments` lets the map colour the route line by risk without client-side maths: each one carries its own simplified `geometry`, cut at the checkpoint miles (D-21).
- `geometry` is simplified server-side (Douglas-Peucker, ~50 m tolerance) to keep the payload under ~300 KB for a 1,000 mi trip.

## GET /api/heatmap?plan_id=pl_8f3a2c

```json
{
  "plan_id": "pl_8f3a2c",
  "base_time": "2026-12-15T03:00:00Z",
  "hours": 49,
  "grid_spacing_deg": 0.25,
  "features": {
    "type": "FeatureCollection",
    "features": [
      {
        "type": "Feature",
        "geometry": { "type": "Point", "coordinates": [-90.25, 41.5] },
        "properties": { "h0": 0.42, "h1": 0.45, "...": 0, "h48": 1.87 }
      }
    ]
  }
}
```

- `base_time` = departure rounded down to the hour. Slider hour `k` = `base_time + k h`.
- `410 plan_expired` if the plan fell out of the cache. The client then re-runs `/api/plan`.

## Errors

```json
{ "error": { "code": "route_not_found", "message": "No truck route found between these points." } }
```

| HTTP | code |
|---|---|
| 400 | `validation_error`, `departure_in_past` |
| 404 | `geocode_not_found`, `route_not_found` |
| 410 | `plan_expired` |
| 429 | `upstream_rate_limited` |
| 500 | `internal_error` |
| 502 | `upstream_error` |
| 504 | `upstream_timeout` |
