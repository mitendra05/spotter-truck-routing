import { describe, expect, it } from "vitest";

import type { Heatmap, Plan } from "../api/types";
import { heatmapScaleFor, heatmapWeight, planBaseTime, planToGeoJSON } from "./layers";

function heatmapAt(lat: number, spacing = 0.35): Heatmap {
  return {
    planId: "pl_1",
    baseTime: new Date("2026-12-15T03:00:00Z"),
    hours: 49,
    gridSpacingDeg: spacing,
    points: {
      type: "FeatureCollection",
      features: [{ type: "Feature", geometry: { type: "Point", coordinates: [-95, lat] }, properties: {} }],
    },
  };
}

// Kernel sum on a regular grid, computed the way MapLibre's shader does it
// (val = weight * intensity * GAUSS_COEF * exp(-4.5 * (d / radius)^2)).
function densityOfUniformField(lat: number, spacing: number, zoom: number): number {
  const { radiusAtZ0, intensity } = heatmapScaleFor(heatmapAt(lat, spacing));
  const r = radiusAtZ0 * 2 ** zoom;
  const sx = ((spacing * 512) / 360) * 2 ** zoom;
  const sy = sx / Math.cos((lat * Math.PI) / 180);
  let sum = 0;
  for (let i = -15; i <= 15; i++)
    for (let j = -15; j <= 15; j++)
      sum += 0.3989422804014327 * Math.exp((-4.5 * ((i * sx) ** 2 + (j * sy) ** 2)) / r ** 2);
  return sum * intensity;
}

describe("heatmap scale", () => {
  it("makes a uniform field read back as its own weight at any zoom and latitude", () => {
    for (const lat of [25, 41, 50]) {
      for (const zoom of [3, 5, 9]) {
        expect(densityOfUniformField(lat, 0.35, zoom)).toBeCloseTo(1, 2);
      }
    }
  });

  it("matches the value verified in the browser at 41 N", () => {
    expect(heatmapScaleFor(heatmapAt(41)).intensity).toBeCloseTo(0.836, 3);
  });

  it("maps intensity 0..4 to weight 0..1 for the slider hour", () => {
    expect(heatmapWeight(7)).toEqual(["interpolate", ["linear"], ["get", "h7"], 0, 0, 4, 1]);
  });
});

describe("slider hours", () => {
  const plan = {
    planId: "pl_1",
    generatedAt: new Date("2026-12-14T10:00:00Z"),
    status: "recommended",
    recommendedRouteId: "r0",
    reason: "",
    warnings: [],
    routes: [
      {
        id: "r0",
        label: "Fastest",
        rank: 1,
        recommended: true,
        coordinates: [],
        distanceMi: 50,
        durationS: 3600,
        arrivalAt: new Date("2026-12-15T04:30:00Z"),
        summary: { milesByLevel: { LOW: 50, MODERATE: 0, HIGH: 0, SEVERE: 0, NO_TRAVEL: 0, UNKNOWN: 0 }, avgRisk: 0, maxLevel: "LOW" },
        segments: [],
        checkpoints: [
          { idx: 0, mile: 0, lat: 41, lon: -87, eta: new Date("2026-12-15T03:30:00Z"), weather: null, factorLevels: null, level: null, loadRule: null, reasons: [] },
          { idx: 1, mile: 50, lat: 41, lon: -88, eta: new Date("2026-12-15T05:15:00Z"), weather: null, factorLevels: null, level: "LOW", loadRule: null, reasons: [] },
        ],
      },
    ],
  } satisfies Plan;

  it("hour 0 is departure rounded down to the UTC hour (D-06)", () => {
    expect(planBaseTime(plan).toISOString()).toBe("2026-12-15T03:00:00.000Z");
  });

  it("checkpoints carry hours after hour 0 for the ETA ring", () => {
    const etaH = planToGeoJSON(plan)["checkpoints"]!.features.map((f) => f.properties?.["etaH"]);
    expect(etaH).toEqual([0.5, 2.25]);
  });
});
