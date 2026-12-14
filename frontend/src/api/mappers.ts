// The one place where snake_case wire JSON becomes camelCase app objects (and back).

import type {
  Checkpoint,
  GeocodeResult,
  Heatmap,
  Plan,
  PlanRequest,
  Route,
  Weather,
  WireCheckpoint,
  WireGeocode,
  WireHeatmap,
  WirePlan,
  WirePlanRequest,
  WireRoute,
  WireWeather,
} from "./types";

export function toWirePlanRequest(req: PlanRequest): WirePlanRequest {
  return {
    origin: { label: req.origin.label, lat: req.origin.lat, lon: req.origin.lon },
    destination: {
      label: req.destination.label,
      lat: req.destination.lat,
      lon: req.destination.lon,
    },
    departure_at: req.departureAt.toISOString().replace(/\.\d{3}Z$/, "Z"),
    load_lb: req.loadLb,
    interval_mi: req.intervalMi,
  };
}

function toWeather(w: WireWeather | null): Weather | null {
  if (w === null) return null;
  return {
    windMph: w.wind_mph,
    gustMph: w.gust_mph,
    rainInHr: w.rain_in_hr,
    snowInHr: w.snow_in_hr,
    tempF: w.temp_f,
    weatherCode: w.weather_code,
  };
}

function toCheckpoint(c: WireCheckpoint): Checkpoint {
  return {
    idx: c.idx,
    mile: c.mile,
    lat: c.lat,
    lon: c.lon,
    eta: new Date(c.eta),
    weather: toWeather(c.weather),
    factorLevels: c.factor_levels,
    level: c.level,
    loadRule: c.load_rule,
    reasons: c.reasons,
  };
}

function toRoute(r: WireRoute): Route {
  return {
    id: r.id,
    label: r.label,
    rank: r.rank,
    recommended: r.recommended,
    coordinates: r.geometry.coordinates,
    distanceMi: r.distance_mi,
    durationS: r.duration_s,
    arrivalAt: new Date(r.arrival_at),
    summary: {
      milesByLevel: r.summary.miles_by_level,
      avgRisk: r.summary.avg_risk,
      maxLevel: r.summary.max_level,
    },
    segments: r.segments.map((s) => ({
      fromMile: s.from_mile,
      toMile: s.to_mile,
      level: s.level,
      coordinates: s.geometry.coordinates,
    })),
    checkpoints: r.checkpoints.map(toCheckpoint),
  };
}

export function toPlan(p: WirePlan): Plan {
  return {
    planId: p.plan_id,
    generatedAt: new Date(p.generated_at),
    status: p.status,
    recommendedRouteId: p.recommended_route_id,
    reason: p.reason,
    warnings: p.warnings,
    routes: p.routes.map(toRoute),
  };
}

export function toHeatmap(h: WireHeatmap): Heatmap {
  return {
    planId: h.plan_id,
    baseTime: new Date(h.base_time),
    hours: h.hours,
    gridSpacingDeg: h.grid_spacing_deg,
    points: h.features,
  };
}

export function toGeocodeResults(g: WireGeocode): GeocodeResult[] {
  return g.results;
}
