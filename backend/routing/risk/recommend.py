"""Rank routes and explain the pick.

Order (brief + docs/08-DECISIONS.md D-04, D-11):
  0. any No Travel miles go to the bottom, then fewer No Travel miles
  1. fewest Severe miles
  2. fewest High miles
  3. lowest average risk
  4. shortest travel time
"""

from __future__ import annotations

from dataclasses import dataclass

from .aggregate import RouteRiskSummary
from .levels import RiskLevel

STATUS_RECOMMENDED = "recommended"
STATUS_NO_SAFE_ROUTE = "no_safe_route"

_NO_AVG = 99.0  # routes with no forecast at all rank after everything with data


@dataclass(frozen=True)
class RouteCandidate:
    id: str
    label: str
    duration_s: float
    summary: RouteRiskSummary


@dataclass(frozen=True)
class Ranking:
    ordered: tuple[RouteCandidate, ...]
    status: str
    recommended_id: str
    reason: str


def sort_key(route: RouteCandidate) -> tuple:
    s = route.summary
    no_travel = s.miles(RiskLevel.NO_TRAVEL)
    return (
        no_travel > 0,
        round(no_travel),
        round(s.miles(RiskLevel.SEVERE)),
        round(s.miles(RiskLevel.HIGH)),
        round(s.avg_risk, 2) if s.avg_risk is not None else _NO_AVG,
        route.duration_s,
    )


def rank_routes(routes: list[RouteCandidate]) -> Ranking:
    if not routes:
        raise ValueError("no routes to rank")
    ordered = tuple(sorted(routes, key=sort_key))
    best = ordered[0]
    status = (
        STATUS_NO_SAFE_ROUTE if best.summary.miles(RiskLevel.NO_TRAVEL) > 0 else STATUS_RECOMMENDED
    )
    runner_up = ordered[1] if len(ordered) > 1 else None
    reason = build_reason(best, runner_up)
    if status == STATUS_NO_SAFE_ROUTE:
        reason = f"Every route crosses No Travel weather at this departure time. {reason}"
    return Ranking(ordered=ordered, status=status, recommended_id=best.id, reason=reason)


def _fmt_minutes(seconds: float) -> str:
    minutes = round(abs(seconds) / 60)
    if minutes >= 60:
        return f"{minutes // 60} h {minutes % 60:02d} min"
    return f"{minutes} min"


def build_reason(winner: RouteCandidate, runner_up: RouteCandidate | None) -> str:
    """Name the first ranking key where the winner beats the runner-up."""
    if runner_up is None:
        return "Only route available."

    w, r = sort_key(winner), sort_key(runner_up)
    name = runner_up.label

    if w[0] != r[0]:
        return f"Avoids the {r[1]} No Travel miles on {name}."
    if w[1] != r[1]:
        return f"Fewer No Travel miles: {w[1]} vs {r[1]} on {name}."
    if w[2] != r[2]:
        return f"{w[2]} Severe miles vs {r[2]} on {name}."
    if w[3] != r[3]:
        return f"Same Severe miles, {r[3] - w[3]} fewer High miles than {name}."
    if w[4] != r[4]:
        return f"Same Severe and High miles, lower average risk ({w[4]:.2f} vs {r[4]:.2f})."
    diff = runner_up.duration_s - winner.duration_s
    if round(diff / 60) >= 1:
        return f"Equal weather risk, fastest by {_fmt_minutes(diff)}."
    return "Routes are equal on weather risk and travel time."
