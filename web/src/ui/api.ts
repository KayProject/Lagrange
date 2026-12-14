export type Version = { label: string; valid_from: string; valid_until: string | null; source_url: string | null };
export type Law = { key: string; title: string; part: string; first_version: string; latest_version: string; versions: number };
export type Act = { act: string; parts: Law[] };
export type Amendment = {
  date: string | null; action: string | null; target: string | null; instrument: string | null;
  instrument_id: string | null; citation: string | null; first_noted_in: string | null;
};
export type Provision = { ref: string; title: string; text: string; order: number; wording_from_version: string; amendments?: Amendment[] };
export type Refusal = { refused: true; reason: string; law: string; date: string; earliest_version?: Version };
export type Wording = Refusal | { refused: false; law: string; title: string; date: string; version: Version; provisions: Provision[] };
export type Segment = { op: "equal" | "delete" | "insert"; text: string };
export type ChangeRecord = { relation_id: string; version: string; kind: string; certified_by: string | null; certified_at: string | null };
export type Change = {
  ref: string; title: string; kind: "added" | "modified" | "removed"; old: string; new: string;
  old_from_version: string | null; new_from_version: string | null; diff: Segment[];
  amendments: Amendment[]; change_records: ChangeRecord[];
};
export type Comparison = {
  refused?: false; law: string; title: string; since: string; until: string; from_version: Version | null;
  to_version: Version; note: string | null; changes: Change[]; summary: Record<"added" | "modified" | "removed", number>;
};
export type TimelineVersion = Version & { index: number; changes: Record<string, number>; provisions_changed: number };
export type Timeline = { law: string; title: string; versions: TimelineVersion[] };
export type Review = { id: string; law: string | null; title: string; reviewed_on: string; summary: string; note: string | null; recorded_at: string };
export type SinceReview =
  | (Comparison & { team: string; review: Review; learned_since_review: { at: string; change: string; id: string | null }[] })
  | { law: string; team: string; review: null; reason: string };
export type History = { law: string; title: string; ref: string; amendments: Amendment[];
  revisions: { revision: number; from: string; version: string; status: string; text: string }[] };

export class ApiError extends Error {}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, { ...init, headers: { "content-type": "application/json", ...init?.headers } });
  } catch {
    throw new ApiError("Lagrange's server could not be reached. Check that it is running, then try again.");
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(body.error || body.detail || `The server answered ${res.status}.`);
  return body as T;
}

const q = (params: Record<string, string>) => new URLSearchParams(params).toString();

export const api = {
  laws: () => call<Act[]>("/api/laws"),
  wording: (law: string, date: string) => call<Wording>(`/api/laws/${law}/wording?${q({ date })}`),
  timeline: (law: string) => call<Timeline>(`/api/laws/${law}/timeline`),
  history: (law: string, ref: string) => call<History>(`/api/laws/${law}/provisions/${encodeURIComponent(ref)}/history`),
  compare: (law: string, from: string, to: string) => call<Comparison | Refusal>(`/api/laws/${law}/compare?${q({ from, to })}`),
  sinceReview: (law: string, team: string) => call<SinceReview | Refusal>(`/api/laws/${law}/since-review?${q({ team })}`),
  reviews: (team: string, law: string) => call<Review[]>(`/api/reviews?${q({ team, law })}`),
  recordReview: (team: string, law: string, reviewed_on: string, note: string) =>
    call<Review>("/api/reviews", { method: "POST", body: JSON.stringify({ team, law, reviewed_on, note: note || null }) }),
  certify: (id: string, by: string) => call<ChangeRecord>(`/api/changes/${id}/certify`, { method: "POST", body: JSON.stringify({ by }) }),
  uncertify: (id: string) => call<ChangeRecord>(`/api/changes/${id}/certify`, { method: "DELETE" }),
};

export const isRefusal = (x: unknown): x is Refusal => !!x && (x as Refusal).refused === true;

export function longDate(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

export const actPart = (title: string) => title.replace(" - ", ", ");

export type Watch = { law: string; title: string; last_review: Review | null; latest_version: string };
export type Answer = {
  answer: string; refused: boolean;
  sources?: { n: number; text: string }[];
  citations?: { ok: boolean; unknown: number[]; uncited: string[]; unsupported: { sentence: string; cited: number[]; missing: string[] }[] };
};

export const more = {
  watchlist: (team: string) => call<Watch[]>(`/api/watchlist?${q({ team })}`),
  watch: (team: string, law: string) => call<{ id: string }>("/api/watchlist", { method: "POST", body: JSON.stringify({ team, law }) }),
  ask: (question: string) => call<Answer>("/api/ask", { method: "POST", body: JSON.stringify({ question }) }),
};
