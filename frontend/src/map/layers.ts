// Every map source and layer definition (docs/05-FRONTEND.md "Map layers").
// Selection and hover only change filters and paint properties; data is set once per plan.

import type {
  DataDrivenPropertyValueSpecification,
  ExpressionSpecification,
  FilterSpecification,
} from "@maplibre/maplibre-gl-style-spec";
import type { FeatureCollection } from "geojson";
import type { AddLayerObject, Map as MapLibreMap } from "maplibre-gl";

import { type Heatmap, LEVEL_KEYS, type Plan } from "../api/types";
import { LEVEL_COLORS } from "./colors";

export const SOURCE_ROUTES = "routes";
export const SOURCE_SEGMENTS = "segments";
export const SOURCE_CHECKPOINTS = "checkpoints";
export const SOURCE_HEATMAP = "heatmap";

export const LAYER_CASING = "routes-casing";
export const LAYER_DIM = "routes-dim";
export const LAYER_RISK = "routes-risk";
export const LAYER_CHECKPOINTS = "checkpoints";
export const LAYER_ETA_RING = "checkpoint-eta-active";
export const LAYER_HEATMAP = "heatmap";

export const ROUTE_LINE_LAYERS = [LAYER_CASING, LAYER_DIM, LAYER_RISK];

const NONE = "__none__";

const levelColor = [
  "match",
  ["get", "level"],
  ...LEVEL_KEYS.flatMap((k) => [k, LEVEL_COLORS[k]]),
  LEVEL_COLORS.UNKNOWN,
] as unknown as ExpressionSpecification; // built from a list, so TS cannot see the tuple shape

const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };

function isRoute(id: string): ExpressionSpecification {
  return ["==", ["get", "routeId"], id];
}

function byRoute(
  test: ExpressionSpecification,
  yes: number,
  no: number,
): DataDrivenPropertyValueSpecification<number> {
  return ["case", test, yes, no];
}

export const SOURCES = [SOURCE_ROUTES, SOURCE_SEGMENTS, SOURCE_CHECKPOINTS, SOURCE_HEATMAP];

// --- heatmap ---------------------------------------------------------------------------------

const GAUSS_COEF = 0.3989422804014327; // MapLibre's heatmap kernel peak (sigma = radius / 3)
const RADIUS_PER_ROW = 1.8; // kernel radius in grid rows; keeps a uniform field flat (D-22)
const ETA_WINDOW_H = 0.5; // ring checkpoints within +-30 min of the slider time

/** Weight 0..1 from the hour's 0 to 4 intensity. The slider swaps only this expression. */
export function heatmapWeight(hour: number): DataDrivenPropertyValueSpecification<number> {
  return ["interpolate", ["linear"], ["get", `h${hour}`], 0, 0, 4, 1];
}

// Density equals weight (see heatmapScale), so these stops sit on the level boundaries:
// intensity 1 = 0.25 Moderate, 2 = 0.5 High, 3 = 0.75 Severe, 4 = 1 No Travel.
const HEATMAP_COLOR: ExpressionSpecification = [
  "interpolate",
  ["linear"],
  ["heatmap-density"],
  0,
  "rgba(46, 158, 91, 0)",
  0.03,
  "rgba(46, 158, 91, 0.18)",
  0.24,
  "rgba(46, 158, 91, 0.4)",
  0.26,
  "rgba(227, 181, 5, 0.55)",
  0.49,
  "rgba(227, 181, 5, 0.6)",
  0.51,
  "rgba(240, 123, 34, 0.65)",
  0.74,
  "rgba(240, 123, 34, 0.7)",
  0.76,
  "rgba(214, 40, 40, 0.72)",
  0.99,
  "rgba(214, 40, 40, 0.75)",
  1,
  "rgba(106, 13, 173, 0.8)",
];

export const HEATMAP_LAYER: AddLayerObject = {
  id: LAYER_HEATMAP,
  type: "heatmap",
  source: SOURCE_HEATMAP,
  maxzoom: 12,
  paint: {
    "heatmap-weight": heatmapWeight(0),
    "heatmap-color": HEATMAP_COLOR,
    "heatmap-opacity": 0.85,
  },
};

export interface HeatmapScale {
  /** Kernel radius in px at zoom 0; it doubles with each zoom level. */
  radiusAtZ0: number;
  intensity: number;
}

/**
 * Size the kernel to the grid so the heatmap shows each point's value, not a pile-up of
 * neighbours: radius = 1.8 grid rows at every zoom, intensity = 1 / (kernel sum over the grid).
 */
export function heatmapScaleFor(heatmap: Heatmap): HeatmapScale {
  const lats = heatmap.points.features.map((f) => f.geometry.coordinates[1] ?? 0);
  const meanLat = lats.length ? lats.reduce((a, b) => a + b, 0) / lats.length : 40;
  const cosLat = Math.max(Math.cos((meanLat * Math.PI) / 180), 0.2);
  const colPxAtZ0 = (heatmap.gridSpacingDeg * 512) / 360; // MapLibre world is 512 px at z0
  const rowPxAtZ0 = colPxAtZ0 / cosLat; // Mercator stretches latitude
  const kernelSum = (GAUSS_COEF * 2 * Math.PI * (RADIUS_PER_ROW / 3) ** 2 * rowPxAtZ0) / colPxAtZ0;
  return { radiusAtZ0: RADIUS_PER_ROW * rowPxAtZ0, intensity: 1 / kernelSum };
}

