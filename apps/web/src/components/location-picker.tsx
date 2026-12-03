"use client";

import { Check, ChevronDown, type LucideIcon } from "lucide-react";
import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";

type Option = { value: string; label: string };

export function LocationPicker({ label, placeholder, options, value, icon: Icon, open, onOpenChange, onChange, disabled, searchable = true, savedLabel }: {
  label: string;
  placeholder: string;
  options: Option[];
  value: string;
  icon: LucideIcon;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onChange: (value: string) => void;
  disabled?: boolean;
  searchable?: boolean;
  savedLabel?: string;
}) {
  const id = useId();
  const trigger = useRef<HTMLButtonElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const results = useRef<HTMLUListElement>(null);
  const [query, setQuery] = useState("");
  const selected = options.find((item) => item.value === value);
  const displayed = selected?.value ? selected.label : savedLabel;
  const term = query.trim().toLocaleLowerCase();
  const visibleOptions = options.filter((item) => item.label.toLocaleLowerCase().includes(term));

  useEffect(() => {
    if (open) (searchable ? search.current : results.current?.querySelector("button"))?.focus();
  }, [open, searchable]);

  function close(restoreFocus = false) {
    if (restoreFocus) trigger.current?.focus({ preventScroll: true });
    setQuery("");
    onOpenChange(false);
  }

  function onKeyDown(event: KeyboardEvent) {
    if (!open) return;
    if (event.key === "Escape") {
      event.preventDefault();
      close(true);
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      const buttons = Array.from(results.current?.querySelectorAll("button") ?? []);
      if (!buttons.length) return;
      event.preventDefault();
      const current = buttons.indexOf(event.target as HTMLButtonElement);
      if (event.key === "ArrowUp" && current === 0 && searchable) {
        search.current?.focus();
      } else {
        const next = event.key === "ArrowDown" ? Math.min(current + 1, buttons.length - 1)
          : current < 0 ? buttons.length - 1 : current - 1;
        buttons[next]?.focus();
      }
    }
    if (event.key === "Enter" && event.target === search.current) {
      event.preventDefault();
      results.current?.querySelector("button")?.click();
    }
  }

  return (
    <div className="location-picker" onKeyDown={onKeyDown} onBlur={(event) => {
      if (open && !event.currentTarget.contains(event.relatedTarget)) close();
    }}>
      <span className="location-picker-label" id={`${id}-label`}>{label}</span>
      <button ref={trigger} type="button" className="location-picker-trigger" disabled={disabled}
        aria-labelledby={`${id}-label ${id}-value`} aria-expanded={open}
        aria-controls={open ? `${id}-choices` : undefined}
        onClick={() => open ? close() : onOpenChange(true)}>
        <Icon size={19} aria-hidden />
        <span id={`${id}-value`} data-placeholder={!displayed}>{displayed || placeholder}</span>
        <ChevronDown size={17} aria-hidden />
      </button>
      {open && (
        <div id={`${id}-choices`} className="location-picker-menu">
          {searchable && <input ref={search} type="search" className="location-picker-search"
            aria-label={`Search ${label.toLowerCase()}`}
            placeholder="Search" value={query} onChange={(event) => setQuery(event.target.value)} />}
          <ul ref={results} aria-label={`${label} choices`}>
            {visibleOptions.map((option) => (
              <li key={option.value}>
                <button type="button" aria-pressed={value === option.value} onClick={() => {
                  onChange(option.value);
                  close(true);
                }}>
                  <span>{option.label}</span>
                  {value === option.value && <Check size={17} aria-hidden />}
                </button>
              </li>
            ))}
          </ul>
          {!visibleOptions.length && <p className="location-picker-empty" role="status">No matches found.</p>}
        </div>
      )}
    </div>
  );
}
