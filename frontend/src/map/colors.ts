import type { LevelKey } from "../api/types";

// docs/05-FRONTEND.md "Risk colours", shared by map, cards and legend.
export const LEVEL_COLORS: Record<LevelKey, string> = {
  LOW: "#2E9E5B",
  MODERATE: "#E3B505",
  HIGH: "#F07B22",
  SEVERE: "#D62828",
  NO_TRAVEL: "#6A0DAD",
  UNKNOWN: "#9AA0A6",
};
