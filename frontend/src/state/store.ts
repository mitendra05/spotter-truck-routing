import { create } from "zustand";

export const MAX_HOUR = 48;

interface MapUiState {
  selectedRouteId: string | null;
  hoveredRouteId: string | null;
  sliderHour: number;
  playing: boolean;
  selectRoute: (id: string | null) => void;
  hoverRoute: (id: string | null) => void;
  setSliderHour: (hour: number) => void;
  setPlaying: (playing: boolean) => void;
}

export const useStore = create<MapUiState>()((set) => ({
  selectedRouteId: null,
  hoveredRouteId: null,
  sliderHour: 0,
  playing: false,
  selectRoute: (id) => set({ selectedRouteId: id }),
  hoverRoute: (id) => set({ hoveredRouteId: id }),
  setSliderHour: (hour) => set({ sliderHour: Math.min(Math.max(Math.round(hour), 0), MAX_HOUR) }),
  setPlaying: (playing) => set({ playing }),
}));
