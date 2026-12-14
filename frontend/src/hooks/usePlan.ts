import { useMutation } from "@tanstack/react-query";

import { type ApiError, fetchPlan } from "../api/client";
import type { Plan, PlanRequest } from "../api/types";
import { useStore } from "../state/store";

export function usePlan() {
  const selectRoute = useStore((s) => s.selectRoute);
  return useMutation<Plan, ApiError, PlanRequest>({
    mutationFn: (req) => fetchPlan(req),
    onSuccess: (plan) => selectRoute(plan.recommendedRouteId),
  });
}
