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
| D-14 | ORS host (supersedes the URLs in D-12) | `https://api.heigit.org`: directions at `/openrouteservice/v2/...`, geocoding at `/pelias/v1/...`. Base URL is the `ORS_BASE_URL` setting. | `api.openrouteservice.org` answers HTTP 410 since 2026-11-24. Same key, same request and response formats (checked against recorded fixtures). |
| D-15 | Snapping detour anchors (amends D-08) | Try `layers=locality` first; if empty, snap to the nearest `street` within 50 km and name the detour after its town, else its county ("Via Yakima County"). | A locality-only reverse is a "coarse" lookup that answers only inside a town boundary. Live, all 6 Seattle → Spokane anchors found no town and the trip got 1 route. With the fallback it gets 3. Street points are on the road network. |
| D-16 | Errors the spec had no code for | `upstream_error` (502) for other provider failures (non-JSON, unexpected shape, other 4xx/5xx, missing key); `internal_error` (500) for unexpected exceptions. | "All errors use the envelope" needs a code for these cases. |
| D-17 | Names for native ORS alternatives | "Fastest", "Alternative 1", "Alternative 2", sorted by duration. | ORS gives no name. A road name would need extra rules and could be misleading. |
| D-18 | Geocode with no match | `200 {"results": []}`. `geocode_not_found` stays reserved. | Autocomplete fires while the user types; an empty list is normal, not an error. |
| D-19 | Native-alternatives test trip | Chicago → Joliet replaces Milwaukee → Chicago. | Milwaukee → Chicago is 149 km by road (recorded fixture), over the 100 km ORS limit. |
| D-20 | Heatmap hour with no forecast value | Intensity 0 for that point and hour. | MapLibre's `interpolate` on `['get', 'hN']` needs a number. Within 48 h of a departure at most 7 days ahead this does not happen, because the forecast reaches 15 days. |
| D-21 | How the map draws risk-coloured segments | Each segment carries its own `geometry` (LineString), cut from the full ORS line at the checkpoint miles, then simplified. | The spec wants no client-side maths, but `from_mile` / `to_mile` alone would force the client to measure the line. Adds about 20 KB raw (about 4 KB gzipped) to a 1,000 mi plan. |
