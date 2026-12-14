import { useEffect, useState } from "react";

import type { Plan } from "./api/types";
import { ErrorToast } from "./components/ErrorToast";
import { Legend } from "./components/Legend";
import { RecommendationBanner } from "./components/RecommendationBanner";
import { RouteCard } from "./components/RouteCard";
import { RouteCardSkeleton } from "./components/RouteCardSkeleton";
import { TripForm } from "./components/TripForm";
import { usePlan } from "./hooks/usePlan";
import { MapView } from "./map/MapView";

export function App() {
  const plan = usePlan();
  const [toast, setToast] = useState<string | null>(null);
  // A failed request keeps the last good plan on screen (cards and map stay in step).
  const [shown, setShown] = useState<Plan | undefined>(undefined);

  useEffect(() => {
    if (plan.data) setShown(plan.data);
  }, [plan.data]);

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
        <MapView plan={shown} loading={plan.isPending} />
        <Legend />
        {toast && <ErrorToast message={toast} onClose={() => setToast(null)} />}
      </main>
    </div>
  );
}
