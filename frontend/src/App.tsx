import { useEffect, useRef, useState } from "react";

import type { Plan, PlanRequest } from "./api/types";
import { ErrorToast } from "./components/ErrorToast";
import { ForecastSlider } from "./components/ForecastSlider";
import { Legend } from "./components/Legend";
import { RecommendationBanner } from "./components/RecommendationBanner";
import { RouteCard } from "./components/RouteCard";
import { RouteCardSkeleton } from "./components/RouteCardSkeleton";
import { TripForm } from "./components/TripForm";
import { useHeatmap } from "./hooks/useHeatmap";
import { usePlan } from "./hooks/usePlan";
import { MapView } from "./map/MapView";
import { useStore } from "./state/store";

export function App() {
  const plan = usePlan();
  const [toast, setToast] = useState<string | null>(null);
  // A failed request keeps the last good plan on screen (cards and map stay in step).
  const [shown, setShown] = useState<Plan | undefined>(undefined);

  const lastRequest = useRef<PlanRequest | null>(null);
  const replannedFor = useRef<string | null>(null);
  const heatmap = useHeatmap(shown?.planId);

  useEffect(() => {
    if (plan.data) setShown(plan.data);
  }, [plan.data]);

  // A new plan starts the forecast at departure.
  useEffect(() => {
    useStore.getState().setPlaying(false);
    useStore.getState().setSliderHour(0);
  }, [shown?.planId]);

  // The server forgot the plan (cache expiry): plan again once, as docs/04-API-SPEC.md says.
  useEffect(() => {
    const id = shown?.planId;
    if (heatmap.error?.code !== "plan_expired" || !id || replannedFor.current === id) return;
    replannedFor.current = id;
    if (lastRequest.current) plan.mutate(lastRequest.current);
  }, [heatmap.error, shown?.planId, plan]);

  useEffect(() => {
    if (plan.error) setToast(plan.error.message);
  }, [plan.error]);

  return (
    <div className="app">
      <aside className="sidebar">
        <header className="brand">
          <h1>Weather-aware truck routing</h1>
          <p className="muted">Three truck routes, scored on forecast weather at your ETA.</p>
        </header>
        <TripForm
          submitting={plan.isPending}
          onSubmit={(req) => {
            setToast(null);
            lastRequest.current = req;
            plan.mutate(req);
          }}
        />
        <div className="results">
          {plan.isPending && [0, 1, 2].map((i) => <RouteCardSkeleton key={i} />)}
          {!plan.isPending && shown && (
            <>
              <RecommendationBanner plan={shown} />
              {shown.routes.map((route) => (
                <RouteCard key={route.id} route={route} />
              ))}
            </>
          )}
        </div>
      </aside>
      <main className="main">
        <MapView plan={shown} heatmap={heatmap.data} loading={plan.isPending} />
        {shown && (
          <ForecastSlider
            heatmap={heatmap.data}
            loading={heatmap.isFetching}
            failed={heatmap.isError}
          />
        )}
        <Legend />
        {toast && <ErrorToast message={toast} onClose={() => setToast(null)} />}
      </main>
    </div>
  );
}
