import { useQuery } from "@tanstack/react-query";

import { type ApiError, fetchHeatmap } from "../api/client";
import type { Heatmap } from "../api/types";

/** Corridor forecast for a plan, fetched once in the background after the routes arrive. */
export function useHeatmap(planId: string | undefined) {
  return useQuery<Heatmap, ApiError>({
    queryKey: ["heatmap", planId],
    queryFn: ({ signal }) => fetchHeatmap(planId ?? "", signal),
    enabled: planId !== undefined,
    staleTime: Infinity,
    retry: (count, error) => error.code !== "plan_expired" && count < 1,
  });
}