export function heatmapScale(map: MapLibreMap, heatmap: Heatmap): void {
  const { radiusAtZ0, intensity } = heatmapScaleFor(heatmap);
  map.setPaintProperty(LAYER_HEATMAP, "heatmap-radius", [
    "interpolate",
    ["exponential", 2],
    ["zoom"],
    0,
    radiusAtZ0,
    12,
    radiusAtZ0 * 2 ** 12,
  ]);
  map.setPaintProperty(LAYER_HEATMAP, "heatmap-intensity", intensity);
}

/** Slider moved: swap the weight expression and the ETA ring filter. No data upload. */
export function applyHour(map: MapLibreMap, hour: number): void {
  map.setPaintProperty(LAYER_HEATMAP, "heatmap-weight", heatmapWeight(hour));
  map.setFilter(LAYER_ETA_RING, [
    "<=",
    ["abs", ["-", ["get", "etaH"], hour]],
    ETA_WINDOW_H,
  ]);
}

/** Hour 0 of the slider: departure rounded down to the hour, in UTC (D-06), as the server does. */
export function planBaseTime(plan: Plan): Date {
  const first = plan.routes[0]?.checkpoints[0]?.eta ?? plan.generatedAt;
  const base = new Date(first);
  base.setUTCMinutes(0, 0, 0);
  return base;
}

export function emptyCollection(): FeatureCollection {
  return EMPTY;
}

// Bottom to top. Non-selected routes are dimmed underneath so the selected one is never hidden.
export const LAYERS: AddLayerObject[] = [
  {
    id: LAYER_CASING,
    type: "line",
    source: SOURCE_ROUTES,
    layout: { "line-join": "round", "line-cap": "round" },
    paint: { "line-color": "#5f6368", "line-width": 9, "line-opacity": 0.55 },
  },
  {
    id: LAYER_DIM,
    type: "line",
    source: SOURCE_SEGMENTS,
    filter: ["!=", ["get", "routeId"], NONE] satisfies FilterSpecification,
    layout: { "line-join": "round", "line-cap": "round" },
    paint: { "line-color": levelColor, "line-width": 5, "line-opacity": 0.35 },
  },
  {
    id: LAYER_RISK,
    type: "line",
    source: SOURCE_SEGMENTS,
    filter: isRoute(NONE),
    layout: { "line-join": "round", "line-cap": "round" },
    paint: { "line-color": levelColor, "line-width": 5 },
  },
  {
    id: LAYER_CHECKPOINTS,
    type: "circle",
    source: SOURCE_CHECKPOINTS,
    paint: {
      "circle-color": levelColor,
      "circle-radius": 5,
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": 1.5,
    },
  },
  {
    id: LAYER_ETA_RING,
    type: "circle",
    source: SOURCE_CHECKPOINTS,
    filter: ["==", ["get", "etaH"], -1],
    paint: {
      "circle-radius": 11,
      "circle-color": "rgba(0, 0, 0, 0)",
      "circle-stroke-color": "#111827",
      "circle-stroke-width": 2.5,
    },
  },
];

export function planToGeoJSON(plan: Plan): Record<string, FeatureCollection> {
  const base = planBaseTime(plan).getTime();
  return {
    [SOURCE_ROUTES]: {
      type: "FeatureCollection",
      features: plan.routes.map((r) => ({
        type: "Feature",
        properties: { routeId: r.id },
        geometry: { type: "LineString", coordinates: r.coordinates },
      })),
    },
    [SOURCE_SEGMENTS]: {
      type: "FeatureCollection",
      features: plan.routes.flatMap((r) =>
        r.segments.map((s) => ({
          type: "Feature" as const,
          properties: { routeId: r.id, level: s.level },
          geometry: { type: "LineString" as const, coordinates: s.coordinates },
        })),
      ),
    },
    [SOURCE_CHECKPOINTS]: {
      type: "FeatureCollection",
      features: plan.routes.flatMap((r) =>
        r.checkpoints.map((c) => ({
          type: "Feature" as const,
          properties: {
            routeId: r.id,
            idx: c.idx,
            level: c.level ?? "UNKNOWN",
            etaH: (c.eta.getTime() - base) / 3_600_000,
          },
          geometry: { type: "Point" as const, coordinates: [c.lon, c.lat] },
        })),
      ),
    },
  };
}

/** Restyle for the selected / hovered route. Cheap: no data upload. */
export function applySelection(
  map: MapLibreMap,
  selectedId: string | null,
  hoveredId: string | null,
): void {
  const selected = selectedId ?? NONE;
  const hovered = hoveredId ?? NONE;
  const isSelected = isRoute(selected);
  map.setFilter(LAYER_RISK, isSelected);
  map.setFilter(LAYER_DIM, ["!", isSelected]);
  const casingWidth: DataDrivenPropertyValueSpecification<number> = [
    "case",
    isRoute(hovered),
    12,
    isSelected,
    10,
    8,
  ];
  map.setPaintProperty(LAYER_CASING, "line-width", casingWidth);
  map.setPaintProperty(LAYER_CASING, "line-opacity", byRoute(isSelected, 0.8, 0.35));
  map.setPaintProperty(LAYER_CHECKPOINTS, "circle-radius", byRoute(isSelected, 7, 5));
  map.setPaintProperty(LAYER_CHECKPOINTS, "circle-opacity", byRoute(isSelected, 1, 0.35));
  map.setPaintProperty(LAYER_CHECKPOINTS, "circle-stroke-opacity", byRoute(isSelected, 1, 0.35));
  map.setPaintProperty(LAYER_ETA_RING, "circle-stroke-opacity", byRoute(isSelected, 1, 0.3));
}
