import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { type ApiError, fetchGeocode } from "../api/client";
import type { GeocodeResult } from "../api/types";

const DEBOUNCE_MS = 250;
const MIN_CHARS = 2;

function useDebounced(value: string, delayMs: number): string {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delayMs);
    return () => window.clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}

/** Place suggestions, debounced 250 ms; React Query aborts superseded requests. */
export function useGeocode(text: string) {
  const query = useDebounced(text.trim(), DEBOUNCE_MS);
  return useQuery<GeocodeResult[], ApiError>({
    queryKey: ["geocode", query.toLowerCase()],
    queryFn: ({ signal }) => fetchGeocode(query, signal),
    enabled: query.length >= MIN_CHARS,
    staleTime: 24 * 60 * 60 * 1000,
    retry: false,
  });
}
