"use client";
import { useCallback, useEffect, useState } from "react";
import { SealCheckIcon } from "@phosphor-icons/react/dist/ssr";
import {
  actPart, api, isRefusal, longDate, ApiError,
  type Change, type Comparison, type History, type Law, type Provision, type Refusal, type Review, type SinceReview, type Timeline, type Wording,
} from "../api";
import { Amendments, ErrorNotice, Loading, RefusalNotice, SideBySide, Statute, VersionCard } from "./parts";
import { PillButton } from "../kit/PillButton";

// Load something keyed on its inputs; `reload` runs it again.
function useLoad<T>(fn: () => Promise<T>, deps: unknown[]) {
  const [state, set] = useState<{ data?: T; error?: string; loading: boolean }>({ loading: true });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let live = true;
    set((s) => ({ ...s, loading: true, error: undefined }));
    fn().then((data) => live && set({ data, loading: false }))
      .catch((e) => live && set({ error: e instanceof ApiError ? e.message : String(e), loading: false }));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  return { ...state, reload: useCallback(() => setTick((t) => t + 1), []) };
}

// -- Wording on a date ------------------------------------------------------------

export function ReadView({ law, date, setDate }: { law: Law; date: string; setDate: (d: string) => void }) {
  const { data, error, loading, reload } = useLoad<Wording>(() => api.wording(law.key, date), [law.key, date]);
  const [filter, setFilter] = useState("");
  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  if (!data) return <Loading what="the wording" />;
  if (isRefusal(data)) return <RefusalNotice refusal={data} onUseFirst={setDate} />;
  const f = filter.trim().toLowerCase();
  const shown = f ? data.provisions.filter((p) => p.ref.toLowerCase() === f || `${p.ref} ${p.title}`.toLowerCase().includes(f)) : data.provisions;
  return (
    <div className="vw" aria-busy={loading}>
      <VersionCard version={data.version} />
      <label className="ap-field">
        <span className="ap-label">Find a provision</span>
        <input className="ap-input" type="search" value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Number or words in its title, for example 194 or charities" />
      </label>
      <p className="vw-count">{shown.length === data.provisions.length ? `${shown.length} provisions in force` : `${shown.length} of ${data.provisions.length} provisions`}</p>
      {shown.length === 0 && <p className="vw-empty">No provision in this version has that number or title. Clear the search to see all {data.provisions.length}.</p>}
      <ol className="pv-list">
        {shown.map((p) => <ProvisionItem key={p.ref} law={law} p={p} />)}
      </ol>
    </div>
  );
}

function ProvisionItem({ law, p }: { law: Law; p: Provision }) {
  const [open, setOpen] = useState(false);
  const [history, setHistory] = useState<History | null>(null);
  const [error, setError] = useState<string | null>(null);
  const toggle = () => {
    const next = !open;
    setOpen(next);
    if (next && !history) api.history(law.key, p.ref).then(setHistory).catch((e) => setError(String(e.message ?? e)));
  };
  return (
    <li className="pv">
      <h3 className="pv-title"><span className="pv-ref">{p.ref}</span><span>{p.title}</span></h3>
      <Statute text={p.text} />
      <div className="pv-foot">
        <p className="pv-meta">This wording has stood since version {p.wording_from_version}.</p>
        <PillButton variant="ghost" chip={false} aria-expanded={open} onClick={toggle}>{open ? "Hide history" : "Every wording and amendment"}</PillButton>
      </div>
      {open && (
        <div className="pv-history">
          {error && <p className="ap-error">{error}</p>}
          {!history && !error && <Loading what="its history" />}
          {history && (
            <>
              <p className="ap-label">Wordings</p>
              <ol className="ln-list">
                {history.revisions.map((r) => (
                  <li key={r.revision}>
                    <span className="ln-date">From {longDate(r.from)}</span>
                    <span>{r.status === "in force" ? `Wording of version ${r.version}` : "Repealed"}</span>
                  </li>
                ))}
              </ol>
              <p className="ap-label">Amendments</p>
              {history.amendments.length ? <Amendments items={history.amendments} />
                : <p className="ap-hint">The record shows no amendment notes on this provision.</p>}
            </>
          )}
        </div>
      )}
    </li>
  );
}

// -- Versions -----------------------------------------------------------------------

