from routing.risk.aggregate import RouteRiskSummary
from routing.risk.levels import LEVEL_KEYS
from routing.risk.recommend import (
    STATUS_NO_SAFE_ROUTE,
    STATUS_RECOMMENDED,
    RouteCandidate,
    rank_routes,
)


def route(rid, label, hours, avg=0.2, **miles):
    by_level = dict.fromkeys(LEVEL_KEYS, 0.0)
    by_level.update({k.upper(): float(v) for k, v in miles.items()})
    summary = RouteRiskSummary(miles_by_level=by_level, avg_risk=avg, max_level=None, segments=())
    return RouteCandidate(id=rid, label=label, duration_s=hours * 3600, summary=summary)


def test_fewest_severe_wins_even_if_slower():
    a = route("a", "Fastest", 10, severe=10)
    b = route("b", "Via Ames", 12, severe=0)
    ranking = rank_routes([a, b])
    assert ranking.recommended_id == "b"
    assert ranking.status == STATUS_RECOMMENDED
    assert ranking.reason == "0 Severe miles vs 10 on Fastest."


def test_high_miles_break_severe_tie():
    a = route("a", "Fastest", 10, severe=5, high=40)
    b = route("b", "Via Ames", 11, severe=5, high=22)
    ranking = rank_routes([a, b])
    assert ranking.recommended_id == "b"
    assert ranking.reason == "Same Severe miles, 18 fewer High miles than Fastest."


def test_average_risk_breaks_tie():
    a = route("a", "Fastest", 10, avg=0.77)
    b = route("b", "Via Ames", 11, avg=0.41)
    ranking = rank_routes([a, b])
    assert ranking.recommended_id == "b"
    assert "0.41 vs 0.77" in ranking.reason


def test_travel_time_is_last_tiebreaker():
    a = route("a", "Fastest", 10)
    b = route("b", "Via Ames", 10.4)
    ranking = rank_routes([b, a])
    assert ranking.recommended_id == "a"
    assert ranking.reason == "Equal weather risk, fastest by 24 min."


def test_any_no_travel_ranks_below_lots_of_severe():
    a = route("a", "Fastest", 10, no_travel=1)
    b = route("b", "Via Ames", 14, severe=200)
    ranking = rank_routes([a, b])
    assert ranking.recommended_id == "b"
    assert ranking.reason == "Avoids the 1 No Travel miles on Fastest."


def test_all_routes_no_travel_flags_status():
    a = route("a", "Fastest", 10, no_travel=30)
    b = route("b", "Via Ames", 11, no_travel=5)
    ranking = rank_routes([a, b])
    assert ranking.status == STATUS_NO_SAFE_ROUTE
    assert ranking.recommended_id == "b"
    assert ranking.reason.startswith("Every route crosses No Travel weather")


def test_gps_noise_does_not_beat_travel_time():
    a = route("a", "Fastest", 10, severe=10.2)
    b = route("b", "Via Ames", 12, severe=9.9)
    assert rank_routes([a, b]).recommended_id == "a"


def test_order_is_full_ranking():
    a = route("a", "A", 10, severe=10)
    b = route("b", "B", 10, severe=0)
    c = route("c", "C", 10, severe=5)
    assert [r.id for r in rank_routes([a, b, c]).ordered] == ["b", "c", "a"]


def test_single_route():
    ranking = rank_routes([route("a", "Fastest", 10)])
    assert ranking.reason == "Only route available."
