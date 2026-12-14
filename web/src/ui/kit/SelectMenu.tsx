"use client";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";

// A dropdown in the floating-menu style: a pill trigger, then a white rounded panel with a soft shadow,
// roomy rows that highlight on hover, an optional icon on the left and a badge or hint on the right,
// and an optional divider before a row. Keyboard: arrows, Home/End, Enter/Space, Escape, type to jump.
export type MenuOption = { value: string; label: string; hint?: string; icon?: ReactNode; badge?: ReactNode; dividerBefore?: boolean };

export function SelectMenu({ value, options, onChange, placeholder = "Choose", label, id }: {
  value: string; options: MenuOption[]; onChange: (value: string) => void; placeholder?: string; label: string; id?: string;
}) {
  const auto = useId(); const baseId = id ?? auto;
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(() => Math.max(0, options.findIndex((o) => o.value === value)));
  const root = useRef<HTMLDivElement>(null), list = useRef<HTMLUListElement>(null), trigger = useRef<HTMLButtonElement>(null);
  const typed = useRef({ text: "", at: 0 });
  const current = options.find((o) => o.value === value);

  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => { if (!root.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("pointerdown", away);
    list.current?.focus();
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);
  useEffect(() => { if (open) list.current?.querySelector(`[data-i="${active}"]`)?.scrollIntoView({ block: "nearest" }); }, [active, open]);

  const choose = (i: number) => { onChange(options[i].value); setOpen(false); trigger.current?.focus(); };
  const openAt = () => { setActive(Math.max(0, options.findIndex((o) => o.value === value))); setOpen(true); };

  function onListKey(e: React.KeyboardEvent) {
    const last = options.length - 1;
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(last, a + 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(0, a - 1)); }
    else if (e.key === "Home") { e.preventDefault(); setActive(0); }
    else if (e.key === "End") { e.preventDefault(); setActive(last); }
    else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(active); }
    else if (e.key === "Escape" || e.key === "Tab") { setOpen(false); if (e.key === "Escape") trigger.current?.focus(); }
    else if (e.key.length === 1) {
      const now = Date.now(), t = typed.current;
      t.text = now - t.at < 700 ? t.text + e.key.toLowerCase() : e.key.toLowerCase(); t.at = now;
      const hit = options.findIndex((o) => o.label.toLowerCase().startsWith(t.text));
      if (hit >= 0) setActive(hit);
    }
  }

  return (
    <div className="sm" ref={root} data-open={open}>
      <button ref={trigger} type="button" id={baseId} className="sm-trigger" aria-haspopup="listbox" aria-expanded={open} aria-controls={`${baseId}-list`} aria-label={`${label}: ${current?.label ?? placeholder}`}
        onClick={() => (open ? setOpen(false) : openAt())}
        onKeyDown={(e) => { if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); openAt(); } }}>
        {current?.icon && <span className="sm-icon" aria-hidden="true">{current.icon}</span>}
        <span className={current ? "sm-value" : "sm-placeholder"}>{current?.label ?? placeholder}</span>
        <svg className="sm-caret" viewBox="0 0 256 256" aria-hidden="true"><path d="M216.49,104.49l-80,80a12,12,0,0,1-17,0l-80-80a12,12,0,0,1,17-17L128,159l71.51-71.52a12,12,0,0,1,17,17Z" /></svg>
      </button>
      {open && (
        <ul ref={list} id={`${baseId}-list`} className="sm-panel" role="listbox" tabIndex={-1} aria-label={label} aria-activedescendant={`${baseId}-o${active}`} onKeyDown={onListKey}>
          {options.map((o, i) => (
            <li key={o.value} id={`${baseId}-o${i}`} data-i={i} role="option" aria-selected={o.value === value}
              className={`sm-row${i === active ? " is-active" : ""}${o.dividerBefore ? " has-divider" : ""}`}
              onPointerMove={() => setActive(i)} onClick={() => choose(i)}>
              {o.icon && <span className="sm-icon" aria-hidden="true">{o.icon}</span>}
              <span className="sm-label">{o.label}</span>
              {o.badge ? <span className="sm-badge">{o.badge}</span> : o.hint ? <span className="sm-hint">{o.hint}</span> : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
