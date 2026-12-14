import { LEVEL_KEYS, type LevelKey } from "../api/types";
import { formatMiles, LEVEL_LABELS } from "../format";
import { LEVEL_COLORS } from "../map/colors";

interface Props {
  milesByLevel: Record<LevelKey, number>;
}

/** Stacked bar of miles per level, with text labels so risk is never colour-only. */
export function RiskBar({ milesByLevel }: Props) {
  const total = LEVEL_KEYS.reduce((sum, k) => sum + milesByLevel[k], 0);
  const present = LEVEL_KEYS.filter((k) => milesByLevel[k] >= 0.5);
  return (
    <div className="risk-bar">
      <div className="risk-bar-track" role="img" aria-label="Miles by risk level">
        {present.map((k) => (
          <span
            key={k}
            style={{
              width: `${(milesByLevel[k] / total) * 100}%`,
              background: LEVEL_COLORS[k],
            }}
          />
        ))}
      </div>
      <ul className="risk-bar-labels">
        {present.map((k) => (
          <li key={k}>
            <i style={{ background: LEVEL_COLORS[k] }} />
            {formatMiles(milesByLevel[k])} {LEVEL_LABELS[k]}
          </li>
        ))}
      </ul>
    </div>
  );
}
