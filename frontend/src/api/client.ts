// HTTP calls to our Django API. The ORS key never reaches the browser (CLAUDE.md rule 7).

import { toGeocodeResults, toHeatmap, toPlan, toWirePlanRequest } from "./mappers";
import type {
  GeocodeResult,
  Heatmap,
  Plan,
  PlanRequest,
  WireError,
  WireGeocode,
  WireHeatmap,
  WirePlan,
} from "./types";

// Production sets VITE_API_BASE_URL; in dev "/api" goes through the Vite proxy to Django.
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(/\/$/, "");

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

function isWireError(body: unknown): body is WireError {
  if (typeof body !== "object" || body === null || !("error" in body)) return false;
  const error = (body as { error: unknown }).error;
  return typeof error === "object" && error !== null && "code" in error && "message" in error;
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { Accept: "application/json", ...init.headers },
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new ApiError("network_error", "Cannot reach the routing server.", 0);
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (isWireError(body)) {
      throw new ApiError(body.error.code, body.error.message, response.status);
    }
    throw new ApiError("http_error", `Server error (HTTP ${response.status}).`, response.status);
  }
  return body as T;
}

export async function fetchPlan(req: PlanRequest, signal?: AbortSignal): Promise<Plan> {
  const wire = await request<WirePlan>("/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(toWirePlanRequest(req)),
    ...(signal ? { signal } : {}),
  });
  return toPlan(wire);
}

export async function fetchHeatmap(planId: string, signal?: AbortSignal): Promise<Heatmap> {
  const params = new URLSearchParams({ plan_id: planId });
  const wire = await request<WireHeatmap>(`/heatmap?${params.toString()}`, {
    method: "GET",
    ...(signal ? { signal } : {}),
  });
  return toHeatmap(wire);
}

export async function fetchGeocode(q: string, signal?: AbortSignal): Promise<GeocodeResult[]> {
  const params = new URLSearchParams({ q });
  const wire = await request<WireGeocode>(`/geocode?${params.toString()}`, {
    method: "GET",
    ...(signal ? { signal } : {}),
  });
  return toGeocodeResults(wire);
}
