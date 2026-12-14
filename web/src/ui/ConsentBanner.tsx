"use client";
import { useEffect, useState } from "react";
import { PillButton } from "./kit/PillButton";
import "./kit/pill-button.css";
import "./consent.css";

const KEY = "lagrange.notice";

export function ConsentBanner() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    try { setOpen(localStorage.getItem(KEY) === null); } catch { setOpen(true); }
  }, []);
  const choose = (value: "acknowledged") => {
    try { localStorage.setItem(KEY, value); } catch {}
    setOpen(false);
  };
  if (!open) return null;
  return (
    <section className="consent" aria-label="Storage notice">
      <p>
        Lagrange sets no cookies and runs no analytics. This browser keeps your team name and this
        answer, so your reviews stay linked. <a href="/cookies">Cookie policy</a>
      </p>
      <div className="consent-actions">
        <PillButton chip={false} onClick={() => choose("acknowledged")}>OK</PillButton>
      </div>
    </section>
  );
}
