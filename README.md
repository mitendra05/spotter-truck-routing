# Weather-Aware Truck Routing

Picks the safest of three truck routes using the forecast weather **at the time the truck reaches each point on the road**, the load weight, and travel time. React + Django take-home for Spotter AI.

- **Live app:** https://spotter-truck-routing-pink.vercel.app
- **API:** https://spotter-truck-routing-production.up.railway.app/api/health
- **Walkthrough (Loom):** _link added on submission_

## What it does

1. Enter origin, destination, departure time, load (lb) and a checkpoint interval (10 / 25 / 50 mi).
2. The backend builds **3 truck routes** with OpenRouteService's `driving-hgv` profile (truck weight restriction included).
3. Each route is cut into checkpoints every N miles. Each checkpoint gets an **ETA** from the routing engine's per-step durations, so slow city streets stay slow and interstates stay fast.
4. Weather is read from Open-Meteo **for that ETA** at that place: wind interpolated between hours, rain and snow from the hour the truck is driving through.
5. Each checkpoint is scored with the brief's **risk table and load rules**. Each stretch between two checkpoints takes the worse of its two ends, which gives miles per risk level.
6. Routes are ranked: any No Travel miles last, then fewest Severe miles, fewest High miles, lowest average risk, shortest time. The winner gets a one-line reason, e.g. "0 Severe miles vs 42 on Fastest."
7. The map shows all three routes coloured by risk, checkpoints with ETA popups, route cards and a legend. A **corridor heatmap with a 0 to 48 h slider** shows how the weather moves over the trip.

## How it is built

```
Browser (React, MapLibre)                Django API (Railway)                    External
TripForm ──► POST /api/plan ───────────► routes ─► checkpoints + ETA ──────────► ORS directions (driving-hgv)
MapView  ◄── 3 ranked routes             ─► weather at ETA ─► risk ─► rank       Open-Meteo hourly (batched)
Slider   ──► GET /api/heatmap?plan_id ─► corridor grid ≤ 400 points × 49 h ───► Open-Meteo hourly
PlaceInput ► GET /api/geocode?q ───────► proxy (key stays on the server) ──────► ORS / Pelias autocomplete
```

- **Risk engine** (`backend/routing/risk/`): pure Python, no I/O. Thresholds, load rules, miles per level, ranking, reason text, heatmap intensity. Every boundary in the brief's table has a test.
- **Three routes**: ORS free alternatives only work under 100 km, so longer trips use **via-town detours**. Points offset to either side of the route are snapped to a town (or the nearest street), routed through, and kept only if they overlap the other routes ≤ 80% and take ≤ 1.6× the fastest time.
- **Heatmap**: loaded once per plan. The slider only swaps one GPU paint expression (no refetch, no data upload), measured at a steady 60 fps. The kernel size is calibrated to the grid so the colour shows the risk level at every zoom.
- **Services** (`backend/routing/services/`): the only code that calls out. 10 s timeouts, one retry, cached (routes 6 h, geocoding 24 h, weather 30 min, plans 1 h).

Full design: [`docs/02-ARCHITECTURE.md`](docs/02-ARCHITECTURE.md) · risk rules: [`docs/03-RISK-ENGINE.md`](docs/03-RISK-ENGINE.md) · API contract: [`docs/04-API-SPEC.md`](docs/04-API-SPEC.md) · frontend: [`docs/05-FRONTEND.md`](docs/05-FRONTEND.md).

## Decisions

The brief leaves several things open. Each choice and its reason is logged in [`docs/08-DECISIONS.md`](docs/08-DECISIONS.md). The ones that change results most:

| | Decision |
|---|---|
| D-01 | Shared range edges go to the higher level (rain 0.25 in/hr is High). Rain 1.00 / snow 3.0 are Severe, because No Travel is "> 1.00 / > 3.0". |
| D-02 | Wind is scored on **sustained** speed; gusts are shown, not scored. |
| D-03 | A stretch between two checkpoints takes the **worse** of its two ends. |
| D-04 | No Travel is its own key: any No Travel mile ranks a route below every route without one. |
| D-05 | Load = cargo. ORS gets gross weight (cargo + 35,000 lb tare) for road restrictions. |
| D-09 | Wind interpolated at the ETA; rain/snow from the hour ending after the ETA (Open-Meteo sums the preceding hour). |
| D-15 | Detour points snap to the nearest street when no town contains them (rural Washington had none). |
| D-22 | Heatmap radius and intensity calibrated to the grid so colours equal risk levels at any zoom. |
| D-26 | ORS's alternative-routes call needs 10–12 s, so it alone gets 20 s (no retry), falling back to detours. |

## Run it locally

Needs Python 3.12+, Node 22+, and a free OpenRouteService key from [account.heigit.org](https://account.heigit.org).

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then set ORS_API_KEY=... in .env
python manage.py runserver 8000
```

```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173, proxies /api to Django on :8000
```

Tests and checks:

```bash
cd backend && pytest && ruff check . && ruff format --check .   # 181 tests
cd frontend && npm test && npm run typecheck && npm run build    # 9 tests
```

External APIs are mocked in tests with **recorded real responses** (`backend/routing/tests/fixtures/`), so the field names and units the code relies on are pinned (e.g. Open-Meteo `snowfall` in inches when `precipitation_unit=inch`).

## Deployment

Backend on Railway (gunicorn, 1 worker × 8 threads so the heatmap reaches the process that holds the plan), frontend on Vercel. Steps and environment variables: [`docs/06-DEPLOYMENT.md`](docs/06-DEPLOYMENT.md).

## Limits and next steps

- **No hours-of-service breaks** in the ETA (FMCSA 30 min / 10 h rest). The next thing to add, along with a "best departure time" suggestion when every route hits No Travel.
- Plans live in an in-process cache, so the API runs one worker. Redis would allow more.
- OpenRouteService's free tier has a daily quota; a plan uses at most 7 routing and 12 geocoding calls.
- Heatmap colours fade at the corridor edge (about one grid cell).
- Forecasts reach about 15 days ahead; departures are limited to the next 7 days, and any checkpoint past the forecast shows grey ("No forecast").

## Repo layout

```
backend/   Django + DRF API: routing/risk (pure rules), routing/geo, routing/services (ORS, Open-Meteo), planner, views
frontend/  React + Vite + TypeScript: api/, hooks/, components/, map/ (MapLibre layers), state/ (Zustand)
docs/      brief, plan, architecture, risk engine, API spec, frontend, deployment, Loom script, decisions
```
