# 01 · Plan

## Goal

Ship a correct, smooth, well-explained MVP **today** and submit the 3 links. We are already past the 4-day window, so speed matters more than polish beyond the graded items.

## Phases and time budget (≈ 10 h total)

| # | Phase | Output | Budget |
|---|---|---|---|
| 0 | Docs | This `/docs` set, signed off | 0.5 h |
| 1 | Risk engine (pure Python) + tests | `routing/risk/*`, all boundary tests green | 1.5 h |
| 2 | Services + API | ORS routes and alternatives, sampling + ETA, Open-Meteo batch, `/api/plan`, `/api/heatmap`, `/api/geocode` | 2.5 h |
| 3 | Frontend core | Trip form, map, 3 routes, checkpoints, popups, route cards, recommendation banner | 2.5 h |
| 4 | Heatmap + slider | Corridor grid, 49 hourly frames, slider at 60 fps | 1.0 h |
| 5 | Deploy | Railway API, Vercel UI, CORS, smoke test on 3 real trips | 1.0 h |
| 6 | README + Loom + submit | Final README, 5 to 10 min Loom, questionnaire filled, reply to Ena | 1.0 h |

Hard rule: **finish phase N before starting N+1**, except that phase 3 can start once the `/api/plan` contract is frozen (phase 2 halfway point).

## In scope (graded)

- 3 routes, interval-based checkpoints, ETA-matched weather, risk + load rules, ranking, recommendation reason
- Map: routes coloured by risk, checkpoint markers with popups, route summary cards, legend
- Heatmap with 0 to 48 h slider that does not stutter
- Tests on all risk logic, clean structure, README, Loom

## Cut list (only if everything above is done)

1. "Best departure time" suggestion when all routes hit No Travel
2. Hours-of-service breaks in ETA (FMCSA 30 min / 10 h rest)
3. Dark mode
4. Shareable URL state
5. Redis cache (locmem is enough for the demo)

## Test trips for demo and QA

| Trip | Why |
|---|---|
| Chicago, IL → Denver, CO | Long haul, plains wind |
| Seattle, WA → Spokane, WA | Mountain pass, snow in Dec |
| Dallas, TX → Atlanta, GA | Rain corridor, many alternatives |
| Chicago, IL → Joliet, IL | < 95 km (46 mi), exercises native ORS alternatives (Milwaukee → Chicago is 149 km by road, D-19) |

Pick the demo trip on recording day based on whichever has the most interesting live weather.
