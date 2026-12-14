import { useId, useState } from "react";

import type { Place } from "../api/types";
import { useGeocode } from "../hooks/useGeocode";

interface Props {
  label: string;
  value: Place | null;
  onChange: (place: Place | null) => void;
  placeholder: string;
}

export function PlaceInput({ label, value, onChange, placeholder }: Props) {
  const id = useId();
  const listId = `${id}-list`;
  const [text, setText] = useState(value?.label ?? "");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const { data: results = [], isFetching, isError } = useGeocode(value ? "" : text);
  const showList = open && !value && text.trim().length >= 2;

  const choose = (index: number) => {
    const hit = results[index];
    if (!hit) return;
    onChange({ label: hit.label, lat: hit.lat, lon: hit.lon });
    setText(hit.label);
    setOpen(false);
  };

  return (
    <div className="field place-input">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="text"
        autoComplete="off"
        role="combobox"
        aria-expanded={showList}
        aria-controls={listId}
        aria-autocomplete="list"
        placeholder={placeholder}
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          setActive(0);
          setOpen(true);
          if (value) onChange(null);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => window.setTimeout(() => setOpen(false), 120)}
        onKeyDown={(e) => {
          if (!showList) return;
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setActive((i) => Math.min(i + 1, results.length - 1));
          } else if (e.key === "ArrowUp") {
            e.preventDefault();
            setActive((i) => Math.max(i - 1, 0));
          } else if (e.key === "Enter" && results.length > 0) {
            e.preventDefault();
            choose(active);
          } else if (e.key === "Escape") {
            setOpen(false);
          }
        }}
      />
      {showList && (
        <ul id={listId} className="suggestions" role="listbox">
          {results.map((r, i) => (
            <li
              key={`${r.label}-${r.lat}-${r.lon}`}
              role="option"
              aria-selected={i === active}
              className={i === active ? "active" : undefined}
              onMouseDown={(e) => {
                e.preventDefault();
                choose(i);
              }}
              onMouseEnter={() => setActive(i)}
            >
              {r.label}
            </li>
          ))}
          {results.length === 0 && (
            <li className="muted" aria-disabled="true">
              {isError ? "Search is unavailable." : isFetching ? "Searching…" : "No matches."}
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
