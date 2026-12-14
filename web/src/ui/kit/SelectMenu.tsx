"use client";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";

// A dropdown in the floating-menu style: a pill trigger, then a white rounded panel with a soft shadow,
// roomy rows that highlight on hover, an optional icon on the left and a badge or hint on the right,
// and an optional divider before a row. Keyboard: arrows, Home/End, Enter/Space, Escape, type to jump.
// `searchable` adds a search field at the top of the panel that filters by label and hint.
export type MenuOption = { value: string; label: string; hint?: string; icon?: ReactNode; badge?: ReactNode; dividerBefore?: boolean };

const fold = (s: string) => s.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, " ").trim();

export function SelectMenu({ value, options, onChange, placeholder = "Choose", label, id, searchable = false, searchPlaceholder = "Search", empty = "Nothing matches" }: {
  value: string; options: MenuOption[]; onChange: (value: string) => void; placeholder?: string; label: string; id?: string;
  searchable?: boolean; searchPlaceholder?: string; empty?: string;
}) {
  const auto = useId(); const baseId = id ?? auto;
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const q = fold(query);
  // Matches on the start of a word first (so "ab" finds Abuja before Gombe's state), then anywhere.
  const shown = !q ? options : [
    ...options.filter((o) => fold(`${o.label} ${o.hint ?? ""}`).split(" ").some((w) => w.startsWith(q)) || fold(o.label).startsWith(q)),
    ...options.filter((o) => !fold(`${o.label} ${o.hint ?? ""}`).split(" ").some((w) => w.startsWith(q)) && !fold(o.label).startsWith(q) && fold(`${o.label} ${o.hint ?? ""}`).includes(q)),
  ];
  const [active, setActive] = useState(() => Math.max(0, options.findIndex((o) => o.value === value)));
  const root = useRef<HTMLDivElement>(null), list = useRef<HTMLUListElement>(null), trigger = useRef<HTMLButtonElement>(null), search = useRef<HTMLInputElement>(null);
  const typed = useRef({ text: "", at: 0 });
  const current = options.find((o) => o.value === value);

  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", away);
    (searchable ? search.current : list.current)?.focus();
    return () => document.removeEventListener("pointerdown", away);
  }, [open, searchable]);
  useEffect(() => { if (open) list.current?.querySelector(`[data-i="${active}"]`)?.scrollIntoView({ block: "nearest" }); }, [active, open]);

  const choose = (i: number) => { const o = shown[i]; if (!o) return; onChange(o.value); setOpen(false); setQuery(""); trigger.current?.focus(); };
  const openAt = () => { setQuery(""); setActive(Math.max(0, options.findIndex((o) => o.value === value))); setOpen(true); };

  function onKey(e: React.KeyboardEvent) {
    const last = shown.length - 1;
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(last, a + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
    else if (!searchable && e.key === "Home") { e.preventDefault(); setActive(0); }
    else if (!searchable && e.key === "End") { e.preventDefault(); setActive(last); }
    else if (e.key === "Enter" || (!searchable && e.key === " ")) { e.preventDefault(); choose(active); }
    else if (e.key === "Escape" || e.key === "Tab") { setOpen(false); if (e.key === "Escape") trigger.current?.focus(); }
    else if (!searchable && e.key.length === 1) {
      const now = Date.now(), t = typed.current;
      t.text = now - t.at < 700 ? t.text + e.key.toLowerCase() : e.key.toLowerCase(); t.at = now;
      const hit = options.findIndex((o) => o.label.toLowerCase().startsWith(t.text));
      if (hit >= 0) setActive(hit);
    }
  }

  const rows = (
    <ul ref={list} id={`${baseId}-list`} className={searchable ? "sm-list" : "sm-panel"} role="listbox" tabIndex={-1} aria-label={label}
      aria-activedescendant={shown.length ? `${baseId}-o${active}` : undefined} onKeyDown={searchable ? undefined : onKey}>
      {shown.map((o, i) => (
        <li key={o.value} id={`${baseId}-o${i}`} data-i={i} role="option" aria-selected={o.value === value}
          className={`sm-row${i === active ? " is-active" : ""}${o.dividerBefore && !q ? " has-divider" : ""}`}
          onPointerMove={() => setActive(i)} onClick={() => choose(i)}>
          {o.icon && <span className="sm-icon" aria-hidden="true">{o.icon}</span>}
          <span className="sm-label">{o.label}</span>
          {o.badge ? <span className="sm-badge">{o.badge}</span> : o.hint ? <span className="sm-hint">{o.hint}</span> : null}
        </li>
      ))}
      {!shown.length && <li className="sm-empty" role="presentation">{empty}</li>}
    </ul>
  );

  return (
    <div className="sm" ref={root} data-open={open}>
      <button ref={trigger} type="button" id={baseId} className="sm-trigger" aria-haspopup="listbox" aria-expanded={open} aria-controls={`${baseId}-list`} aria-label={`${label}: ${current?.label ?? placeholder}`}
        onClick={() => (open ? setOpen(false) : openAt())}
        onKeyDown={(e) => { if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); openAt(); } }}>
        {current?.icon && <span className="sm-icon" aria-hidden="true">{current.icon}</span>}
        <span className={current ? "sm-value" : "sm-placeholder"}>{current?.label ?? placeholder}</span>
        <svg className="sm-caret" viewBox="0 0 256 256" aria-hidden="true"><path d="M216.49,104.49l-80,80a12,12,0,0,1-17,0l-80-80a12,12,0,0,1,17-17L128,159l71.51-71.52a12,12,0,0,1,17,17Z" /></svg>
      </button>
      {open && (searchable ? (
        <div className="sm-panel sm-panel-search">
          <div className="sm-search">
            <svg viewBox="0 0 256 256" aria-hidden="true"><path d="M232.49,215.51,185,168a92.12,92.12,0,1,0-17,17l47.53,47.54a12,12,0,0,0,17-17ZM44,112a68,68,0,1,1,68,68A68.08,68.08,0,0,1,44,112Z" /></svg>
            <input ref={search} type="search" value={query} placeholder={searchPlaceholder} aria-label={`Search ${label.toLowerCase()}`} aria-controls={`${baseId}-list`}
              aria-activedescendant={shown.length ? `${baseId}-o${active}` : undefined} autoComplete="off" enterKeyHint="go"
              onChange={(e) => { setQuery(e.target.value); setActive(0); }} onKeyDown={onKey} />
          </div>
          {rows}
        </div>
      ) : rows)}
    </div>
  );
}
