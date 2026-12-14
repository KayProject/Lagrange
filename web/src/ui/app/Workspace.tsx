"use client";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  ArrowsLeftRightIcon, BinocularsIcon, BookOpenTextIcon, CalendarCheckIcon, ChatCircleTextIcon, CheckIcon, ClockCounterClockwiseIcon,
  CookieIcon, EyeIcon, PencilSimpleIcon, ScrollIcon, SealCheckIcon, ShieldCheckIcon, WarningCircleIcon, XIcon,
} from "@phosphor-icons/react/dist/ssr";
import { actPart, api, ApiError, longDate, more, type Act, type Answer, type Law, type Watch } from "../api";
import { SelectMenu, type MenuOption } from "../kit/SelectMenu";
import { PillButton } from "../kit/PillButton";
import { AppHeader } from "./AppHeader";
import { AppLoader } from "./AppLoader";
import { Modal } from "./Modal";
import { StatusModal, type Status } from "./StatusModal";
import { CompareView, ReadView, ReviewView, TimelineView } from "../views/views";
import { ErrorNotice } from "../views/parts";

type Tab = "read" | "timeline" | "compare" | "review";
const TABS: { id: Tab; label: string; short: string; Icon: typeof BookOpenTextIcon }[] = [
  { id: "read", label: "Wording on a date", short: "Wording", Icon: BookOpenTextIcon },
  { id: "timeline", label: "Versions", short: "Versions", Icon: ClockCounterClockwiseIcon },
  { id: "compare", label: "Compare two dates", short: "Compare", Icon: ArrowsLeftRightIcon },
  { id: "review", label: "Since our last review", short: "Review", Icon: CalendarCheckIcon },
];
const SUB: Record<Tab, (date: string) => string> = {
  read: (d) => `The wording in force on ${longDate(d)}, provision by provision.`,
  timeline: () => "Every version in the record, newest first.",
  compare: () => "What changed between two dates, word by word, with the Act that changed it.",
  review: () => "Record when your team last checked this law, then see everything that changed since.",
};
const EXAMPLES = [
  "What did section 194 of the Equality Act 2010 say on 1 January 2015?",
  "When was paragraph 21A added to Schedule 4 of the Finance Act 2003?",
  "What did the Localism Act 2011 say about local referendums on 1 January 1999?",
];
const LEGAL = [
  { href: "/terms", label: "Terms of use", Icon: ScrollIcon },
  { href: "/privacy", label: "Privacy policy", Icon: ShieldCheckIcon },
  { href: "/cookies", label: "Cookie policy", Icon: CookieIcon },
];

const todayIso = () => new Date().toISOString().slice(0, 10);

