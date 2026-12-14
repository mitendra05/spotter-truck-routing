# Weather-Aware Truck Routing

A React + Django app that helps a truck driver pick the safest route based on forecast weather at the truck's arrival time, load weight and travel time.

> Status: **Phase 0, docs only.** No code is written until the docs in `/docs` are signed off.

## What it does

1. Driver enters origin, destination, departure date/time, load weight (lb) and checkpoint interval (10 / 25 / 50 mi).
2. Backend builds **3 truck route options** (OpenRouteService `driving-hgv`).
3. Each route is sampled every N miles. Each checkpoint gets an **ETA**, and weather is read **for that ETA** (Open-Meteo).
4. Each checkpoint is classified with the brief's **risk + load rules**.
5. Routes are ranked: fewest Severe miles, then fewest High miles, then lowest average risk, then shortest time. One route is **recommended** with a plain-English reason.
6. Map shows all routes, checkpoints, risk colours, ETAs and summaries, plus a **corridor weather heatmap with a 0 to 48 h slider**.

## Repo layout

```
spotter-truck-routing/
  README.md                 you are here (final version written in Phase 6)
  CLAUDE.md                 rules for any coding agent working in this repo
  TASKS.md                  build checklist, phase by phase
  docs/
    00-BRIEF.md             the assignment, transcribed + interpreted
    01-PLAN.md              scope, phases, time budget, cut list
    02-ARCHITECTURE.md      system design, data flow, external APIs
    03-RISK-ENGINE.md       risk rules, load rules, mileage, ranking (the 40%)
    04-API-SPEC.md          backend endpoints + JSON contracts
    05-FRONTEND.md          UI, map layers, heatmap performance (the other 40%)
    06-DEPLOYMENT.md        Railway + Vercel, env vars
    07-LOOM-SCRIPT.md       5 to 10 min walkthrough script
    08-DECISIONS.md         every assumption and why (ADR log)
    fs-assessment-spotter.pdf  original brief
  backend/                  Django + DRF (Phase 1+)
  frontend/                 React + Vite + TypeScript + MapLibre (Phase 3+)
```

## Stack

| Layer | Choice |
|---|---|
| Backend | Python 3.12, Django 5, Django REST Framework, httpx, pytest |
| Frontend | React 18, Vite, TypeScript, MapLibre GL JS, TanStack Query |
| Routing + geocoding | OpenRouteService (`driving-hgv`, Pelias geocoder), one free key |
| Weather | Open-Meteo hourly forecast, no key |
| Basemap | OpenFreeMap vector tiles, no key |
| Hosting | Backend on Railway, frontend on Vercel |

## Quick start (filled in Phase 6)

```bash
# backend
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && cp .env.example .env   # add ORS_API_KEY
python manage.py runserver

# frontend
cd frontend && npm i && cp .env.example .env && npm run dev
```

## Links (filled at submission)

- Hosted app: _TBD_
- API: _TBD_
- Loom: _TBD_
