"""Continuous 0 to 4 risk intensity for the heatmap.

Each factor maps piecewise-linearly onto 0..4 using its own thresholds as anchors, so
floor(intensity) always equals the discrete checkpoint level for the same weather and load.
"""

from __future__ import annotations

import math

from .rules import LOAD_LIMIT_NO_TRAVEL_LB, LOAD_LIMIT_SEVERE_LB, clean

WIND_ANCHORS = (0.0, 25.0, 35.0, 45.0, 55.0)
RAIN_ANCHORS = (0.0, 0.10, 0.25, 0.50, 1.00)
SNOW_ANCHORS = (0.0, 0.5, 1.0, 2.0, 3.0)

_JUST_BELOW = 0.999  # keeps floor() inside the band for values just under an anchor
_CLOSED_TOP = 3.99  # rain == 1.00 and snow == 3.0 are Severe, not No Travel


def _piecewise(value: float, anchors: tuple[float, ...], closed_top: bool) -> float:
    for i in range(1, len(anchors)):
        if value < anchors[i]:
            frac = (value - anchors[i - 1]) / (anchors[i] - anchors[i - 1])
            return (i - 1) + min(max(frac, 0.0), _JUST_BELOW)
    if closed_top and value == anchors[-1]:
        return _CLOSED_TOP
    return 4.0


def intensity(wind_mph: float, rain_in_hr: float, snow_in_hr: float, load_lb: float) -> float:
    wind, rain, snow = clean(wind_mph), clean(rain_in_hr), clean(snow_in_hr)
    score = max(
        _piecewise(wind, WIND_ANCHORS, closed_top=False),
        _piecewise(rain, RAIN_ANCHORS, closed_top=True),
        _piecewise(snow, SNOW_ANCHORS, closed_top=True),
    )
    if wind >= 45 and load_lb > LOAD_LIMIT_NO_TRAVEL_LB:
        score = 4.0
    elif 35 <= wind < 45 and load_lb > LOAD_LIMIT_SEVERE_LB:
        score = max(score, 3.0)
    return round(min(max(score, 0.0), 4.0), 3) if not math.isnan(score) else 0.0
