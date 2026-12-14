import { ArrowSquareOut, WarningCircle } from "@phosphor-icons/react";
import type { ReactNode } from "react";
import { longDate, type Amendment, type Refusal, type Segment, type Version } from "./api";
import { PillButton } from "./ui/kit/PillButton";

const NOTE_HEADS = new Set(["Textual Amendments", "Commencement Information", "Modifications etc. (not altering text)", "Extent Information", "Marginal Citations", "Editorial Information"]);

/** Statute wording, split into its paragraphs. The leading heading repeats the title, so it is dropped. */
export function Statute({ text, keepHeading = false }: { text: string; keepHeading?: boolean }) {
  const blocks = text.split(/\n{2,}/).map((b) => b.trim()).filter(Boolean);
  if (!keepHeading && blocks[0]?.startsWith("#")) blocks.shift();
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

export function VersionLine({ version }: { version: Version }) {
  return (
    <div className="version-line">
      <span>
        In force from <strong>{longDate(version.valid_from)}</strong>
        {version.valid_until ? <> to <strong>{longDate(version.valid_until)}</strong></> : <>, still current</>}
      </span>
      {version.source_url && <SourceLink href={version.source_url}>Source on legislation.gov.uk</SourceLink>}
    </div>
  );
}

export function SourceLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a className="source-link" href={href} target="_blank" rel="noreferrer">
      {children}
      <ArrowSquareOut weight="bold" aria-hidden="true" />
    </a>
  );
}

export function RefusalNotice({ refusal, onUseFirst }: { refusal: Refusal; onUseFirst?: (date: string) => void }) {
  return (
    <section className="notice" role="status">
      <WarningCircle weight="fill" className="notice-icon" aria-hidden="true" />
      <div>
        <h3>No version applies to this date</h3>
        <p>{refusal.reason}</p>
        {refusal.earliest_version && onUseFirst && (
          <PillButton variant="ghost" chip={false} onClick={() => onUseFirst(refusal.earliest_version!.valid_from)}>
            Read the first version
          </PillButton>
        )}
      </div>
    </section>
  );
}

export function Amendments({ items }: { items: Amendment[] }) {
  if (!items.length) return null;
  return (
    <ul className="amendments">
      {items.map((a, i) => (
        <li key={i}>
          <span className="amend-date">{longDate(a.date)}</span>
          <span>
            {a.target} <strong>{a.action}</strong> by {a.instrument ?? "an instrument the record does not name"}
            {a.citation && <span className="amend-cite">{a.citation}</span>}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Old and new wording side by side: removed words struck through, inserted words underlined. */
export function SideBySide({ diff, oldLabel, newLabel }: { diff: Segment[]; oldLabel: string; newLabel: string }) {
  const old = diff.filter((s) => s.op !== "insert"), neu = diff.filter((s) => s.op !== "delete");
  // A provision that is wholly new or wholly gone reads better as plain text than as one long mark.
  const whole = !diff.some((s) => s.op === "equal");
  const render = (segs: Segment[]) => segs.map((s, i) => whole ? <span key={i}>{s.text}</span> :
    s.op === "delete" ? <del key={i}>{s.text}</del> : s.op === "insert" ? <ins key={i}>{s.text}</ins> : <span key={i}>{s.text}</span>);
  return (
    <div className="side">
      <div className="side-col">
        <p className="side-label">{oldLabel}</p>
        <div className="side-text">{old.length ? render(old) : <em className="muted">Not in force</em>}</div>
      </div>
      <div className="side-col">
        <p className="side-label">{newLabel}</p>
        <div className="side-text">{neu.length ? render(neu) : <em className="muted">Repealed</em>}</div>
      </div>
    </div>
  );
}

export function Loading({ what }: { what: string }) {
  return <div className="loading" role="status" aria-live="polite"><span className="bar" />Reading {what}</div>;
}

export function ErrorNotice({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <section className="notice notice-error" role="alert">
      <WarningCircle weight="fill" className="notice-icon" aria-hidden="true" />
      <div>
        <h3>That did not load</h3>
        <p>{message}</p>
        <PillButton variant="ghost" chip={false} onClick={onRetry}>Try again</PillButton>
      </div>
    </section>
  );
}
