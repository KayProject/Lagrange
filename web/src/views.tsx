import { useCallback, useEffect, useMemo, useState } from "react";
import {
  actPart, api, isRefusal, longDate, ApiError,
  type Change, type Comparison, type History, type Law, type Provision, type Refusal, type Review, type SinceReview, type Timeline, type Wording,
} from "./api";
import { Amendments, ErrorNotice, Loading, RefusalNotice, SideBySide, Statute, VersionLine } from "./parts";
import { PillButton } from "./ui/kit/PillButton";

/** Load something keyed on its inputs; `reload` runs it again. */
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

// -- Read: the wording in force on a date -------------------------------------

export function ReadView({ law, date, setDate }: { law: Law; date: string; setDate: (d: string) => void }) {
  const { data, error, loading, reload } = useLoad<Wording>(() => api.wording(law.key, date), [law.key, date]);
  const [filter, setFilter] = useState("");
  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  if (!data || (loading && !data)) return <Loading what="the wording" />;
  if (isRefusal(data)) return <RefusalNotice refusal={data} onUseFirst={setDate} />;
  const f = filter.trim().toLowerCase();
  const shown = f ? data.provisions.filter((p) => p.ref.toLowerCase() === f || `${p.ref} ${p.title}`.toLowerCase().includes(f)) : data.provisions;
  return (
    <div className="stack" aria-busy={loading}>
      <header className="view-head">
        <h2>{actPart(law.title)} on {longDate(date)}</h2>
        <VersionLine version={data.version} />
      </header>
      <label className="field">
        <span className="field-label">Find a provision</span>
        <input type="search" value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Number or words in its title, for example 194 or charities" />
      </label>
      <p className="count">{shown.length === data.provisions.length ? `${shown.length} provisions in force` : `${shown.length} of ${data.provisions.length} provisions`}</p>
      {shown.length === 0 && <p className="empty">No provision in this version has that number or title. Clear the search to see all {data.provisions.length}.</p>}
      <ol className="provisions">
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
    <li className="provision">
      <h3 className="provision-title"><span className="ref">{p.ref}</span> {p.title}</h3>
      <Statute text={p.text} />
      <p className="provision-meta">This wording has stood since version {p.wording_from_version}.</p>
      <PillButton variant="ghost" chip={false} aria-expanded={open} onClick={toggle}>
        {open ? "Hide history" : "Every wording and amendment"}
      </PillButton>
      {open && (
        <div className="history">
          {error && <p className="empty">{error}</p>}
          {!history && !error && <Loading what="its history" />}
          {history && (
            <>
              <ol className="revisions">
                {history.revisions.map((r) => (
                  <li key={r.revision}>
                    <span className="amend-date">From {longDate(r.from)}</span>
                    <span>{r.status === "in force" ? `wording of version ${r.version}` : "repealed"}</span>
                  </li>
                ))}
              </ol>
              {history.amendments.length ? <Amendments items={history.amendments} />
                : <p className="empty">The record shows no amendment notes on this provision.</p>}
            </>
          )}
        </div>
      )}
    </li>
  );
}

// -- Timeline -------------------------------------------------------------------

