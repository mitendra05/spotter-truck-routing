# 03 · Risk engine (40% of the grade)

Everything here lives in `backend/routing/risk/` as **pure functions**. No I/O, no Django.

## Levels

```python
class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4
```

The integer value **is** the score used for the average.

## Per-factor classification

Ranges are **half-open**, and a shared boundary goes to the **higher** (safer) level. The brief's tables overlap at the edges (e.g. rain 0.25 sits in both Moderate and High); see D-01.

| Factor | LOW | MODERATE | HIGH | SEVERE | NO_TRAVEL |
|---|---|---|---|---|---|
| Wind mph | `< 25` | `25 ≤ w < 35` | `35 ≤ w < 45` | `45 ≤ w < 55` | `w ≥ 55` |
| Rain in/hr | `< 0.10` | `0.10 ≤ r < 0.25` | `0.25 ≤ r < 0.50` | `0.50 ≤ r ≤ 1.00` | `r > 1.00` |
| Snow in/hr | `< 0.5` | `0.5 ≤ s < 1.0` | `1.0 ≤ s < 2.0` | `2.0 ≤ s ≤ 3.0` | `s > 3.0` |

- Wind = **sustained** `wind_speed_10m` (D-02). Gusts are shown in the popup but not scored.
- Rain = `rain + showers`. Snow = `snowfall`.

## Load rules (applied after the factor levels)

```python
def apply_load_rules(wind_mph: float, load_lb: float, level: RiskLevel) -> tuple[RiskLevel, str | None]:
    if wind_mph >= 55:
        return NO_TRAVEL, "wind_55_plus_any_load"
    if 45 <= wind_mph < 55 and load_lb > 30_000:
        return NO_TRAVEL, "wind_45_54_load_over_30k"
    if 35 <= wind_mph < 45 and load_lb > 40_000:
        return max(level, SEVERE), "wind_35_44_load_over_40k"
    return level, None
```

The load rules can only **raise** a level, never lower it.

## Checkpoint level

```
level = max(wind_level, rain_level, snow_level)
level, load_reason = apply_load_rules(wind, load_lb, level)
reasons = every factor at MODERATE or above + load_reason
```

`reasons` feeds the UI popup, e.g. `["wind HIGH 38 mph", "load rule: 35 to 44 mph over 40,000 lb → SEVERE"]`.

## From checkpoints to miles (`aggregate.py`)

The brief ranks on **miles** at a level, so each stretch of road between two checkpoints gets a level:

- `segment_level = max(level[i], level[i+1])` (conservative: if either end is risky, the stretch is risky).
- If one end is `null` (beyond the forecast), use the other end. If both are null, the miles count as `unknown_miles`.
- `miles_by_level = {LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL, UNKNOWN}`, summed segment lengths.
- `avg_risk = Σ(segment_level × segment_miles) / Σ(known segment_miles)`, a distance-weighted average from 0.00 to 4.00.
- `max_level` = worst checkpoint level.

Interval choice (10 / 25 / 50 mi) changes resolution only. The algorithm is the same.

## Ranking (`recommend.py`)

Sort key, ascending:

```python
key = (
    route.miles[NO_TRAVEL] > 0,            # any No Travel goes to the bottom (D-04)
    round(route.miles[NO_TRAVEL]),
    round(route.miles[SEVERE]),            # brief #1
    round(route.miles[HIGH]),              # brief #2
    round(route.avg_risk, 2),              # brief #3
    route.duration_s,                      # brief #4
)
```

Miles round to whole miles so tiny GPS differences don't decide the winner. Then travel time takes over.

### Recommendation status

| Situation | `status` | UI |
|---|---|---|
| Best route has no No Travel miles | `recommended` | Green banner: "Take Via Joliet" + reason |
| **Every** route has No Travel miles | `no_safe_route` | Red banner: "No safe route at this departure time." The least-bad route is still highlighted. |

### Reason text (`build_reason`)

Compare the winner with the runner-up and name the **first key that differs**:

- "0 Severe miles vs 42 on Fastest."
- "Same Severe miles, 18 fewer High miles than Via Ames."
- "Equal risk, lower average (0.41 vs 0.77)."
- "Equal risk on all routes, fastest by 24 min."

## Heatmap intensity (`intensity.py`)

The heatmap needs a smooth number, not a step. Each factor maps piecewise-linearly onto 0 to 4 using its own thresholds as anchors:

| Factor | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| Wind mph | 0 | 25 | 35 | 45 | 55 |
| Rain in/hr | 0 | 0.10 | 0.25 | 0.50 | 1.00 |
| Snow in/hr | 0 | 0.5 | 1.0 | 2.0 | 3.0 |

Rain and snow have a **closed** Severe upper edge (rain exactly 1.00 and snow exactly 3.0 are Severe, not No Travel), so their intensity is capped at 3.99 until the value is strictly above that edge.

`intensity = max(wind_i, rain_i, snow_i)`, clamped to [0, 4], then load rules: wind ≥ 45 and load > 30k → 4; wind ≥ 35 and load > 40k → at least 3. So `floor(intensity)` always matches the checkpoint level for the same weather.

## Test matrix (must all pass)

| Test | Inputs | Expected |
|---|---|---|
| wind boundaries | 24.9, 25, 34.9, 35, 44.9, 45, 54.9, 55 | L, M, M, H, H, S, S, NT |
| rain boundaries | 0.099, 0.10, 0.249, 0.25, 0.499, 0.50, 1.00, 1.001 | L, M, M, H, H, S, S, NT |
| snow boundaries | 0.49, 0.5, 0.99, 1.0, 1.99, 2.0, 3.0, 3.01 | L, M, M, H, H, S, S, NT |
| load: 55 mph, 0 lb | | NT |
| load: 50 mph, 30,000 lb | not over 30k | S |
| load: 50 mph, 30,001 lb | | NT |
| load: 40 mph, 40,000 lb | | H |
| load: 40 mph, 40,001 lb | | S |
| load: 30 mph, 80,000 lb | no rule | M |
| load never lowers | heavy snow S, 40 mph, 45k lb | S (not lowered) |
| max of factors | wind L, rain H, snow M | H |
| segment max | levels [L, S, L] at 25 mi spacing | 50 mi Severe |
| null handling | [L, null, null, L] | middle segment unknown |
| ranking #1 | A: 10 sev, B: 0 sev and slower | B |
| ranking #4 | identical risk, A faster | A |
| any No Travel ranks last | A: 1 mi NT, B: 200 mi Severe | B |
| all No Travel | | status `no_safe_route` |
| intensity ↔ level | random weather × 1,000 | `floor(intensity) == level` |
| ETA interpolation | 2 steps, 60 mi at 60 mph then 30 mi at 30 mph; checkpoint at 75 mi | 1 h 30 min |