export function TimelineView({ law, date, onPick }: { law: Law; date: string; onPick: (date: string) => void }) {
  const { data, error, reload } = useLoad<Timeline>(() => api.timeline(law.key), [law.key]);
  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  if (!data) return <Loading what="the versions" />;
  return (
    <div className="vw">
      <div className="vw-head">
        <h2 className="vw-h2">{data.versions.length} versions</h2>
        <p className="ap-sub">Each version is the text as published on legislation.gov.uk from the date it took effect. Choose one to read it.</p>
      </div>
      <ol className="tl">
        {[...data.versions].reverse().map((v) => {
          const kinds = Object.entries(v.changes).filter(([, n]) => n);
          const now = v.valid_from <= date && (!v.valid_until || date <= v.valid_until);
          return (
            <li key={v.label}>
              <button type="button" className="tl-row" onClick={() => onPick(v.valid_from)} aria-current={now ? "date" : undefined}>
                <span className={`ap-glyph ${kinds.length ? "ap-glyph-amber" : "ap-glyph-emerald"}`} aria-hidden="true">{v.index + 1}</span>
                <span className="tl-date">{longDate(v.valid_from)}</span>
                <span className="tl-body">
                  <span>{now && <span className="tag tag-now">In force on {longDate(date)}</span>} {v.valid_until ? `Until ${longDate(v.valid_until)}` : "Current version"}</span>
                  <span>
                    {v.index === 0 ? "First version in the record"
                      : kinds.length ? kinds.map(([k, n]) => `${n} ${n === 1 ? "provision" : "provisions"} ${k}`).join(", ")
                      : "Published with no change to the wording of any provision"}
                  </span>
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

// -- Compare two dates ----------------------------------------------------------------

export function CompareView({ law, from, to, setFrom, setTo, signer, askTeam }: {
  law: Law; from: string; to: string; setFrom: (d: string) => void; setTo: (d: string) => void; signer: string; askTeam: () => void;
}) {
  const { data, error, reload } = useLoad<Comparison | Refusal>(() => api.compare(law.key, from, to), [law.key, from, to]);
  return (
    <div className="vw">
      <div className="vw-row">
        <label className="ap-field"><span className="ap-label">From</span>
          <input className="ap-input" type="date" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} /></label>
        <label className="ap-field"><span className="ap-label">To</span>
          <input className="ap-input" type="date" value={to} min={from} onChange={(e) => e.target.value && setTo(e.target.value)} /></label>
      </div>
      {error ? <ErrorNotice message={error} onRetry={reload} />
        : !data ? <Loading what="both versions" />
        : isRefusal(data) ? <RefusalNotice refusal={data} onUseFirst={setTo} />
        : <ChangeReport report={data as Comparison} signer={signer} askTeam={askTeam} />}
    </div>
  );
}

function ChangeReport({ report, signer, askTeam }: { report: Comparison; signer: string; askTeam: () => void }) {
  const s = report.summary;
  const parts = (["modified", "added", "removed"] as const).filter((k) => s[k]).map((k) => `${s[k]} ${k}`);
  return (
    <>
      <p className={`cr-summary${parts.length ? "" : " is-calm"}`}>
        {report.from_version ? <>Version {report.from_version.label}</> : <>Before the first version</>} to version {report.to_version.label}:{" "}
        {parts.length ? parts.join(", ") : "no provision changed its wording"}.
      </p>
      {report.note && <p className="ap-sub">{report.note}</p>}
      <ol className="cr-list">
        {report.changes.map((c) => <ChangeItem key={c.ref} c={c} since={report.since} until={report.until} signer={signer} askTeam={askTeam} />)}
      </ol>
    </>
  );
}

function ChangeItem({ c, since, until, signer, askTeam }: { c: Change; since: string; until: string; signer: string; askTeam: () => void }) {
  const [records, setRecords] = useState(c.change_records);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const signed = records.length > 0 && records.every((r) => r.certified_by);
  const sign = async () => {
    setBusy(true); setError(null);
    try {
      const out = await Promise.all(records.map((r) => (signed ? api.uncertify(r.relation_id) : api.certify(r.relation_id, signer))));
      setRecords(records.map((r, i) => ({ ...r, certified_by: out[i].certified_by, certified_at: out[i].certified_at })));
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); }
  };
  return (
    <li className="pv">
      <div className="cr-head">
        <h3 className="pv-title"><span className="pv-ref">{c.ref}</span><span>{c.title}</span></h3>
        <span className={`tag tag-${c.kind}`}>{c.kind[0].toUpperCase() + c.kind.slice(1)}</span>
      </div>
      <SideBySide diff={c.diff} oldLabel={`On ${longDate(since)}`} newLabel={`On ${longDate(until)}`} />
      {c.amendments.length ? <Amendments items={c.amendments} />
        : <p className="ap-hint">No amendment note in this window names the instrument behind this change.</p>}
      {records.length > 0 && (
        <div className={`so${signed ? " is-on" : ""}`}>
          <span className="so-t">
            {signed && <SealCheckIcon weight="fill" size={18} aria-hidden="true" />}
            {signed ? `Signed off by ${records[0].certified_by} on ${longDate(records[0].certified_at?.slice(0, 10))}` : "Not yet signed off"}
          </span>
          {signed || signer
            ? <PillButton variant="ghost" chip={false} disabled={busy} onClick={sign}>{signed ? "Undo sign-off" : `Sign off as ${signer}`}</PillButton>
            : <PillButton variant="ghost" chip={false} onClick={askTeam}>Set your team to sign off</PillButton>}
        </div>
      )}
      {error && <p className="ap-error">{error}</p>}
    </li>
  );
}

// -- Since our last review ----------------------------------------------------------------

export function ReviewView({ law, team, askTeam, today, onSaved }: { law: Law; team: string; askTeam: () => void; today: string; onSaved: () => void }) {
  const [on, setOn] = useState(today);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const report = useLoad<SinceReview | Refusal | null>(() => (team ? api.sinceReview(law.key, team) : Promise.resolve(null)), [law.key, team]);
  const past = useLoad<Review[]>(() => (team ? api.reviews(team, law.key) : Promise.resolve([])), [law.key, team]);
  if (!team) return (
    <div className="vw">
      <p className="vw-empty">Set your team to record reviews of {actPart(law.title)} and see every change in force since the last one.</p>
      <div className="ap-actions"><PillButton onClick={askTeam}>Set your team</PillButton></div>
    </div>
  );
  const record = async () => {
    setSaving(true); setSaveError(null);
    try {
      await api.recordReview(team, law.key, on, note);
      setNote(""); report.reload(); past.reload(); onSaved();
    } catch (e) { setSaveError(e instanceof Error ? e.message : String(e)); } finally { setSaving(false); }
  };
  const data = report.data;
  return (
    <div className="vw">
      <section className="rv-card" aria-label="Record a review">
        <h2 className="vw-h2">Record a review</h2>
        <div className="vw-row">
          <label className="ap-field"><span className="ap-label">Reviewed as in force on</span>
            <input className="ap-input" type="date" value={on} max={today} onChange={(e) => e.target.value && setOn(e.target.value)} /></label>
          <label className="ap-field"><span className="ap-label">Note (optional)</span>
            <input className="ap-input" value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} placeholder="What you checked" /></label>
        </div>
        {saveError && <p className="ap-error">{saveError}</p>}
        <div><PillButton onClick={record} disabled={saving}>{saving ? "Saving" : "Save review"}</PillButton></div>
        {past.data && past.data.length > 0 && (
          <>
            <p className="ap-label">Earlier reviews by {team}</p>
            <ul className="ln-list">
              {past.data.map((r) => <li key={r.id}><span className="ln-date">{longDate(r.reviewed_on)}</span><span>{r.summary}{r.note ? `. ${r.note}` : ""}</span></li>)}
            </ul>
          </>
        )}
      </section>
      {report.error ? <ErrorNotice message={report.error} onRetry={report.reload} />
        : !data || report.loading ? <Loading what="what changed since your last review" />
        : isRefusal(data) ? <RefusalNotice refusal={data} />
        : !data.review ? <p className="vw-empty">{data.reason}</p>
        : (
          <>
            <div className="vw-head">
              <h2 className="vw-h2">Changed since {longDate(data.review.reviewed_on)}</h2>
              <p className="ap-sub">Your last review, recorded {longDate(data.review.recorded_at.slice(0, 10))}. Every change in force since then, with the amending Act and both wordings.</p>
            </div>
            <ChangeReport report={data} signer={team} askTeam={askTeam} />
          </>
        )}
    </div>
  );
}
