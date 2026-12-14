"use client";
import { useEffect, useRef, type ReactNode } from "react";

// A centred dialog on a dimmed backdrop. Escape or a click outside closes it, unless it is locked.
// Close events from a popup opened inside this one are ignored, so only the inner one closes.
export function Modal({ open, title, onClose, children, locked = false, hideTitle = false }: { open: boolean; title: string; onClose: () => void; children: ReactNode; locked?: boolean; hideTitle?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current; if (!d) return;
    if (open && !d.open) {
      d.showModal();
      if (!d.querySelector("[autofocus]")) d.focus();
    }
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} tabIndex={-1} className="ap-modal" aria-label={title} onClose={(e) => { if (e.target === e.currentTarget && open) onClose(); }}
      onCancel={(e) => { if (e.target !== e.currentTarget) return; e.preventDefault(); if (!locked) onClose(); }}
      onClick={(e) => { if (!locked && e.target === ref.current) onClose(); }}>
      {open && <div className="ap-modal-in">{!hideTitle && <p className="ap-modal-title">{title}</p>}{children}</div>}
    </dialog>
  );
}
