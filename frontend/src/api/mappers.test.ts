import { describe, expect, it } from "vitest";

import { toPlan, toWirePlanRequest } from "./mappers";
import type { WirePlan } from "./types";

const wire: WirePlan = {
  plan_id: "pl_1",
  generated_at: "2026-12-14T10:30:00Z",
  status: "recommended",
  recommended_route_id: "r1",
  reason: "0 Severe miles vs 42 on Fastest.",
  warnings: [],
  routes: [
    {
      id: "r1",
      label: "Via Joliet",
      rank: 1,
      recommended: true,
      geometry: { type: "LineString", coordinates: [[-87.6, 41.8], [-88.0, 41.5]] },
      distance_mi: 46.1,
      duration_s: 3600,
      arrival_at: "2026-12-15T04:30:00Z",
      summary: {
        miles_by_level: { LOW: 46.1, MODERATE: 0, HIGH: 0, SEVERE: 0, NO_TRAVEL: 0, UNKNOWN: 0 },
        avg_risk: 0,
        max_level: "LOW",
      },
      segments: [
        {
          from_mile: 0,
          to_mile: 46.1,
          level: "LOW",
          geometry: { type: "LineString", coordinates: [[-87.6, 41.8], [-88.0, 41.5]] },
        },
      ],
      checkpoints: [
        {
          idx: 0,
          mile: 0,
          lat: 41.8,
          lon: -87.6,
          eta: "2026-12-15T03:30:00Z",
          weather: {
            wind_mph: 38,
            gust_mph: null,
            rain_in_hr: 0,
            snow_in_hr: 0.2,
            temp_f: 28.1,
            weather_code: 71,
          },
          factor_levels: { wind: "HIGH", rain: "LOW", snow: "LOW" },
          level: "SEVERE",
          load_rule: "wind_35_44_load_over_40k",
          reasons: ["wind HIGH 38 mph"],
        },
        {
          idx: 1,
          mile: 46.1,
          lat: 41.5,
          lon: -88.0,
          eta: "2026-12-15T04:30:00Z",
          weather: null,
          factor_levels: null,
          level: null,
          load_rule: null,
          reasons: ["beyond_forecast"],
        },
      ],
    },
  ],
};

describe("toPlan", () => {
  const plan = toPlan(wire);
  const route = plan.routes[0]!;

  it("maps top-level fields to camelCase", () => {
    expect(plan.planId).toBe("pl_1");
    expect(plan.recommendedRouteId).toBe("r1");
    expect(plan.generatedAt.toISOString()).toBe("2026-12-14T10:30:00.000Z");
  });

  it("maps routes, segments and summary", () => {
    expect(route.distanceMi).toBe(46.1);
    expect(route.durationS).toBe(3600);
    expect(route.coordinates).toHaveLength(2);
    expect(route.summary.milesByLevel.LOW).toBe(46.1);
    expect(route.segments[0]).toMatchObject({ fromMile: 0, toMile: 46.1, level: "LOW" });
    expect(route.segments[0]!.coordinates).toHaveLength(2);
  });

  it("maps checkpoint weather, load rule and missing forecast", () => {
    const [first, second] = route.checkpoints;
    expect(first!.weather).toEqual({
      windMph: 38,
      gustMph: null,
      rainInHr: 0,
      snowInHr: 0.2,
      tempF: 28.1,
      weatherCode: 71,
    });
    expect(first!.loadRule).toBe("wind_35_44_load_over_40k");
    expect(first!.eta).toBeInstanceOf(Date);
    expect(second!.weather).toBeNull();
    expect(second!.level).toBeNull();
    expect(second!.reasons).toEqual(["beyond_forecast"]);
  });
});

describe("toWirePlanRequest", () => {
  it("sends snake_case and UTC without milliseconds", () => {
    const body = toWirePlanRequest({
      origin: { label: "Chicago", lat: 41.88, lon: -87.63 },
      destination: { label: "Denver", lat: 39.74, lon: -104.99 },
      departureAt: new Date("2026-12-15T03:30:00.000Z"),
      loadLb: 42000,
      intervalMi: 25,
    });
    expect(body).toEqual({
      origin: { label: "Chicago", lat: 41.88, lon: -87.63 },
      destination: { label: "Denver", lat: 39.74, lon: -104.99 },
      departure_at: "2026-12-15T03:30:00Z",
      load_lb: 42000,
      interval_mi: 25,
    });
  });
});
