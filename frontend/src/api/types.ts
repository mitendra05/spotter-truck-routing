// App-side types (camelCase) and the wire types they are mapped from (snake_case).
// Wire types mirror docs/04-API-SPEC.md exactly; only src/api/mappers.ts touches them.

import type { FeatureCollection, Point } from "geojson";

export const RISK_LEVELS = ["LOW", "MODERATE", "HIGH", "SEVERE", "NO_TRAVEL"] as const;
export type RiskLevel = (typeof RISK_LEVELS)[number];
export type LevelKey = RiskLevel | "UNKNOWN";
export const LEVEL_KEYS: readonly LevelKey[] = [...RISK_LEVELS, "UNKNOWN"];

export type Interval = 10 | 25 | 50;
export type PlanStatus = "recommended" | "no_safe_route";

export type LngLat = [number, number];

export interface Place {
  label: string;
  lat: number;
  lon: number;
}

export interface PlanRequest {
  origin: Place;
  destination: Place;
  departureAt: Date;
  loadLb: number;
  intervalMi: Interval;
}

export interface Weather {
  windMph: number;
  gustMph: number | null;
  rainInHr: number;
  snowInHr: number;
  tempF: number | null;
  weatherCode: number | null;
}

export interface FactorLevels {
  wind: RiskLevel;
  rain: RiskLevel;
  snow: RiskLevel;
}

export interface Checkpoint {
  idx: number;
  mile: number;
  lat: number;
  lon: number;
  eta: Date;
  weather: Weather | null;
  factorLevels: FactorLevels | null;
  level: RiskLevel | null;
  loadRule: string | null;
  reasons: string[];
}

export interface Segment {
  fromMile: number;
  toMile: number;
  level: LevelKey;
  coordinates: LngLat[];
}

export interface RouteSummary {
  milesByLevel: Record<LevelKey, number>;
  avgRisk: number | null;
  maxLevel: RiskLevel | null;
}

export interface Route {
  id: string;
  label: string;
  rank: number;
  recommended: boolean;
  coordinates: LngLat[];
  distanceMi: number;
  durationS: number;
  arrivalAt: Date;
  summary: RouteSummary;
  segments: Segment[];
  checkpoints: Checkpoint[];
}

export interface Plan {
  planId: string;
  generatedAt: Date;
  status: PlanStatus;
  recommendedRouteId: string;
  reason: string;
  warnings: string[];
  routes: Route[];
}

/** Corridor forecast: each point has h0..h48, a 0 to 4 risk intensity per hour. */
export type HeatmapPoints = FeatureCollection<Point, Record<string, number>>;

export interface Heatmap {
  planId: string;
  baseTime: Date;
  hours: number;
  gridSpacingDeg: number;
  points: HeatmapPoints;
}

export interface GeocodeResult {
  label: string;
  lat: number;
  lon: number;
}

// --- wire format -----------------------------------------------------------------------------

export interface WireLineString {
  type: "LineString";
  coordinates: LngLat[];
}

export interface WirePlace {
  label: string;
  lat: number;
  lon: number;
}

export interface WirePlanRequest {
  origin: WirePlace;
  destination: WirePlace;
  departure_at: string;
  load_lb: number;
  interval_mi: Interval;
}

export interface WireWeather {
  wind_mph: number;
  gust_mph: number | null;
  rain_in_hr: number;
  snow_in_hr: number;
  temp_f: number | null;
  weather_code: number | null;
}

export interface WireCheckpoint {
  idx: number;
  mile: number;
  lat: number;
  lon: number;
  eta: string;
  weather: WireWeather | null;
  factor_levels: FactorLevels | null;
  level: RiskLevel | null;
  load_rule: string | null;
  reasons: string[];
}

export interface WireSegment {
  from_mile: number;
  to_mile: number;
  level: LevelKey;
  geometry: WireLineString;
}

export interface WireRoute {
  id: string;
  label: string;
  rank: number;
  recommended: boolean;
  geometry: WireLineString;
  distance_mi: number;
  duration_s: number;
  arrival_at: string;
  summary: {
    miles_by_level: Record<LevelKey, number>;
    avg_risk: number | null;
    max_level: RiskLevel | null;
  };
  segments: WireSegment[];
  checkpoints: WireCheckpoint[];
}

export interface WirePlan {
  plan_id: string;
  generated_at: string;
  status: PlanStatus;
  recommended_route_id: string;
  reason: string;
  warnings: string[];
  routes: WireRoute[];
}

export interface WireHeatmap {
  plan_id: string;
  base_time: string;
  hours: number;
  grid_spacing_deg: number;
  features: HeatmapPoints;
}

export interface WireGeocode {
  results: GeocodeResult[];
}

export interface WireError {
  error: { code: string; message: string };
}