export function TimelineView({ law, date, onPick }: { law: Law; date: string; onPick: (date: string) => void }) {
  const { data, error, reload } = useLoad<Timeline>(() => api.timeline(law.key), [law.key]);
  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  if (!data) return <Loading what="the versions" />;
  return (
    <div className="stack">
      <header className="view-head">
        <h2>{data.versions.length} versions of {actPart(law.title)}</h2>
        <p className="lede">Each version is the text as published on legislation.gov.uk from the date it took effect. Choose one to read it.</p>
      </header>
      <ol className="timeline">
        {[...data.versions].reverse().map((v) => {
          const kinds = Object.entries(v.changes).filter(([, n]) => n);
          return (
            <li key={v.label}>
              <button type="button" className="timeline-row" onClick={() => onPick(v.valid_from)}
                aria-current={v.valid_from <= date && (!v.valid_until || date <= v.valid_until) ? "date" : undefined}>
                <span className="timeline-date">
                  {longDate(v.valid_from)}
                  {v.valid_from <= date && (!v.valid_until || date <= v.valid_until) && <span className="tag">In force on {longDate(date)}</span>}
                </span>
                <span className="timeline-body">
                  <span>{v.valid_until ? `In force until ${longDate(v.valid_until)}` : "Current version"}</span>
                  <span className="muted">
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

// -- Compare two dates ----------------------------------------------------------

export function CompareView({ law, from, to, setFrom, setTo, signer }: {
  law: Law; from: string; to: string; setFrom: (d: string) => void; setTo: (d: string) => void; signer: string;
}) {
  const { data, error, reload } = useLoad<Comparison | Refusal>(() => api.compare(law.key, from, to), [law.key, from, to]);
  return (
    <div className="stack">
      <header className="view-head">
        <h2>What changed between two dates</h2>
        <div className="row">
          <label className="field"><span className="field-label">From</span>
            <input type="date" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} /></label>
          <label className="field"><span className="field-label">To</span>
            <input type="date" value={to} min={from} onChange={(e) => e.target.value && setTo(e.target.value)} /></label>
        </div>
      </header>
      {error ? <ErrorNotice message={error} onRetry={reload} />
        : !data ? <Loading what="both versions" />
        : isRefusal(data) ? <RefusalNotice refusal={data} onUseFirst={setTo} />
        : <ChangeReport report={data as Comparison} signer={signer} />}
    </div>
  );
}

function ChangeReport({ report, signer }: { report: Comparison; signer: string }) {
  const s = report.summary;
  const parts = (["modified", "added", "removed"] as const).filter((k) => s[k]).map((k) => `${s[k]} ${k}`);
  return (
    <>
      <p className="summary">
        {report.from_version ? <>Version {report.from_version.label}</> : <>Before the first version</>} to version {report.to_version.label}:{" "}
        {parts.length ? parts.join(", ") : "no provision changed its wording"}.
      </p>
      {report.note && <p className="lede">{report.note}</p>}
      <ol className="changes">
        {report.changes.map((c) => <ChangeItem key={c.ref} c={c} since={report.since} until={report.until} signer={signer} />)}
      </ol>
    </>
  );
}

function ChangeItem({ c, since, until, signer }: { c: Change; since: string; until: string; signer: string }) {
  const [records, setRecords] = useState(c.change_records);
  const [busy, setBusy] = useState(false);
  const signed = records.length > 0 && records.every((r) => r.certified_by);
  const sign = async () => {
    setBusy(true);
    try {
      const out = await Promise.all(records.map((r) => (signed ? api.uncertify(r.relation_id) : api.certify(r.relation_id, signer))));
      setRecords(records.map((r, i) => ({ ...r, certified_by: out[i].certified_by, certified_at: out[i].certified_at })));
    } finally { setBusy(false); }
  };
  return (
    <li className="change">
      <div className="change-head">
        <h3 className="provision-title"><span className="ref">{c.ref}</span> {c.title}</h3>
        <span className={`tag tag-${c.kind}`}>{c.kind}</span>
      </div>
      <SideBySide diff={c.diff} oldLabel={`On ${longDate(since)}`} newLabel={`On ${longDate(until)}`} />
      {c.amendments.length ? <Amendments items={c.amendments} />
        : <p className="empty">No amendment note in this window names the instrument behind this change.</p>}
      {records.length > 0 && (
        <div className="signoff">
          <span className="muted">
            {signed ? `Signed off by ${records[0].certified_by} on ${longDate(records[0].certified_at?.slice(0, 10))}` : "Not yet signed off"}
          </span>
          {signed || signer ? (
            <PillButton variant="ghost" chip={false} disabled={busy} onClick={sign}>
              {signed ? "Undo sign-off" : `Sign off as ${signer}`}
            </PillButton>
          ) : <span className="muted">Enter your team under Since our last review to sign off changes.</span>}
        </div>
      )}
    </li>
  );
}

// -- Since our last review --------------------------------------------------------

export function ReviewView({ law, team, setTeam, today }: { law: Law; team: string; setTeam: (t: string) => void; today: string }) {
  const [draft, setDraft] = useState(team);
  const [on, setOn] = useState(today);
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const report = useLoad<SinceReview | Refusal | null>(() => (team ? api.sinceReview(law.key, team) : Promise.resolve(null)), [law.key, team]);
  const past = useLoad<Review[]>(() => (team ? api.reviews(team, law.key) : Promise.resolve([])), [law.key, team]);
  const record = async () => {
    setSaving(true); setSaveError(null);
    try {
      await api.recordReview(team, law.key, on, note);
      setNote(""); report.reload(); past.reload();
    } catch (e) { setSaveError(e instanceof Error ? e.message : String(e)); } finally { setSaving(false); }
  };
  const data = report.data;
  const body = useMemo(() => {
    if (!team) return <p className="empty">Enter your team's name to see what changed in {actPart(law.title)} since your last review.</p>;
    if (report.error) return <ErrorNotice message={report.error} onRetry={report.reload} />;
    if (!data) return <Loading what="your last review" />;
    if (isRefusal(data)) return <RefusalNotice refusal={data} />;
    if (!data.review) return <p className="empty">{data.reason}</p>;
    return <ChangeReport report={data} signer={team} />;
  }, [team, data, report.error, report.reload, law.title]);
  return (
    <div className="stack">
      <header className="view-head">
        <h2>Changed since our last review</h2>
        <p className="lede">Record the date your team last checked this law. Lagrange lists every change in force since then, with the amending Act and both wordings.</p>
      </header>
      <form className="row" onSubmit={(e) => { e.preventDefault(); setTeam(draft.trim()); }}>
        <label className="field grow"><span className="field-label">Team</span>
          <input value={draft} onChange={(e) => setDraft(e.target.value)} autoComplete="organization" placeholder="For example, Charity compliance" maxLength={80} /></label>
        <PillButton type="submit" variant="ghost" chip={false} disabled={!draft.trim() || draft.trim() === team}>Use this team</PillButton>
      </form>
      {team && (
        <section className="panel">
          <h3>Record a review</h3>
          <div className="row">
            <label className="field"><span className="field-label">Reviewed as in force on</span>
              <input type="date" value={on} max={today} onChange={(e) => e.target.value && setOn(e.target.value)} /></label>
            <label className="field grow"><span className="field-label">Note (optional)</span>
              <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} placeholder="What you checked" /></label>
          </div>
          {saveError && <p className="error-text">{saveError}</p>}
          <PillButton onClick={record} disabled={saving}>{saving ? "Saving" : "Save review"}</PillButton>
          {past.data && past.data.length > 0 && (
            <ul className="reviews">
              {past.data.map((r) => (
                <li key={r.id}><span className="amend-date">{longDate(r.reviewed_on)}</span><span>{r.summary}{r.note ? `. ${r.note}` : ""}</span></li>
              ))}
            </ul>
          )}
        </section>
      )}
      {data && !isRefusal(data) && data.review && (
        <p className="summary">Last review: {longDate(data.review.reviewed_on)}, recorded {longDate(data.review.recorded_at.slice(0, 10))}.</p>
      )}
      {body}
    </div>
  );
}
