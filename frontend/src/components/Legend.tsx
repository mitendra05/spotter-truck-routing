import { LEVEL_KEYS } from "../api/types";
import { LEVEL_LABELS } from "../format";
import { LEVEL_COLORS } from "../map/colors";

export function Legend() {
  return (
    <div className="legend" aria-label="Risk legend">
      {LEVEL_KEYS.map((k) => (
        <span key={k} className="legend-item">
          <i style={{ background: LEVEL_COLORS[k] }} />
          {LEVEL_LABELS[k]}
        </span>
      ))}
    </div>
  );
}
