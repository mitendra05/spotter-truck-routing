import { useEffect } from "react";

import type { Heatmap } from "../api/types";
import { formatTime } from "../format";
import { MAX_HOUR, useStore } from "../state/store";

const PLAY_STEP_MS = 400;

interface Props {
  heatmap: Heatmap | undefined;
  loading: boolean;
  failed: boolean;
}

/** 0 to 48 h forecast scrubber. It only writes the hour to the store; MapView restyles. */
export function ForecastSlider({ heatmap, loading, failed }: Props) {
  const hour = useStore((s) => s.sliderHour);
  const playing = useStore((s) => s.playing);
  const setSliderHour = useStore((s) => s.setSliderHour);
  const setPlaying = useStore((s) => s.setPlaying);
  const ready = heatmap !== undefined;

  useEffect(() => {
    if (!playing || !ready) return;
    const timer = window.setInterval(() => {
      const { sliderHour } = useStore.getState();
      setSliderHour(sliderHour >= MAX_HOUR ? 0 : sliderHour + 1);
    }, PLAY_STEP_MS);
    return () => window.clearInterval(timer);
  }, [playing, ready, setSliderHour]);

  const status = failed
    ? "Forecast heatmap unavailable"
    : loading || !heatmap
      ? "Loading corridor forecast…"
      : `+${hour} h · ${formatTime(new Date(heatmap.baseTime.getTime() + hour * 3_600_000))}`;

  return (
    <div className="forecast" aria-busy={loading}>
      <button
        type="button"
        className="play"
        disabled={!ready}
        aria-label={playing ? "Pause forecast" : "Play forecast"}
        onClick={() => setPlaying(!playing)}
      >
        {playing ? "❚❚" : "▶"}
      </button>
      <input
        type="range"
        min={0}
        max={MAX_HOUR}
        step={1}
        value={hour}
        disabled={!ready}
        aria-label="Forecast hour after departure"
        aria-valuetext={status}
        onChange={(e) => {
          if (playing) setPlaying(false);
          setSliderHour(Number(e.target.value));
        }}
      />
      <span className="forecast-label" aria-live="off">
        {status}
      </span>
    </div>
  );
}
