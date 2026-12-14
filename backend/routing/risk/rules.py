"""Checkpoint classification: per-factor thresholds plus load rules.

Boundary policy (docs/08-DECISIONS.md D-01): ranges are half-open and a shared edge goes to the
higher level. Rain and snow have a closed Severe upper edge because the brief defines No Travel
as strictly greater than 1.00 in/hr and 3.0 in/hr.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .levels import RiskLevel

LOAD_LIMIT_NO_TRAVEL_LB = 30_000
LOAD_LIMIT_SEVERE_LB = 40_000

LOAD_RULE_TEXT = {
    "wind_55_plus_any_load": "load rule: wind 55+ mph is No Travel for any load",
    "wind_45_54_load_over_30k": (
        "load rule: wind 45 to 54 mph with load over 30,000 lb is No Travel"
    ),
    "wind_35_44_load_over_40k": "load rule: wind 35 to 44 mph with load over 40,000 lb is Severe",
}


@dataclass(frozen=True)
class Weather:
    """Weather at a checkpoint at the truck's ETA. Units: mph, in/hr, deg F."""

    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float
    gust_mph: float | None = None
    temp_f: float | None = None
    weather_code: int | None = None


@dataclass(frozen=True)
class CheckpointRisk:
    level: RiskLevel | None
    factor_levels: dict[str, RiskLevel] = field(default_factory=dict)
    load_rule: str | None = None
    reasons: tuple[str, ...] = ()


def clean(value: float | None) -> float:
    """Guard against negatives, None and float noise such as 0.09999999."""
    if value is None:
        return 0.0
    return round(max(float(value), 0.0), 4)


def classify_wind(mph: float) -> RiskLevel:
    mph = clean(mph)
    if mph >= 55:
        return RiskLevel.NO_TRAVEL
    if mph >= 45:
        return RiskLevel.SEVERE
    if mph >= 35:
        return RiskLevel.HIGH
    if mph >= 25:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_rain(in_hr: float) -> RiskLevel:
    in_hr = clean(in_hr)
    if in_hr > 1.00:
        return RiskLevel.NO_TRAVEL
    if in_hr >= 0.50:
        return RiskLevel.SEVERE
    if in_hr >= 0.25:
        return RiskLevel.HIGH
    if in_hr >= 0.10:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_snow(in_hr: float) -> RiskLevel:
    in_hr = clean(in_hr)
    if in_hr > 3.0:
        return RiskLevel.NO_TRAVEL
    if in_hr >= 2.0:
        return RiskLevel.SEVERE
    if in_hr >= 1.0:
        return RiskLevel.HIGH
    if in_hr >= 0.5:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def apply_load_rules(
    wind_mph: float, load_lb: float, level: RiskLevel
) -> tuple[RiskLevel, str | None]:
    """Load rules can only raise a level, never lower it."""
    wind_mph = clean(wind_mph)
    if wind_mph >= 55:
        return RiskLevel.NO_TRAVEL, "wind_55_plus_any_load"
    if 45 <= wind_mph < 55 and load_lb > LOAD_LIMIT_NO_TRAVEL_LB:
        return RiskLevel.NO_TRAVEL, "wind_45_54_load_over_30k"
    if 35 <= wind_mph < 45 and load_lb > LOAD_LIMIT_SEVERE_LB:
        return max(level, RiskLevel.SEVERE), "wind_35_44_load_over_40k"
    return level, None


def classify_checkpoint(weather: Weather | None, load_lb: float) -> CheckpointRisk:
    """Worst factor level, then load rules. `None` weather means beyond the forecast horizon."""
    if weather is None:
        return CheckpointRisk(level=None, reasons=("beyond_forecast",))

    factor_levels = {
        "wind": classify_wind(weather.wind_mph),
        "rain": classify_rain(weather.rain_in_hr),
        "snow": classify_snow(weather.snow_in_hr),
    }
    level = max(factor_levels.values())
    level, load_rule = apply_load_rules(weather.wind_mph, load_lb, level)

    reasons: list[str] = []
    if factor_levels["wind"] >= RiskLevel.MODERATE:
        reasons.append(f"wind {factor_levels['wind'].name} {clean(weather.wind_mph):.0f} mph")
    if factor_levels["rain"] >= RiskLevel.MODERATE:
        reasons.append(f"rain {factor_levels['rain'].name} {clean(weather.rain_in_hr):.2f} in/hr")
    if factor_levels["snow"] >= RiskLevel.MODERATE:
        reasons.append(f"snow {factor_levels['snow'].name} {clean(weather.snow_in_hr):.2f} in/hr")
    if load_rule:
        reasons.append(LOAD_RULE_TEXT[load_rule])

    return CheckpointRisk(
        level=level, factor_levels=factor_levels, load_rule=load_rule, reasons=tuple(reasons)
    )
