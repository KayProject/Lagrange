import { useEffect, useMemo, useState } from "react";
import { api, ApiError, type Act, type Law } from "./api";
import { Legal, type LegalPage } from "./legal";
import { ErrorNotice, Loading } from "./parts";
import { SelectMenu, type MenuOption } from "./ui/kit/SelectMenu";
import { CompareView, ReadView, ReviewView, TimelineView } from "./views";

type Tab = "read" | "timeline" | "compare" | "review";
const TABS: { id: Tab; label: string }[] = [
  { id: "read", label: "Wording on a date" },
  { id: "timeline", label: "Versions" },
  { id: "compare", label: "Compare two dates" },
  { id: "review", label: "Since our last review" },
];
const LEGAL: LegalPage[] = ["terms", "privacy", "cookies"];
const today = new Date().toISOString().slice(0, 10);

function readUrl() {
  const p = new URLSearchParams(location.search);
  const tab = (TABS.find((t) => t.id === p.get("view"))?.id ?? "read") as Tab;
  return { law: p.get("law") ?? "", date: p.get("date") ?? today, from: p.get("from") ?? "", tab };
}

export default function App() {
  const page = location.pathname.replace(/^\/+|\/+$/g, "") as LegalPage;
  if (LEGAL.includes(page)) return <Shell><Legal page={page} /></Shell>;
  return <Shell><Workspace /></Shell>;
}

function Workspace() {
  const initial = useMemo(readUrl, []);
  const [acts, setActs] = useState<Act[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lawKey, setLawKey] = useState(initial.law);
  const [date, setDate] = useState(initial.date);
  const [from, setFrom] = useState(initial.from);
  const [tab, setTab] = useState<Tab>(initial.tab);
  const [team, setTeamState] = useState(() => localStorage.getItem("lagrange.team") ?? "");
  const setTeam = (t: string) => { setTeamState(t); localStorage.setItem("lagrange.team", t); };

  const load = () => {
    setError(null);
    api.laws().then(setActs).catch((e) => setError(e instanceof ApiError ? e.message : String(e)));
  };
  useEffect(load, []);

  const laws = useMemo(() => acts?.flatMap((a) => a.parts) ?? [], [acts]);
  const law: Law | undefined = laws.find((l) => l.key === lawKey) ?? laws[0];
  const options: MenuOption[] = useMemo(() => (acts ?? []).flatMap((a) =>
    a.parts.map((p, i) => ({ value: p.key, label: `${a.act}, ${p.part}`, hint: `${p.versions} versions`, dividerBefore: i === 0 && a !== acts![0] }))), [acts]);
  const fromDate = from || law?.first_version || date;

  useEffect(() => {
    if (!law) return;
    const p = new URLSearchParams({ law: law.key, date, view: tab });
    if (tab === "compare") p.set("from", fromDate);
    history.replaceState(null, "", `/?${p}`);
  }, [law, date, tab, fromDate]);

  useEffect(() => {
    const bar = document.querySelector<HTMLElement>(".tabs"), cur = bar?.querySelector<HTMLElement>('[aria-current="page"]');
    if (bar && cur) bar.scrollLeft = cur.offsetLeft - (bar.clientWidth - cur.offsetWidth) / 2;
  }, [tab, acts]);

  if (error) return <ErrorNotice message={error} onRetry={load} />;
  if (!acts || !law) return <Loading what="the list of laws" />;

  return (
    <>
      <div className="controls">
        <div className="field grow">
          <span className="field-label" id="law-label">Law</span>
          <SelectMenu label="Law" value={law.key} options={options} onChange={(k) => { setLawKey(k); setFrom(""); }} />
        </div>
        <label className="field">
          <span className="field-label">Date</span>
          <input type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} />
        </label>
      </div>
      <nav className="tabs" aria-label="Views">
        {TABS.map((t) => (
          <button key={t.id} type="button" className="tab" aria-current={tab === t.id ? "page" : undefined} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>
      <main className="content" id="main">
        {tab === "read" && <ReadView law={law} date={date} setDate={setDate} />}
        {tab === "timeline" && <TimelineView law={law} date={date} onPick={(d) => { setDate(d); setTab("read"); }} />}
        {tab === "compare" && <CompareView law={law} from={fromDate} to={date} setFrom={setFrom} setTo={setDate} signer={team} />}
        {tab === "review" && <ReviewView law={law} team={team} setTeam={setTeam} today={today} />}
      </main>
    </>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  const [noticeSeen, setNoticeSeen] = useState(() => localStorage.getItem("lagrange.notice") === "1");
  return (
    <div className="page">
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <a className="brand" href="/">
          <img src="/favicon.svg" alt="" width="32" height="32" />
          <span>Lagrange</span>
        </a>
        <p className="tagline">What a UK law said on any date, and what changed since you last looked.</p>
      </header>
      {children}
      <footer className="foot">
        <p>Statute text from legislation.gov.uk, Crown copyright, under the Open Government Licence v3.0. Lagrange is a research tool and does not give legal advice.</p>
        <nav aria-label="Legal" className="foot-links">
          <a href="/terms">Terms</a><a href="/privacy">Privacy</a><a href="/cookies">Cookies</a>
        </nav>
        <p>© {new Date().getFullYear()} NAMITE STUDIOS</p>
      </footer>
      {!noticeSeen && (
        <div className="consent" role="region" aria-label="Storage notice">
          <p>Lagrange sets no cookies and runs no analytics. It keeps your team name in this browser so your reviews stay linked. <a href="/cookies">Details</a></p>
          <button type="button" className="consent-ok" onClick={() => { localStorage.setItem("lagrange.notice", "1"); setNoticeSeen(true); }}>OK</button>
        </div>
      )}
    </div>
  );
}
