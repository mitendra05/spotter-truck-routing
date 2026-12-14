# 08 · Decisions log

Every assumption the brief leaves open, with the choice and why. Add new entries at the bottom; never edit an old one, supersede it.

| ID | Question | Decision | Why |
|---|---|---|---|
| D-01 | Overlapping range edges (e.g. rain 0.25) | Half-open ranges; a shared edge goes to the **higher** level. Rain/snow Severe upper edge is closed (1.00 / 3.0 = Severe) because the brief says No Travel is **> 1.00 / > 3.0**. | Safety-first, and it matches the brief's literal `>` for No Travel. |
| D-02 | Wind: sustained or gust | Score **sustained** `wind_speed_10m`; show gusts in the popup. | Threshold tables like this are normally sustained wind. Scoring gusts would flag most winter days as High. |
| D-03 | How checkpoints become miles | Segment between two checkpoints = max of its endpoint levels. | Conservative and simple to explain. |
| D-04 | Is No Travel part of "Severe miles"? | No. It is a separate, stronger key: any No Travel mile ranks a route below every route without one. | A No Travel stretch makes a route undrivable, so no amount of Severe on another route should lose to it. |
| D-05 | Load weight meaning | Input = **cargo** weight (what the load rules use). For ORS truck restrictions only, gross = cargo + 35,000 lb typical tractor-trailer tare, converted to tonnes. | The load rules are written about the load; road weight limits are about gross weight. |
| D-06 | Heatmap hour 0 | Hour 0 = **departure**, rounded down to the hour. | The slider then lines up with checkpoint ETAs; the label shows the real clock time. |
| D-07 | 10 / 25 / 50 mi | User picks it (toggle, default 25). | The brief lists three values, so it reads as an option. |
| D-08 | 3 routes when ORS free alternatives stop at 100 km | Native alternatives under 95 km; otherwise via-town detours with overlap ≤ 80% and duration ≤ 1.6× fastest. | Truck-aware, free, deterministic. |
| D-09 | Weather time matching | Wind interpolated between hours; rain/snow from the hour ending after the ETA. | Matches how Open-Meteo defines instantaneous vs preceding-hour values. |
| D-10 | ETA model | ORS per-step durations interpolated along geometry; no hours-of-service breaks in v1. | Correct and simple. HOS is on the cut list and called out in the Loom. |
| D-11 | Ranking ties | Miles rounded to whole miles, avg risk to 0.01, then travel time. | Avoids GPS noise picking a slower route. |
| D-12 | Routing provider | OpenRouteService `driving-hgv` (+ its Pelias geocoder) | Free key, truck profile with weight restrictions, one provider for routing and geocoding. |
| D-13 | Weather provider | Open-Meteo | No key, hourly, batched multi-point requests, ≥ 7 day horizon. |
