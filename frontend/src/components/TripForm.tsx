import { type FormEvent, useState } from "react";

import type { Interval, Place, PlanRequest } from "../api/types";
import { nextFullHour, toLocalInputValue } from "../format";
import { IntervalToggle } from "./IntervalToggle";
import { PlaceInput } from "./PlaceInput";

const MAX_LOAD_LB = 80_000;

interface Props {
  submitting: boolean;
  onSubmit: (req: PlanRequest) => void;
}

export function TripForm({ submitting, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(null);
  const [destination, setDestination] = useState<Place | null>(null);
  const [departure, setDeparture] = useState(() => toLocalInputValue(nextFullHour()));
  const [load, setLoad] = useState("42000");
  const [intervalMi, setIntervalMi] = useState<Interval>(25);

  const loadLb = Number(load);
  const loadValid = load.trim() !== "" && Number.isFinite(loadLb) && loadLb >= 0 && loadLb <= MAX_LOAD_LB;
  const departureAt = new Date(departure); // datetime-local is parsed as local time
  const canSubmit =
    origin !== null && destination !== null && loadValid && !Number.isNaN(departureAt.getTime());

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!canSubmit || submitting) return;
    onSubmit({ origin, destination, departureAt, loadLb, intervalMi });
  };

  return (
    <form className="trip-form" onSubmit={submit} noValidate>
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} placeholder="e.g. Chicago" />
      <PlaceInput
        label="Destination"
        value={destination}
        onChange={setDestination}
        placeholder="e.g. Denver"
      />
      <div className="field-row">
        <div className="field">
          <label htmlFor="departure">Departure</label>
          <input
            id="departure"
            type="datetime-local"
            value={departure}
            onChange={(e) => setDeparture(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="load">Load (lb)</label>
          <input
            id="load"
            type="number"
            inputMode="numeric"
            min={0}
            max={MAX_LOAD_LB}
            step={500}
            value={load}
            aria-invalid={!loadValid}
            onChange={(e) => setLoad(e.target.value)}
          />
        </div>
      </div>
      {!loadValid && <p className="field-error">Load must be between 0 and 80,000 lb.</p>}
      <IntervalToggle value={intervalMi} onChange={setIntervalMi} />
      <button className="primary" type="submit" disabled={!canSubmit || submitting}>
        {submitting ? "Planning…" : "Plan route"}
      </button>
    </form>
  );
}
