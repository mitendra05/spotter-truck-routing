import type { Interval } from "../api/types";

const OPTIONS: Interval[] = [10, 25, 50];

interface Props {
  value: Interval;
  onChange: (value: Interval) => void;
}

export function IntervalToggle({ value, onChange }: Props) {
  return (
    <div className="field">
      <span className="field-label" id="interval-label">
        Checkpoint every
      </span>
      <div className="segmented" role="radiogroup" aria-labelledby="interval-label">
        {OPTIONS.map((mi) => (
          <button
            key={mi}
            type="button"
            role="radio"
            aria-checked={value === mi}
            className={value === mi ? "on" : undefined}
            onClick={() => onChange(mi)}
          >
            {mi} mi
          </button>
        ))}
      </div>
    </div>
  );
}
