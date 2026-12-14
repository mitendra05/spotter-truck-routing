import type { Route } from "../api/types";
import { formatDuration, formatMiles, formatTime, LEVEL_LABELS } from "../format";
import { useStore } from "../state/store";
import { RiskBar } from "./RiskBar";

interface Props {
  route: Route;
}

export function RouteCard({ route }: Props) {
  const selected = useStore((s) => s.selectedRouteId === route.id);
  const hovered = useStore((s) => s.hoveredRouteId === route.id);
  const selectRoute = useStore((s) => s.selectRoute);
  const hoverRoute = useStore((s) => s.hoverRoute);
  const { summary } = route;
  const classes = ["route-card", selected && "selected", hovered && "hovered"].filter(Boolean);

  return (
    <button
      type="button"
      className={classes.join(" ")}
      aria-pressed={selected}
      onClick={() => selectRoute(route.id)}
      onMouseEnter={() => hoverRoute(route.id)}
      onMouseLeave={() => hoverRoute(null)}
    >
      <div className="route-card-head">
        <span className="route-rank">#{route.rank}</span>
        <span className="route-label">{route.label}</span>
        {route.recommended && <span className="badge">Recommended</span>}
      </div>
      <div className="route-stats">
        <span>{formatMiles(route.distanceMi)}</span>
        <span>{formatDuration(route.durationS)}</span>
        <span>Arrive {formatTime(route.arrivalAt)}</span>
      </div>
      <div className="route-stats muted">
        <span>
          Avg risk {summary.avgRisk === null ? "n/a" : summary.avgRisk.toFixed(2)} / 4
        </span>
        <span>Worst {summary.maxLevel ? LEVEL_LABELS[summary.maxLevel] : "n/a"}</span>
      </div>
      <RiskBar milesByLevel={summary.milesByLevel} />
    </button>
  );
}
