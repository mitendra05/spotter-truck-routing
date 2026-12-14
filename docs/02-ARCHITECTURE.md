# 02 · Architecture

## System overview

```
 Browser (React + MapLibre)                 Django API (Railway)                 External
 ┌──────────────────────────┐   HTTPS   ┌──────────────────────────────┐
 │ TripForm ─► usePlan()    │──────────►│ POST /api/plan               │──► ORS directions (driving-hgv)
 │ MapView  ◄─ routes,      │◄──────────│   routes → sample → ETA      │──► ORS reverse geocode (via towns)
 │            checkpoints   │           │   → weather → risk → rank    │──► Open-Meteo hourly (batched)
 │ Heatmap  ─► useHeatmap() │──────────►│ GET  /api/heatmap?plan_id=   │──► Open-Meteo hourly (grid)
 │ Slider (0 to 48 h)       │◄──────────│ GET  /api/geocode?q=         │──► ORS autocomplete
 └──────────────────────────┘           │ Django cache (locmem)        │
                                        └──────────────────────────────┘
```

Two calls from the UI: `/api/plan` first (routes appear fast), then `/api/heatmap` in the background. The heatmap never blocks the route view.

## Backend layout

```
backend/
  config/                 settings.py, urls.py, wsgi.py
  routing/
    risk/                 PURE PYTHON, no I/O
      levels.py           RiskLevel enum (LOW=0 .. NO_TRAVEL=4)
      rules.py            classify_wind/rain/snow, apply_load_rules, classify_checkpoint
      aggregate.py        segment levels → miles_by_level, avg_risk
      recommend.py        rank_routes, build_reason
      intensity.py        continuous 0 to 4 score for heatmap
    geo/                  PURE PYTHON
      polyline.py         haversine, cumulative distance, point at distance, overlap ratio
      sampling.py         checkpoints every N mi + ETA interpolation from ORS steps
      grid.py             corridor grid for heatmap
    services/             ALL external I/O lives here
      http.py             shared httpx client, timeout 10 s, 1 retry
      ors.py              directions(), reverse_locality(), autocomplete()
      alternatives.py     get_three_routes(): native alternatives or via-town strategy
      weather.py          fetch_hourly(points, start, end) batched + cached
    planner.py            orchestrates one plan end to end
    serializers.py        request validation + response shaping
    views.py              PlanView, HeatmapView, GeocodeView, HealthView
    tests/                unit tests per module + fixtures/
```

## External APIs

### OpenRouteService (one free key: `ORS_API_KEY`)

- **Directions:** `POST https://api.openrouteservice.org/v2/directions/driving-hgv/geojson`
  - Body: `coordinates`, `instructions: true` (we need `segments[].steps[]` with `distance`, `duration`, `way_points` to interpolate ETAs), `units: "m"`.
  - `options.profile_params.restrictions.weight` = gross weight in **tonnes** (see D-05 in decisions).
- **Reverse geocode:** `GET /geocode/reverse?point.lat=&point.lon=&layers=locality&size=1`, used to snap via points to towns.
- **Autocomplete:** `GET /geocode/autocomplete?text=&boundary.country=US,CA`, proxied for the form.
- Free tier limits that shape the design: **alternative routes only work for routes under 100 km**, and there is a per-minute and per-day request quota. Budget per plan is ≤ 13 ORS calls.

### Open-Meteo (no key)

- `GET https://api.open-meteo.com/v1/forecast`
- Params: comma-separated `latitude` / `longitude` lists (batch ≤ 50 points per call), `hourly=wind_speed_10m,wind_gusts_10m,rain,showers,snowfall,temperature_2m,weather_code`, `wind_speed_unit=mph`, `precipitation_unit=inch`, `temperature_unit=fahrenheit`, `timezone=GMT`, `start_hour` / `end_hour` (ISO, UTC).
- **Verify in a fixture on day 1:** snowfall unit when `precipitation_unit=inch` (expected inches per hour).

## The 3-route strategy (`services/alternatives.py`)

Because ORS alternatives are capped at 100 km:

1. **Base route** R0: origin → destination.
2. If R0 ≤ 95 km: one call with `alternative_routes = {target_count: 3, weight_factor: 1.6, share_factor: 0.6}`. Done.
3. Otherwise, **via-town detours**:
   1. Offset `d = clamp(0.15 × straight-line miles, 20, 150)` mi.
   2. Candidate anchors, tried in order: at 50% of R0 offset +d and −d perpendicular to the origin→destination bearing, then 35% +d, 65% −d, then 50% ±1.8d.
   3. Snap each anchor to the nearest town (reverse geocode, `layers=locality`). Towns sit on the road network, which avoids "routable point not found" errors in empty terrain.
   4. Route origin → town → destination.
   5. **Accept** if overlap with every accepted route is ≤ 80% (share of candidate points within 1 km of the other route) **and** duration ≤ 1.6 × R0.
   6. Stop at 3 routes or after 6 candidates. If < 3, return what we have plus `warnings: ["fewer_routes_available"]`.
4. Candidates run in parallel (thread pool, 4 workers).

Each route gets a label: R0 is "Fastest". Detours are named "Via {town}".

## Checkpoint sampling + ETA (`geo/sampling.py`)

1. Convert ORS geometry to a list of `(lon, lat)` and cumulative miles (haversine).
2. Build a **cumulative time** array for each geometry vertex: for each ORS step, spread `step.duration` across its vertices `[way_points[0]..way_points[1]]` in proportion to distance. This keeps slow city streets slow and fast interstates fast, instead of using one average speed.
3. Emit checkpoints at mile 0, every `interval_mi` (10, 25 or 50), and at the destination.
4. `eta = departure_utc + interp(cum_time, at checkpoint mile)`.

## Weather at ETA (`services/weather.py`)

- Deduplicate checkpoints across all 3 routes by rounding to 0.1° (~7 mi). One batched fetch covers every route.
- Time window: `floor(departure)` to `ceil(max ETA) + 1 h`.
- **Wind** (instantaneous): linear interpolation between the two hours around the ETA.
- **Rain / snow** (Open-Meteo hourly sums cover the *preceding* hour): use the value at `ceil(ETA)`, the hour the truck is driving through. Rain = `rain + showers`.
- ETA beyond the forecast horizon: the checkpoint gets `level = null` and `reasons = ["beyond_forecast"]`. It is excluded from the averages and shown grey.

## Heatmap corridor (`geo/grid.py` + `HeatmapView`)

1. Bounding box of all 3 routes padded by 0.5°.
2. Grid spacing starts at 0.25°. Increase it until ≤ 400 points remain **within 40 mi of any route** (corridor mask on simplified lines).
3. One batched Open-Meteo fetch for hours `departure + 0 .. +48`.
4. Each point gets `h0..h48`: continuous risk intensity 0 to 4 (`risk/intensity.py`, load rules included).
5. Response is a GeoJSON FeatureCollection. The client loads it once; the slider only swaps the paint expression (see `05-FRONTEND.md`).

## Caching (Django locmem cache, Redis optional later)

| Key | TTL |
|---|---|
| ORS directions (hash of body) | 6 h |
| ORS reverse geocode (rounded point) | 24 h |
| Open-Meteo (rounded point + hour window) | 30 min |
| Plan result by `plan_id` (needed by `/api/heatmap`) | 1 h |

## Errors

All errors use `{ "error": { "code": "...", "message": "..." } }`. Codes: `validation_error`, `geocode_not_found`, `route_not_found`, `upstream_timeout`, `upstream_rate_limited`, `departure_in_past`, `plan_expired`.
