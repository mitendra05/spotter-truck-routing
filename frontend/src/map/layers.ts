// Every map source and layer definition (docs/05-FRONTEND.md "Map layers").
// Selection and hover only change filters and paint properties; data is set once per plan.

import type {
  DataDrivenPropertyValueSpecification,
  ExpressionSpecification,
  FilterSpecification,
} from "@maplibre/maplibre-gl-style-spec";
import type { FeatureCollection } from "geojson";
import type { AddLayerObject, Map as MapLibreMap } from "maplibre-gl";

import { LEVEL_KEYS, type Plan } from "../api/types";
import { LEVEL_COLORS } from "./colors";

export const SOURCE_ROUTES = "routes";
export const SOURCE_SEGMENTS = "segments";
export const SOURCE_CHECKPOINTS = "checkpoints";

export const LAYER_CASING = "routes-casing";
export const LAYER_DIM = "routes-dim";
export const LAYER_RISK = "routes-risk";
export const LAYER_CHECKPOINTS = "checkpoints";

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

export const SOURCES = [SOURCE_ROUTES, SOURCE_SEGMENTS, SOURCE_CHECKPOINTS];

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
];

export function planToGeoJSON(plan: Plan): Record<string, FeatureCollection> {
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
          properties: { routeId: r.id, idx: c.idx, level: c.level ?? "UNKNOWN" },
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
}
