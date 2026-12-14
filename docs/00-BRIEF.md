# 00 · Brief (transcribed + interpreted)

Source: Spotter AI's Full Stack Developer take-home brief (PDF kept locally, not published in this repo).
Received: 7 Dec 2026, 7:52 PM IST. Window: 4 days, max 16 work hours. Submitting late (14 Dec); the form is still open.

## Task

Build a **React + Django** web app that helps a truck driver choose the safest route based on **weather, load weight and travel time**.

### Inputs

- Origin and destination
- Departure date/time
- Load weight

### The app must

- [ ] Generate **3 route options** using a routing API.
- [ ] Sample weather every **10 / 25 / 50 miles**, using the truck's **estimated arrival time at each checkpoint**.
- [ ] Calculate weather risk using the provided risk/load rules.
- [ ] **Recommend** the best route, balancing weather risk and travel time.
- [ ] Show all routes, checkpoints, risk levels, ETAs and route summaries **on a map**.
- [ ] Show a **weather heatmap along the trip corridor** with a **0 to 48 hour forecast slider**.

Third-party APIs are allowed for routing, geocoding and weather. No routing engine needed.

## Risk rules (per checkpoint)

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind | < 25 mph | 25 to 34 | 35 to 44 | 45 to 54 | ≥ 55 mph |
| Rain | < 0.10 in/hr | 0.10 to 0.25 | 0.25 to 0.50 | 0.50 to 1.00 | > 1.00 |
| Snow | < 0.5 in/hr | 0.5 to 1.0 | 1.0 to 2.0 | 2.0 to 3.0 | > 3.0 |

## Load rules

- Wind ≥ 55 mph → **No Travel** for any load
- Wind 45 to 54 mph **and** load > 30,000 lb → **No Travel**
- Wind 35 to 44 mph **and** load > 40,000 lb → **Severe**

## Recommendation order

1. Fewest Severe miles
2. Fewest High miles
3. Lowest average risk
4. Shortest travel time

## Deliverables

- GitHub repository
- Hosted application
- **5 to 10 min** Loom walkthrough

Submit all three links in the Spotter questionnaire (link in the 7 Dec email from Ena).

## Grading

| Weight | Area | Where it is handled |
|---|---|---|
| 40% | Routes, weather, risk and recommendation logic | `03-RISK-ENGINE.md`, `02-ARCHITECTURE.md` |
| 40% | UI, map and heatmap smoothness and performance | `05-FRONTEND.md` |
| 15% | Code quality | `CLAUDE.md` |
| 5% | Documentation and walkthrough | `README.md`, `07-LOOM-SCRIPT.md` |

**"Prioritize correctness and clarity over extra features."** This line drives every scope decision.

## Gaps in the brief (resolved in `08-DECISIONS.md`)

1. Range boundaries overlap (e.g. rain 0.25 is both Moderate and High).
2. Wind: sustained or gusts?
3. How checkpoint risk becomes "miles" at a level.
4. Is No Travel counted as Severe miles?
5. Load weight: cargo only or gross vehicle weight?
6. Does the heatmap's hour 0 mean "now" or "departure"?
7. Does the 10 / 25 / 50 mi interval come from the user or is it fixed?
