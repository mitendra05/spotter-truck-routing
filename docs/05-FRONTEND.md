# 05 · Frontend (the other 40%)

React 18 + Vite + TypeScript strict + MapLibre GL JS + TanStack Query. Basemap: OpenFreeMap `liberty` style (free, no key).

## Layout (desktop first, works at 1280 × 720 for the Loom)

```
┌────────────────────────────┬───────────────────────────────────────────────┐
│ SIDEBAR (380 px)           │ MAP                                           │
│ Trip form                  │  routes (risk-coloured), checkpoints,          │
│  Origin      [autocomplete]│  heatmap under routes                          │
│  Destination [autocomplete]│                                               │
│  Departure   [datetime]    │                          ┌─ Legend ─────────┐ │
│  Load (lb)   [42000]       │                          │ L M H S NT       │ │
│  Interval    (10)(25)(50)  │                          └──────────────────┘ │
│  [ Plan route ]            │                                               │
│ ─────────────────────────  │                                               │
│ ✅ Recommended: Via Joliet │ ┌─ Forecast ──────────────────────────────┐   │
│    "0 Severe mi vs 42..."  │ │ ▶  ●────────────────── +14 h  Tue 5 PM │   │
│ Route cards ×3             │ └─────────────────────────────────────────┘   │
│  label · mi · h · avg risk │                                               │
│  stacked bar of miles/level│                                               │
└────────────────────────────┴───────────────────────────────────────────────┘
```

## Components (`src/`)

```
api/          client.ts, mappers.ts (snake ↔ camel), types.ts
hooks/        usePlan.ts, useHeatmap.ts, useGeocode.ts
components/   TripForm, PlaceInput, IntervalToggle, RecommendationBanner,
              RouteCard, RiskBar, Legend, ForecastSlider, CheckpointPopup, ErrorToast
map/          MapView.tsx, layers.ts (all layer + source definitions), fitBounds.ts, colors.ts
state/        store.ts (Zustand: selectedRouteId, hoveredRouteId, sliderHour, playing)
```

## Risk colours (shared by map, cards, legend)

| Level | Hex |
|---|---|
| LOW | `#2E9E5B` |
| MODERATE | `#E3B505` |
| HIGH | `#F07B22` |
| SEVERE | `#D62828` |
| NO_TRAVEL | `#6A0DAD` |
| UNKNOWN | `#9AA0A6` |

## Map layers (bottom → top)

1. `heatmap` (MapLibre `heatmap` layer) from the heatmap source
2. `routes-casing`: grey 9 px line for all routes
3. `routes-risk`: per-segment line coloured by `level` (segments as separate features, `line-color` match on `level`)
4. `routes-dim`: non-selected routes at 35% opacity
5. `checkpoints`: circle layer, colour by level, radius 5 (7 when the route is selected)
6. `checkpoint-eta-active`: ring on checkpoints whose ETA is within ±30 min of the slider time, which visually ties the slider to the trip

Click a route card or a line to select it. Hover a checkpoint for a popup: mile, ETA (local time), wind/gust, rain, snow, temp, level, reasons, load rule.

## Heatmap performance (the core of "smoothness")

**Rule: the slider never refetches and never calls `setData`.**

- The heatmap GeoJSON is loaded **once** with `h0..h48` on every feature.
- Slider change → one call:
  ```ts
  map.setPaintProperty('heatmap', 'heatmap-weight',
    ['interpolate', ['linear'], ['get', `h${hour}`], 0, 0, 4, 1]);
  ```
  That is a GPU-side re-evaluation, with no data upload and no React re-render of the map.
- Slider state lives in Zustand. `MapView` subscribes outside React render (`useStore.subscribe`) and calls `setPaintProperty` inside `requestAnimationFrame`, so dragging stays at 60 fps.
- `heatmap-radius` interpolates by zoom (z4: 18 px → z9: 60 px) so the corridor reads as continuous at every zoom.
- `heatmap-color`: transparent → green → yellow → orange → red → purple, aligned to the level colours.
- **Play button:** steps 1 h every 400 ms and loops at 48.
- ≤ 400 points × 49 values, roughly 120 KB gzipped.

## Other performance rules

- Map instance created once (`useRef`). Sources are updated via `setData` only when a **new plan** arrives.
- Route lines simplified server-side. Checkpoints ≤ ~150 per route at 10 mi.
- `fitBounds` to all routes with 60 px padding after each plan.
- Autocomplete debounced 250 ms and cancelled with `AbortController`.
- Plan request shows a skeleton on the cards and a thin progress bar on the map. Errors show as a toast with the server message.

## Accessibility and polish (cheap wins)

- Risk is never colour-only: cards show labels ("42 mi Severe") and the legend has text.
- Departure input defaults to the next full hour, local time. It is sent as UTC.
- Times in popups show the driver's local time with the zone abbreviation.
