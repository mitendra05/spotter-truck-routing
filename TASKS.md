# TASKS

Tick in order. Do not start a phase until the previous one is ticked (exception: phase 3 may start once the `/api/plan` contract in `docs/04-API-SPEC.md` is frozen).

## Phase 0 · Docs
- [x] Folder + doc structure created
- [x] Mitendra signs off on `docs/08-DECISIONS.md`
- [x] ORS API key obtained

## Phase 1 · Risk engine (pure Python)
- [x] Django project `config` + app `routing`, ruff/pytest configured
- [x] `risk/levels.py`, `risk/rules.py`
- [x] `risk/aggregate.py`
- [x] `risk/recommend.py` incl. `build_reason`
- [x] `risk/intensity.py`
- [x] `geo/polyline.py`, `geo/sampling.py` (ETA interpolation)
- [x] All rows of the test matrix in `03-RISK-ENGINE.md` green (77 tests)

## Phase 2 · Services + API
- [x] `services/http.py` (timeouts, retry) + cache helpers
- [x] `services/ors.py` + fixture recorded from a real response
- [x] `services/alternatives.py` (native < 95 km, via-town otherwise) + tests
- [x] `services/weather.py` batched + fixture (verify snowfall unit: inch, per preceding hour)
- [x] `planner.py` orchestration
- [x] `POST /api/plan`, `GET /api/heatmap`, `GET /api/geocode`, `GET /api/health`
- [x] Error envelope + codes
- [x] Manual run: Chicago → Denver returns 3 ranked routes (also Seattle → Spokane, Dallas → Atlanta, Milwaukee → Chicago, Chicago → Joliet native)

## Phase 3 · Frontend core
- [x] Vite + TS + MapLibre + TanStack Query + Zustand scaffold
- [x] API client + mappers + types
- [x] TripForm with autocomplete, datetime, load, interval toggle
- [x] MapView: routes (risk-coloured segments), checkpoints, popups, fitBounds
- [x] RouteCards + RiskBar + RecommendationBanner + Legend
- [x] Loading + error states

## Phase 4 · Heatmap
- [x] `geo/grid.py` corridor grid ≤ 400 points + `/api/heatmap` (built in Phase 2, the endpoint needs it)
- [x] Heatmap layer + ForecastSlider using `setPaintProperty` only
- [x] Play button, active-ETA checkpoint ring
- [x] Check 60 fps drag in Chrome performance panel (measured with rAF timing in the in-app Chromium browser, D-23)

## Phase 5 · Deploy
- [x] GitHub repo pushed
- [x] Railway backend live (https://spotter-truck-routing-production.up.railway.app)
- [x] Vercel frontend live (https://spotter-truck-routing-pink.vercel.app)
- [x] Smoke test list in `06-DEPLOYMENT.md` passed (2026-12-14, all 5; Chicago → Joliet after the D-26 fix)

## Phase 6 · Submit
- [x] Final README (setup, architecture summary, decisions link, links); Loom link added on submission
- [ ] Loom 5 to 10 min recorded
- [ ] Spotter questionnaire: GitHub + Loom + hosted links
- [ ] Short reply to Ena
