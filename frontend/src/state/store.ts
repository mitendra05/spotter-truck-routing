import { create } from "zustand";

interface MapUiState {
  selectedRouteId: string | null;
  hoveredRouteId: string | null;
  selectRoute: (id: string | null) => void;
  hoverRoute: (id: string | null) => void;
}

export const useStore = create<MapUiState>()((set) => ({
  selectedRouteId: null,
  hoveredRouteId: null,
  selectRoute: (id) => set({ selectedRouteId: id }),
  hoverRoute: (id) => set({ hoveredRouteId: id }),
}));
