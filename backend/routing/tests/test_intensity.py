import math
import random

import pytest

from routing.risk.intensity import intensity
from routing.risk.rules import Weather, classify_checkpoint


@pytest.mark.parametrize(
    "wind, rain, snow, load, expected",
    [
        (0, 0, 0, 0, 0.0),
        (25, 0, 0, 0, 1.0),
        (55, 0, 0, 0, 4.0),
        (0, 1.00, 0, 0, 3.99),
        (0, 1.01, 0, 0, 4.0),
        (0, 0, 3.0, 0, 3.99),
        (46, 0, 0, 30_001, 4.0),
        (36, 0, 0, 40_001, 3.0),
    ],
)
def test_anchor_values(wind, rain, snow, load, expected):
    assert intensity(wind, rain, snow, load) == pytest.approx(expected, abs=1e-3)


def _edges():
    return [0, 24.99, 25, 34.99, 35, 44.99, 45, 54.99, 55, 60]


def test_floor_of_intensity_matches_checkpoint_level():
    rng = random.Random(7)
    cases = [
        (
            rng.choice(_edges() + [rng.uniform(0, 70)]),
            rng.choice([0, 0.0999, 0.1, 0.25, 0.5, 1.0, 1.01, rng.uniform(0, 1.5)]),
            rng.choice([0, 0.4999, 0.5, 1.0, 2.0, 3.0, 3.01, rng.uniform(0, 4)]),
            rng.choice([0, 30_000, 30_001, 40_000, 40_001, rng.uniform(0, 80_000)]),
        )
        for _ in range(2000)
    ]
    for wind, rain, snow, load in cases:
        level = classify_checkpoint(Weather(wind, rain, snow), load).level
        assert math.floor(intensity(wind, rain, snow, load)) == int(level), (wind, rain, snow, load)
