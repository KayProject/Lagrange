"use client";
import { ArrowSquareOutIcon, WarningCircleIcon } from "@phosphor-icons/react/dist/ssr";
import type { ReactNode } from "react";
import { longDate, type Amendment, type Refusal, type Segment, type Version } from "../api";
import { AppLoader } from "../app/AppLoader";
import { PillButton } from "../kit/PillButton";

const NOTE_HEADS = new Set(["Textual Amendments", "Commencement Information", "Modifications etc. (not altering text)", "Extent Information", "Marginal Citations", "Editorial Information"]);

// Statute wording, split into its paragraphs. The leading heading repeats the title, so it is dropped.
export function Statute({ text }: { text: string }) {
  const blocks = text.split(/\n{2,}/).map((b) => b.trim()).filter(Boolean);
  if (blocks[0]?.startsWith("#")) blocks.shift();
  return (
    <div className="statute">
      {blocks.map((b, i) =>
        NOTE_HEADS.has(b) ? <p key={i} className="statute-notes">{b[0] + b.slice(1).toLowerCase()}</p>
          : b.startsWith("#") ? <p key={i} className="statute-head">{b.replace(/^#+\s*/, "")}</p>
          : <p key={i}>{b}</p>,
      )}
    </div>
  );
}

export function SourceLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a className="src" href={href} target="_blank" rel="noreferrer">
      {children}
      <ArrowSquareOutIcon weight="bold" size={14} aria-hidden="true" />
    </a>
  );
}

export function VersionCard({ version }: { version: Version }) {
  return (
    <section className="vw-version" aria-label="Version in force">
      <p className="ap-label">Version in force</p>
      <p className="vw-version-head">
        From <strong>{longDate(version.valid_from)}</strong>
        {version.valid_until ? <> to <strong>{longDate(version.valid_until)}</strong></> : <>, still current</>}
      </p>
      {version.source_url && <SourceLink href={version.source_url}>Source on legislation.gov.uk</SourceLink>}
    </section>
  );
}

export function Notice({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <section className="nt" role="status">
      <span className="ap-glyph ap-glyph-amber" aria-hidden="true"><WarningCircleIcon weight="fill" size={18} /></span>
      <div className="nt-body">
        <h3 className="nt-title">{title}</h3>
        {children}
        {action}
      </div>
    </section>
  );
}

export function RefusalNotice({ refusal, onUseFirst }: { refusal: Refusal; onUseFirst?: (date: string) => void }) {
  return (
    <Notice title="No version applies to this date"
      action={refusal.earliest_version && onUseFirst && (
        <PillButton variant="ghost" chip={false} onClick={() => onUseFirst(refusal.earliest_version!.valid_from)}>Read the first version</PillButton>
      )}>
      <p>{refusal.reason}</p>
    </Notice>
  );
}

export function ErrorNotice({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <Notice title="That did not load" action={<PillButton variant="ghost" chip={false} onClick={onRetry}>Try again</PillButton>}>
      <p>{message}</p>
    </Notice>
  );
}

export function Loading({ what }: { what: string }) {
  return <AppLoader label={`Reading ${what}`} />;
}

export function Amendments({ items }: { items: Amendment[] }) {
  if (!items.length) return null;
  return (
    <ul className="ln-list" aria-label="Amendments">
      {items.map((a, i) => (
        <li key={i}>
          <span className="ln-date">{longDate(a.date)}</span>
          <span>
            {a.target} <strong>{a.action}</strong> by {a.instrument ?? "an instrument the record does not name"}
            {a.citation && <span className="ln-cite">{a.citation}</span>}
          </span>
        </li>
      ))}
    </ul>
  );
}

// Old and new wording side by side: removed words struck through, inserted words underlined.
export function SideBySide({ diff, oldLabel, newLabel }: { diff: Segment[]; oldLabel: string; newLabel: string }) {
  const old = diff.filter((s) => s.op !== "insert"), neu = diff.filter((s) => s.op !== "delete");
  // A provision that is wholly new or wholly gone reads better as plain text than as one long mark.
  const whole = !diff.some((s) => s.op === "equal");
  const render = (segs: Segment[]) => segs.map((s, i) => whole ? <span key={i}>{s.text}</span>
    : s.op === "delete" ? <del key={i}>{s.text}</del> : s.op === "insert" ? <ins key={i}>{s.text}</ins> : <span key={i}>{s.text}</span>);
  return (
    <div className="side">
      <div className="side-col">
        <p className="side-label">{oldLabel}</p>
        <div className="side-text">{old.length ? render(old) : <em>Not in force</em>}</div>
      </div>
      <div className="side-col">
        <p className="side-label">{newLabel}</p>
        <div className="side-text">{neu.length ? render(neu) : <em>Repealed</em>}</div>
      </div>
    </div>
  );
}
