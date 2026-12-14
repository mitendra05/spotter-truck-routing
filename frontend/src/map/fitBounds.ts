import { LngLatBounds, type Map as MapLibreMap } from "maplibre-gl";

import type { Plan } from "../api/types";

const PADDING_PX = 60;

/** Frame every route of the plan with 60 px padding. */
export function fitPlan(map: MapLibreMap, plan: Plan): void {
  const bounds = new LngLatBounds();
  for (const route of plan.routes) {
    for (const coord of route.coordinates) bounds.extend(coord);
  }
  if (bounds.isEmpty()) return;
  map.fitBounds(bounds, { padding: PADDING_PX, duration: 800, maxZoom: 11 });
}
