import type { Checkpoint } from "../api/types";
import { formatTime, LEVEL_LABELS } from "../format";
import { LEVEL_COLORS } from "../map/colors";

interface Props {
  routeLabel: string;
  checkpoint: Checkpoint;
}

const LOAD_RULE_TEXT: Record<string, string> = {
  wind_55_plus_any_load: "Wind 55+ mph: No Travel for any load",
  wind_45_54_load_over_30k: "Wind 45 to 54 mph with load over 30,000 lb: No Travel",
  wind_35_44_load_over_40k: "Wind 35 to 44 mph with load over 40,000 lb: Severe",
};

function num(value: number | null, digits: number, unit: string): string {
  return value === null ? "n/a" : `${value.toFixed(digits)} ${unit}`;
}

export function CheckpointPopup({ routeLabel, checkpoint: c }: Props) {
  const levelKey = c.level ?? "UNKNOWN";
  const w = c.weather;
  return (
    <div className="popup">
      <div className="popup-head">
        <span className="popup-level" style={{ background: LEVEL_COLORS[levelKey] }}>
          {LEVEL_LABELS[levelKey]}
        </span>
        <span className="popup-route">{routeLabel}</span>
      </div>
      <div className="popup-row">
        <strong>Mile {Math.round(c.mile)}</strong> · ETA {formatTime(c.eta)}
      </div>
      {w ? (
        <dl className="popup-grid">
          <dt>Wind</dt>
          <dd>
            {num(w.windMph, 0, "mph")}
            {w.gustMph !== null ? ` (gust ${w.gustMph.toFixed(0)})` : ""}
          </dd>
          <dt>Rain</dt>
          <dd>{num(w.rainInHr, 2, "in/hr")}</dd>
          <dt>Snow</dt>
          <dd>{num(w.snowInHr, 2, "in/hr")}</dd>
          <dt>Temp</dt>
          <dd>{num(w.tempF, 0, "°F")}</dd>
        </dl>
      ) : (
        <div className="popup-row muted">No forecast this far ahead.</div>
      )}
      {c.loadRule && (
        <div className="popup-load">{LOAD_RULE_TEXT[c.loadRule] ?? c.loadRule}</div>
      )}
      {w && c.reasons.length > 0 && (
        <ul className="popup-reasons">
          {c.reasons
            .filter((r) => !r.startsWith("load rule"))
            .map((r) => (
              <li key={r}>{r}</li>
            ))}
        </ul>
      )}
    </div>
  );
}