// An answer with its [n] citations as small chips, and the sources it cites.
function AnswerBody({ question, a }: { question: string; a: Answer }) {
  const paras = a.answer.split(/\n{2,}/).filter(Boolean);
  const chip = (text: string) => text.split(/(\[\d+(?:,\s*\d+)*\])/g).map((part, i) =>
    /^\[\d/.test(part) ? <span key={i} className="an-cite">{part.slice(1, -1)}</span> : part);
  const c = a.citations;
  const weak = c ? c.unsupported.length + c.unknown.length : 0;
  return (
    <div className="an">
      <p className="an-q">{question}</p>
      <div className="an-text">{paras.map((p, i) => <p key={i}>{chip(p)}</p>)}</div>
      {c && (c.ok
        ? <p className="an-check"><SealCheckIcon weight="fill" size={18} aria-hidden="true" />Every citation checked against its source</p>
        : <p className="an-check is-amber"><WarningCircleIcon weight="fill" size={18} aria-hidden="true" />{weak ? `${weak} cited ${weak === 1 ? "sentence is" : "sentences are"} not backed by the source it names` : "Some sentences carry no citation"}. Read the sources before relying on it.</p>)}
      {a.sources && a.sources.length > 0 && (
        <details className="an-src">
          <summary>{a.sources.length} {a.sources.length === 1 ? "source" : "sources"}</summary>
          <ol>{a.sources.map((s) => <li key={s.n}><span className="an-cite">{s.n}</span><span>{s.text}</span></li>)}</ol>
        </details>
      )}
    </div>
  );
}

export function Workspace() {
  const [acts, setActs] = useState<Act[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lawKey, setLawKey] = useState("");
  const [today] = useState(todayIso);
  const [date, setDate] = useState(today);
  const [from, setFrom] = useState("");
  const [tab, setTab] = useState<Tab>("read");
  const [team, setTeamState] = useState("");
  const [teamOpen, setTeamOpen] = useState(false);
  const [teamDraft, setTeamDraft] = useState("");
  const [panel, setPanel] = useState(false);
  const [watches, setWatches] = useState<Watch[]>([]);
  const [askOpen, setAskOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [status, setStatus] = useState<Status | null>(null);
  const [compact, setCompact] = useState(false);

  // Start from the address bar and this browser's saved team.
  useEffect(() => {
    const p = new URLSearchParams(location.search);
    setLawKey(p.get("law") ?? "");
    if (p.get("date")) setDate(p.get("date")!);
    setFrom(p.get("from") ?? "");
    setTab((TABS.find((t) => t.id === p.get("view"))?.id ?? "read") as Tab);
    try { setTeamState(localStorage.getItem("lagrange.team") ?? ""); } catch {}
    const t = window.setTimeout(() => setCompact(true), 2500);
    return () => window.clearTimeout(t);
  }, []);
  const setTeam = (t: string) => { setTeamState(t); try { localStorage.setItem("lagrange.team", t); } catch {} };

  const load = useCallback(() => {
    setError(null);
    api.laws().then(setActs).catch((e) => setError(e instanceof ApiError ? e.message : String(e)));
  }, []);
  useEffect(load, [load]);

  const loadWatches = useCallback(() => {
    if (!team) { setWatches([]); return; }
    more.watchlist(team).then(setWatches).catch(() => setWatches([]));
  }, [team]);
  useEffect(loadWatches, [loadWatches]);

  const laws = useMemo(() => acts?.flatMap((a) => a.parts) ?? [], [acts]);
  const law: Law | undefined = laws.find((l) => l.key === lawKey) ?? laws[0];
  const options: MenuOption[] = useMemo(() => (acts ?? []).flatMap((a, ai) =>
    a.parts.map((p, i) => ({ value: p.key, label: `${a.act}, ${p.part}`, hint: `${p.versions} versions`, dividerBefore: i === 0 && ai > 0 }))), [acts]);
  const fromDate = from || law?.first_version || date;
  const watching = !!law && watches.some((w) => w.law === law.key);

  useEffect(() => {
    if (!law) return;
    const p = new URLSearchParams({ law: law.key, date, view: tab });
    if (tab === "compare") p.set("from", fromDate);
    history.replaceState(null, "", `/?${p}`);
  }, [law, date, tab, fromDate]);

  const openTeam = () => { setTeamDraft(team); setTeamOpen(true); };
  const saveTeam = (e: FormEvent) => { e.preventDefault(); const t = teamDraft.trim(); if (t) { setTeam(t); setTeamOpen(false); } };

  async function watch() {
    if (!law) return;
    if (!team) return openTeam();
    try { await more.watch(team, law.key); loadWatches(); setPanel(true); }
    catch (e) { setStatus({ kind: "error", title: "Could not add this law", line: e instanceof Error ? e.message : String(e) }); }
  }

  async function ask(e?: FormEvent) {
    e?.preventDefault();
    const q = question.trim();
    if (q.length < 3) return;
    setAskOpen(false);
    setStatus({ kind: "loading", title: "Reading the law", line: "Finding the version in force and the wording that answers this. It can take half a minute." });
    const again = <button type="button" className="ap-link" onClick={() => { setStatus(null); setAskOpen(true); }}>Ask another question</button>;
    try {
      const a = await more.ask(q);
      setStatus(a.refused
        ? { kind: "error", title: "Lagrange will not answer that", line: a.answer, actions: (<><PillButton className="ap-wide" chip={false} onClick={() => setStatus(null)}>Close</PillButton>{again}</>) }
        : { kind: "success", title: "Answer", body: <AnswerBody question={q} a={a} />, actions: (<><PillButton className="ap-wide" chip={false} onClick={() => setStatus(null)}>Close</PillButton>{again}</>) });
    } catch (err) {
      setStatus({ kind: "error", title: "That did not come through", line: err instanceof Error ? err.message : String(err), actions: (<><PillButton className="ap-wide" chip={false} onClick={() => ask()}>Try again</PillButton>{again}</>) });
    }
  }

  const current = TABS.find((t) => t.id === tab)!;
  const nav = (
    <nav className="hm-nav" aria-label="Views">
      {TABS.map(({ id, label, short, Icon }) => (
        <button key={id} type="button" className={`hm-link${tab === id ? " is-on" : ""}`} aria-current={tab === id ? "page" : undefined} onClick={() => setTab(id)}>
          <Icon weight="fill" size={20} aria-hidden="true" /><span className="hm-link-long">{label}</span><span className="hm-link-short">{short}</span>
        </button>
      ))}
    </nav>
  );

  return (
    <div className={`hm${panel ? " has-panel" : ""}`}>
      <a className="skip" href="#main">Skip to content</a>
      <aside className="hm-rail">
        <AppHeader />
        {nav}
        <div className="hm-team">
          <p className="ap-label hm-flush">Team</p>
          <p className="hm-team-name">{team || "No team set"}</p>
          <p className="hm-small">{team ? `Watching ${watches.length} ${watches.length === 1 ? "law" : "laws"}` : "Set one to record reviews, sign off changes and keep a watchlist."}</p>
          <div className="hm-team-tools">
            <button type="button" className="ap-icon" aria-label="Watchlist" title="Watchlist" aria-expanded={panel} onClick={() => setPanel((p) => !p)}><BinocularsIcon weight="fill" size={18} /></button>
            <button type="button" className="ap-icon" aria-label={team ? "Change team" : "Set your team"} title={team ? "Change team" : "Set your team"} onClick={openTeam}><PencilSimpleIcon weight="fill" size={18} /></button>
          </div>
        </div>
      </aside>

      <main className="hm-main" id="main">
        <div className="hm-center">
          {error ? <ErrorNotice message={error} onRetry={load} /> : !acts || !law ? <AppLoader label="Reading the list of laws" /> : (<>
            <div className="ap-head">
              <p className="ap-label hm-flush">{current.label}</p>
              <h1 className="ap-title">{actPart(law.title)}</h1>
              <p className="ap-sub">{SUB[tab](date)}</p>
            </div>

            <section className={`hm-pick${tab === "compare" ? " is-single" : ""}`} aria-label="What to read">
              <div className="ap-field">
                <span className="ap-label">Law</span>
                <SelectMenu label="Law" value={law.key} options={options} searchable searchPlaceholder="Search the catalogue" empty="No law in the catalogue matches"
                  onChange={(k) => { setLawKey(k); setFrom(""); }} />
              </div>
              {tab !== "compare" && (
                <label className="ap-field">
                  <span className="ap-label">{tab === "review" ? "Today" : "Date"}</span>
                  <input className="ap-input" type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} disabled={tab === "review"} />
                </label>
              )}
              <div className="hm-pick-tools">
                <span className="hm-small">{law.versions} versions, {longDate(law.first_version)} to {longDate(law.latest_version)}</span>
                <button type="button" className="hm-chip" aria-pressed={watching} onClick={watch} disabled={watching}>
                  {watching ? <CheckIcon weight="bold" size={16} aria-hidden="true" /> : <EyeIcon weight="fill" size={16} aria-hidden="true" />}
                  {watching ? "On your watchlist" : "Watch this law"}
                </button>
              </div>
            </section>

            {tab === "read" && <ReadView law={law} date={date} setDate={setDate} />}
            {tab === "timeline" && <TimelineView law={law} date={date} onPick={(d) => { setDate(d); setTab("read"); }} />}
            {tab === "compare" && <CompareView law={law} from={fromDate} to={date} setFrom={setFrom} setTo={setDate} signer={team} askTeam={openTeam} />}
            {tab === "review" && <ReviewView law={law} team={team} askTeam={openTeam} today={today} onSaved={loadWatches} />}
          </>)}

          <footer className="hm-foot">
            <p className="hm-small">Statute text from legislation.gov.uk, Crown copyright, under the Open Government Licence v3.0. Lagrange is a research tool and does not give legal advice.</p>
            <nav aria-label="Legal">
              {LEGAL.map(({ href, label, Icon }) => (
                <a key={href} href={href} className="hm-foot-icon" aria-label={label} title={label}><Icon weight="fill" size={20} aria-hidden="true" /></a>
              ))}
            </nav>
            <p className="hm-small">© {new Date().getFullYear()} NAMITE STUDIOS</p>
          </footer>
        </div>

        <div className={`hm-bar${compact ? " is-compact" : ""}`}>
          <button type="button" className="ask" onClick={() => setAskOpen(true)}>
            <span className="ask-icon" aria-hidden="true"><ChatCircleTextIcon weight="fill" size={22} /></span>
            <span className="ask-text">Ask about a law<span>A dated question, answered from the version in force, with sources</span></span>
          </button>
        </div>
      </main>

      <aside className="hm-panel" aria-label="Watchlist" hidden={!panel}>
        <div className="hm-panel-head">
          <p className="hm-panel-title">Watchlist</p>
          <button type="button" className="ap-icon" aria-label="Close watchlist" onClick={() => setPanel(false)}><XIcon weight="bold" size={16} /></button>
        </div>
        <div className="hm-panel-body">
          {!team ? <p className="ap-hint">Set your team to keep a watchlist of the laws it follows.</p>
            : !watches.length ? <p className="ap-hint">{team} watches no laws yet. Choose a law and press Watch this law.</p>
            : (
              <ul className="hm-runs">
                {watches.map((w) => {
                  const stale = !w.last_review || w.last_review.reviewed_on < w.latest_version;
                  return (
                    <li key={w.law}>
                      <button type="button" className="hm-run" onClick={() => { setLawKey(w.law); setTab("review"); if (window.innerWidth <= 1100) setPanel(false); }}>
                        <span className="hm-run-t">
                          <span className="hm-run-say">{actPart(w.title)}</span>
                          <span className="hm-run-day">{w.last_review ? `Reviewed as of ${longDate(w.last_review.reviewed_on)}` : "Never reviewed"}</span>
                          <span className={`hm-run-day${stale ? " is-amber" : ""}`}>{!w.last_review ? `Latest version ${longDate(w.latest_version)}` : stale ? `Newer version from ${longDate(w.latest_version)}` : `Up to date with ${longDate(w.latest_version)}`}</span>
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
        </div>
        <div className="hm-panel-foot">
          {team ? (watching ? <p className="ap-hint ap-center">{law && actPart(law.title)} is on the list.</p> : <PillButton className="ap-wide" onClick={watch} disabled={!law}>Watch this law</PillButton>)
            : <PillButton className="ap-wide" onClick={openTeam}>Set your team</PillButton>}
        </div>
      </aside>

      <Modal open={teamOpen} title={team ? "Change team" : "Set your team"} onClose={() => setTeamOpen(false)}>
        <form className="an-form" onSubmit={saveTeam}>
          <p className="ap-sub ap-center">Reviews, sign-offs and the watchlist are kept under this name. It stays in this browser.</p>
          <input className="ap-input" autoFocus value={teamDraft} onChange={(e) => setTeamDraft(e.target.value)} autoComplete="organization" placeholder="For example, Charity compliance" maxLength={80} aria-label="Team name" />
          <div className="ap-actions">
            <PillButton type="submit" className="ap-wide" disabled={!teamDraft.trim()}>Use this team</PillButton>
            <button type="button" className="ap-link" onClick={() => setTeamOpen(false)}>Cancel</button>
          </div>
        </form>
      </Modal>

      <Modal open={askOpen} title="Ask about a law" onClose={() => setAskOpen(false)}>
        <form className="an-form" onSubmit={ask}>
          <textarea className="ap-input ap-area" autoFocus value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={2000}
            placeholder="Name the Act and the date, for example: what did section 194 say on 1 January 2015?" aria-label="Your question" />
          <p className="ap-label">Try one</p>
          <div className="an-try">{EXAMPLES.map((x) => <button key={x} type="button" onClick={() => setQuestion(x)}>{x}</button>)}</div>
          <div className="ap-actions">
            <PillButton type="submit" className="ap-wide" disabled={question.trim().length < 3}>Ask</PillButton>
            <button type="button" className="ap-link" onClick={() => setAskOpen(false)}>Cancel</button>
          </div>
        </form>
      </Modal>

      <StatusModal status={status} onClose={() => setStatus(null)} />
    </div>
  );
}
