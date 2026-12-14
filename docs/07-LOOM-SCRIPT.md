# 07 · Loom script (target 7 min, hard range 5 to 10)

Record at 1280 × 720, browser full screen, notifications off. Use the live app: https://spotter-truck-routing-pink.vercel.app

**Before recording (5 min):** plan two or three trips and keep the one with the most interesting weather. Candidates: Chicago → Denver (plains wind), Seattle → Spokane (Cascades snow), Dallas → Atlanta (rain). Plan it once before recording so the routes and tiles are cached and the demo is fast. Departure: next full hour (default), load 42,000 lb, 25 mi.

| Time | Show | Say (short) |
|---|---|---|
| 0:00 to 0:30 | Landing page | Who I am. One line: it picks the safest truck route using the weather **at the time the truck reaches each point**, plus load and travel time. |
| 0:30 to 1:15 | Fill the form, press Plan route | Autocomplete is proxied by Django so the API key stays on the server. Interval 10 / 25 / 50 mi changes resolution, not the algorithm. Load matters because of the wind load rules. |
| 1:15 to 2:45 | Banner, 3 route cards, map | Three truck routes from OpenRouteService's HGV profile. ORS only gives free alternatives under 100 km, so long trips use via-town detours: points offset to each side of the route, snapped to a town or the nearest road, kept if they overlap ≤ 80% and take ≤ 1.6× the fastest. Read the recommendation reason aloud. Point at the miles-by-level bar on each card. |
| 2:45 to 3:45 | Hover 2 or 3 checkpoints; click another card | ETA comes from the routing engine's per-step times, so city streets stay slow. Weather is read for that ETA: wind interpolated between hours, rain/snow from the hour the truck is driving through. If a checkpoint shows a load rule (wind 35 to 44 mph with load over 40,000 lb → Severe), show it. Clicking a card switches the highlighted route without reloading data. |
| 3:45 to 5:00 | Drag the slider, then press Play | The corridor forecast from departure to +48 h. The ring marks checkpoints the truck reaches at that hour. Why it's smooth: the grid (≤ 400 points × 49 hours) loads once; the slider swaps one GPU paint expression, measured at 60 fps. The kernel is calibrated to the grid so the colour is the risk level at every zoom. |
| 5:00 to 6:15 | Editor: `backend/routing/risk/rules.py`, `aggregate.py`, `recommend.py`; then run `pytest` | Shared edges go to the higher level; load rules can only raise a level; a stretch takes the worse of its two ends; No Travel ranks below everything; then Severe miles, High miles, average risk, time. 181 backend tests, including every threshold boundary, green. |
| 6:15 to 7:00 | `docs/08-DECISIONS.md`, README | Every assumption the brief left open is logged with a reason (26 decisions). Two found in production: ORS moved to api.heigit.org, and its alternative-routes call needs 10 to 12 s. Next: hours-of-service breaks and a "best departure time" suggestion. |

Do not read code line by line. Show the logic, then show the tests prove it.

**If something goes wrong live:** a past departure or an upstream timeout shows a clear toast and keeps the last plan on screen, which is worth showing in itself.
