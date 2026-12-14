import pytest

from routing.risk.aggregate import segment_level, summarize
from routing.risk.levels import RiskLevel

L, M, H, S, NT = (
    RiskLevel.LOW,
    RiskLevel.MODERATE,
    RiskLevel.HIGH,
    RiskLevel.SEVERE,
    RiskLevel.NO_TRAVEL,
)


def test_segment_takes_worse_endpoint():
    assert segment_level(L, S) == S
    assert segment_level(None, H) == H
    assert segment_level(M, None) == M
    assert segment_level(None, None) is None


def test_severe_checkpoint_marks_both_adjacent_segments():
    summary = summarize([0, 25, 50], [L, S, L])
    assert summary.miles_by_level["SEVERE"] == 50
    assert summary.miles_by_level["LOW"] == 0
    assert summary.max_level == S


def test_unknown_only_where_both_ends_missing():
    summary = summarize([0, 25, 50, 75], [L, None, None, L])
    assert summary.miles_by_level["LOW"] == 50
    assert summary.miles_by_level["UNKNOWN"] == 25
    assert summary.avg_risk == 0.0


def test_distance_weighted_average_and_short_tail():
    # 25 mi LOW, 25 mi HIGH, 10 mi HIGH tail
    summary = summarize([0, 25, 50, 60], [L, L, H, H])
    assert summary.miles_by_level["LOW"] == 25
    assert summary.miles_by_level["HIGH"] == 35
    assert summary.avg_risk == pytest.approx(2 * 35 / 60, abs=1e-3)


def test_all_unknown_has_no_average():
    summary = summarize([0, 25], [None, None])
    assert summary.avg_risk is None
    assert summary.max_level is None


def test_segments_are_exposed_for_the_map():
    summary = summarize([0, 25, 50], [L, M, M])
    assert [(s.from_mile, s.to_mile, s.label) for s in summary.segments] == [
        (0, 25, "MODERATE"),
        (25, 50, "MODERATE"),
    ]


def test_length_mismatch_raises():
    with pytest.raises(ValueError):
        summarize([0, 25], [L])
