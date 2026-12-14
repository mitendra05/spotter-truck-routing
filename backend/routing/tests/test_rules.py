import pytest

from routing.risk.levels import RiskLevel
from routing.risk.rules import (
    Weather,
    apply_load_rules,
    classify_checkpoint,
    classify_rain,
    classify_snow,
    classify_wind,
)

L, M, H, S, NT = (
    RiskLevel.LOW,
    RiskLevel.MODERATE,
    RiskLevel.HIGH,
    RiskLevel.SEVERE,
    RiskLevel.NO_TRAVEL,
)


@pytest.mark.parametrize(
    "mph, expected",
    [
        (0, L),
        (24.9, L),
        (25, M),
        (34.9, M),
        (35, H),
        (44.9, H),
        (45, S),
        (54.9, S),
        (55, NT),
        (80, NT),
    ],
)
def test_wind_boundaries(mph, expected):
    assert classify_wind(mph) == expected


@pytest.mark.parametrize(
    "rain, expected",
    [
        (0, L),
        (0.099, L),
        (0.10, M),
        (0.249, M),
        (0.25, H),
        (0.499, H),
        (0.50, S),
        (1.00, S),
        (1.001, NT),
        (2.5, NT),
    ],
)
def test_rain_boundaries(rain, expected):
    assert classify_rain(rain) == expected


@pytest.mark.parametrize(
    "snow, expected",
    [
        (0, L),
        (0.49, L),
        (0.5, M),
        (0.99, M),
        (1.0, H),
        (1.99, H),
        (2.0, S),
        (3.0, S),
        (3.01, NT),
    ],
)
def test_snow_boundaries(snow, expected):
    assert classify_snow(snow) == expected


def test_float_noise_does_not_drop_a_level():
    assert classify_rain(0.1 - 1e-12) == M


def test_negative_and_none_inputs_are_low():
    assert classify_rain(-0.2) == L
    assert classify_wind(None) == L


@pytest.mark.parametrize(
    "wind, load, base, expected_level, expected_rule",
    [
        (55, 0, NT, NT, "wind_55_plus_any_load"),
        (50, 30_000, S, S, None),
        (50, 30_001, S, NT, "wind_45_54_load_over_30k"),
        (40, 40_000, H, H, None),
        (40, 40_001, H, S, "wind_35_44_load_over_40k"),
        (30, 80_000, M, M, None),
    ],
)
def test_load_rules(wind, load, base, expected_level, expected_rule):
    assert apply_load_rules(wind, load, base) == (expected_level, expected_rule)


def test_load_rule_never_lowers_a_level():
    level, rule = apply_load_rules(40, 45_000, NT)
    assert level == NT
    assert rule == "wind_35_44_load_over_40k"


def test_checkpoint_takes_worst_factor():
    risk = classify_checkpoint(Weather(wind_mph=10, rain_in_hr=0.30, snow_in_hr=0.6), load_lb=0)
    assert risk.factor_levels == {"wind": L, "rain": H, "snow": M}
    assert risk.level == H
    assert risk.load_rule is None
    assert risk.reasons == ("rain HIGH 0.30 in/hr", "snow MODERATE 0.60 in/hr")


def test_checkpoint_heavy_snow_and_load_rule_stays_severe():
    risk = classify_checkpoint(Weather(wind_mph=40, rain_in_hr=0, snow_in_hr=2.5), load_lb=45_000)
    assert risk.level == S
    assert risk.load_rule == "wind_35_44_load_over_40k"
    assert any(r.startswith("load rule") for r in risk.reasons)


def test_checkpoint_load_escalation_to_no_travel():
    risk = classify_checkpoint(Weather(wind_mph=47, rain_in_hr=0, snow_in_hr=0), load_lb=35_000)
    assert risk.factor_levels["wind"] == S
    assert risk.level == NT


def test_checkpoint_beyond_forecast():
    risk = classify_checkpoint(None, load_lb=10_000)
    assert risk.level is None
    assert risk.reasons == ("beyond_forecast",)
