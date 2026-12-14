import "maplibre-gl/dist/maplibre-gl.css";

import {
  type GeoJSONSource,
  Map as MapLibreMap,
  type MapLayerMouseEvent,
  NavigationControl,
  Popup,
  setWorkerUrl,
} from "maplibre-gl";
import maplibreWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useRef } from "react";
import { createRoot, type Root } from "react-dom/client";

import type { Plan } from "../api/types";
import { CheckpointPopup } from "../components/CheckpointPopup";
import { useStore } from "../state/store";
import { fitPlan } from "./fitBounds";
import {
  applySelection,
  emptyCollection,
  LAYER_CHECKPOINTS,
  LAYERS,
  planToGeoJSON,
  ROUTE_LINE_LAYERS,
  SOURCES,
} from "./layers";

// MapLibre finds its worker relative to its own module, which bundlers cannot follow; let Vite
// bundle the worker and pass its URL instead.
setWorkerUrl(maplibreWorkerUrl);

const STYLE_URL = "https://tiles.openfreemap.org/styles/liberty";
const US_CENTER: [number, number] = [-96, 39];

interface Props {
  plan: Plan | undefined;
  loading: boolean;
}

export function MapView({ plan, loading }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const readyRef = useRef(false);
  const planRef = useRef<Plan | undefined>(plan);

  // Create the map once.
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const map = new MapLibreMap({ container, style: STYLE_URL, center: US_CENTER, zoom: 3.4 });
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    mapRef.current = map;

    const popup = new Popup({ closeButton: false, closeOnClick: false, maxWidth: "280px" });
    const popupNode = document.createElement("div");
    const popupRoot: Root = createRoot(popupNode);
    popup.setDOMContent(popupNode);

    map.on("load", () => {
      for (const id of SOURCES) map.addSource(id, { type: "geojson", data: emptyCollection() });
      for (const layer of LAYERS) map.addLayer(layer);
      readyRef.current = true;
      const { selectedRouteId, hoveredRouteId } = useStore.getState();
      applySelection(map, selectedRouteId, hoveredRouteId);
      if (planRef.current) showPlan(map, planRef.current);
    });

    const routeIdOf = (e: MapLayerMouseEvent): string | null => {
      const id = e.features?.[0]?.properties?.["routeId"];
      return typeof id === "string" ? id : null;
    };
    map.on("click", ROUTE_LINE_LAYERS, (e) => useStore.getState().selectRoute(routeIdOf(e)));
    map.on("mousemove", ROUTE_LINE_LAYERS, (e) => {
      map.getCanvas().style.cursor = "pointer";
      useStore.getState().hoverRoute(routeIdOf(e));
    });
    map.on("mouseleave", ROUTE_LINE_LAYERS, () => {
      map.getCanvas().style.cursor = "";
      useStore.getState().hoverRoute(null);
    });

    map.on("mousemove", LAYER_CHECKPOINTS, (e) => {
      const props = e.features?.[0]?.properties;
      const route = planRef.current?.routes.find((r) => r.id === props?.["routeId"]);
      const checkpoint = route?.checkpoints.find((c) => c.idx === props?.["idx"]);
      if (!route || !checkpoint) return;
      map.getCanvas().style.cursor = "pointer";
      popupRoot.render(<CheckpointPopup routeLabel={route.label} checkpoint={checkpoint} />);
      popup.setLngLat([checkpoint.lon, checkpoint.lat]).addTo(map);
    });
    map.on("mouseleave", LAYER_CHECKPOINTS, () => {
      map.getCanvas().style.cursor = "";
      popup.remove();
    });

    // Selection changes restyle the map outside React render.
    const unsubscribe = useStore.subscribe((state, prev) => {
      if (!readyRef.current) return;
      if (
        state.selectedRouteId !== prev.selectedRouteId ||
        state.hoveredRouteId !== prev.hoveredRouteId
      ) {
        applySelection(map, state.selectedRouteId, state.hoveredRouteId);
      }
    });

    return () => {
      unsubscribe();
      readyRef.current = false;
      popup.remove();
      window.setTimeout(() => popupRoot.unmount(), 0);
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // New plan: upload its data once and frame it.
  useEffect(() => {
    planRef.current = plan;
    const map = mapRef.current;
    if (map && readyRef.current && plan) showPlan(map, plan);
  }, [plan]);

  return (
    <div className="map-wrap">
      <div ref={containerRef} className="map" />
      {loading && <div className="map-progress" aria-hidden="true" />}
    </div>
  );
}

function showPlan(map: MapLibreMap, plan: Plan): void {
  const data = planToGeoJSON(plan);
  for (const id of SOURCES) {
    const source = map.getSource<GeoJSONSource>(id);
    const collection = data[id];
    if (source && collection) void source.setData(collection);
  }
  fitPlan(map, plan);
}
