"""Lagrange: answer from the version in force on the date asked, or refuse.

1. Parse the question against the document catalog read from the graph.
2. Resolve the read time; when no version was in force then, confirm with
   check_answerable and refuse.
3. Read passages at that time with search(as_of=...), kept to the asked
   document, plus dated change and amendment records for change questions.
4. Answer from that context with the same model as the baseline.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date

from .ingest import Graphs

from . import config
from .data import end_of
from .ingest import slug
from .llm import Client

_WORD = re.compile(r"[a-z0-9]+")
# The provision number in "section 194(3)(a)", "para 21A", "s. 5" or "regulation 12".
_REF = re.compile(r"(?:section|s\.|paragraph|para\.?|regulation|reg\.|article|art\.|rule)?\s*(\d+[A-Z]*)", re.I)
_STOP = set("the a an of in to and or for on at by is was were be what which how does did with as from that this its it version versions".split())

PARSE_SYSTEM = """You map a question about versioned documents onto a catalog.

Catalog lines are: key | title | versions, oldest first.

Return JSON with:
- "documents": the catalog keys the question is about, most likely first, at most 3. [] if none fits.
- "intent": one of
    "content": what a document says, no particular version asked;
    "content_at": what it said in a stated version or on a stated date;
    "version_list": which versions exist, the oldest, the latest, how many, whether one exists;
    "change_between": what changed between two stated versions or dates;
    "change_when": in which version or on what date something was added, removed or changed.
- "date": the date the question asks about as YYYY-MM-DD (for "as in force on", "as it stood on"), else null.
- "versions": version labels the question names, copied exactly from that document's catalog line, oldest first.
- "provision": the section, paragraph or heading the question names, e.g. "21A" or "section 195", else null.
- "query": the question rewritten as search keywords: names, terms and numbers, no filler words."""

ANSWER_SYSTEM = """You answer questions about versioned documents from the context given.

The context comes from the version of each document that was in force at the time the question asks about, and says which version that is. Change records give the kind of change, the version before and after, and the line-level difference (lines starting with - were removed, lines starting with + were added). Amendment records name the instrument that made a change and its date.

Rules:
- Answer only from the context. Be precise and concise, and quote figures, names and references exactly.
- Name the version (its date or number) your answer comes from.
- For "in which version" questions, answer with the version where the item first appears or changes, which is the change record's "to" version.
- For "what changed" questions, describe the difference between the two versions, using the change records and the passages from both versions.
- For questions about the oldest, latest or listed versions, answer from the version list.
- If the context is about the right document but does not settle the question, give the closest supported answer and say what is missing. Do not invent content."""


CITE_RULE = """
- Each context item is numbered. After every sentence that uses one, cite it as [n] or [n, m]. Cite only items that state what the sentence says."""


@dataclass
class DocInfo:
    key: str
    title: str
    versions: list[tuple[str, date]]  # (label, valid_from), oldest first


class Lagrange:
    def __init__(self, client: Client, graphs: Graphs, dataset: str) -> None:
        self.client = client
        self.graphs = graphs
        self.graph = graphs.catalog
        self.dataset = dataset
        self.docs: dict[str, DocInfo] = {}
        self.catalog = ""

    async def load_catalog(self) -> None:
        """Read every document and its versions from the graph."""
        cursor = None
        parts = []
        while True:
            page = await self.graph.entities.list(type="Part", limit=200, cursor=cursor)
            parts += page.items
            cursor = page.next_cursor
            if not cursor:
                break
        for p in parts:
            key = p.properties["document"]
            rels = await self.graph.relations.list(from_entity=p.id, type="PUBLISHED_AS", limit=500)
            versions = sorted(((r.properties["label"], r.event_time.date()) for r in rels.items), key=lambda v: v[1])
            self.docs[key] = DocInfo(key=key, title=p.name, versions=versions)
        lines = [f"{d.key} | {d.title} | {', '.join(v for v, _ in d.versions)}" for d in sorted(self.docs.values(), key=lambda d: d.key)]
        self.catalog = "\n".join(lines)

    async def parse(self, question: str) -> dict:
        user = f"Catalog:\n{self.catalog}\n\nQuestion: {question}"
        out = await self.client.chat_json(PARSE_SYSTEM, user)
        out["documents"] = [d for d in out.get("documents") or [] if d in self.docs][:3]
        return out

    # -- reads -------------------------------------------------------------

    def _version(self, doc: DocInfo, label: str) -> tuple[str, date] | None:
        norm = lambda s: re.sub(r"[^a-z0-9.]", "", s.lower().removeprefix("v").removeprefix("go")).strip(".")
        want = norm(label)
        for v in doc.versions:
            if norm(v[0]) == want:
                return v
        for v in doc.versions:  # "2.5" names the first release of the 2.5 series
            if norm(v[0]).startswith(want + "."):
                return v
        return None

    def _in_force(self, doc: DocInfo, on: date) -> tuple[str, date] | None:
        live = [v for v in doc.versions if v[1] <= on]
        return live[-1] if live else None

    async def passages(self, query: str, doc: DocInfo, at: date | None, k: int = config.TOP_K) -> list[str]:
        graph = await self.graphs.doc(doc.key)
        result = await graph.search(query, kinds=["passage"], as_of=end_of(at) if at else None, k=k)
        hits = [h for h in result.hits if h.passage]
        label = self._in_force(doc, at)[0] if at else doc.versions[-1][0]
        return [f"--- {doc.title}, version {label} ---\n[section: {h.passage.section}]\n{h.passage.text}" for h in hits]

    async def wording(self, doc: DocInfo, provision: str | None, on: date | None) -> list[str]:
        """The exact wording of the provision the question names, as in force on the date (or now)."""
        if not provision:
            return []
        m = _REF.search(provision)
        want = slug(m.group(1)) if m else None
        words = slug(provision)
        result = await self.graph.neighbors(f"part:{slug(doc.key)}", direction="in", types=["IN_PART"],
                                            as_of=end_of(on) if on else None, limit=2000)
        hits = []
        for r in result.relations:
            p = r.properties
            if p.get("status") != "in force":
                continue
            ref, title = slug(p.get("ref", "")), slug(p.get("title", ""))
            if (want and ref == want) or (not want and len(words) > 3 and words in f"{ref}-{title}"):
                hits.append(p)
        label = self._in_force(doc, on)[0] if on and self._in_force(doc, on) else doc.versions[-1][0]
        return [f"--- {doc.title}, version {label}: provision {p['ref']} {p.get('title', '')}, exact wording in force ---\n"
                f"{p.get('text', '')[:4000]}" for p in hits[:2]]

    async def _part_holding(self, doc: DocInfo, provision: str | None, on: date | None, trace: dict) -> DocInfo:
        """When the named provision is not in the chosen Part, use the Part of the same Act that holds it."""
        if not provision or not _REF.search(provision) or await self.wording(doc, provision, on):
            return doc
        act = doc.title.split(" - ")[0]
        for other in self.docs.values():
            if other.key != doc.key and other.title.split(" - ")[0] == act and await self.wording(other, provision, on):
                trace["moved_to_part"] = other.key
                return other
        return doc

    async def changes(self, doc: DocInfo, question: str, provision: str | None,
                      between: tuple[date, date] | None, limit: int = 8) -> list[str]:
        records = []
        for label, start in doc.versions[1:]:
            if between and not (between[0] < start <= between[1]):
                continue
            rels = await self.graph.relations.list(to_entity=version_id_for(doc, label), type="CHANGED_IN", limit=500)
            records += rels.items
        terms = {w for w in _WORD.findall(question.lower()) if w not in _STOP}
        ref = slug(provision.split()[-1]) if provision else None

        def score(r) -> float:
            text = f"{r.from_entity} {r.properties.get('diff', '')}".lower()
            s = sum(w in text for w in terms)
            if ref and r.from_entity.endswith(f"#{ref}"):
                s += 100
            return s

        records.sort(key=score, reverse=True)
        out = []
        for r in records[:limit]:
            p = r.properties
            name = r.from_entity.split("#", 1)[-1]
            out.append(f"CHANGE {p['kind']} | {name} | {p['from_version']} -> {p['to_version']}\n{p.get('diff', '')[:1500]}")
            notes = await self.graph.relations.list(from_entity=r.from_entity, type="AMENDED_BY", limit=50)
            for n in notes.items[:6]:
                amendment = await self.graph.entities.get(n.to_entity)
                if amendment:
                    a = amendment.properties
                    out.append(f"AMENDMENT {a.get('target', '')} {a.get('action', '')} on {a.get('date', '')} by {a.get('citation', '')}")
        return list(dict.fromkeys(out))

    # -- answer ------------------------------------------------------------

    async def answer(self, question: str, cite: bool = False) -> dict:
        """Answer a question; with cite, number the sources, cite them, and check the citations."""
        self._cite = cite
        parsed = await self.parse(question)
        trace: dict = {"parsed": parsed}
        docs = [self.docs[k] for k in parsed["documents"]]
        query = parsed.get("query") or question
        intent = parsed.get("intent") or "content"
        if not docs:
            trace["route"] = "no-document"
            return await self._generate(question, ["(no document matched)"], [], trace)

        doc = docs[0]
        asked = _parse_date(parsed.get("date"))
        doc = await self._part_holding(doc, parsed.get("provision"), asked, trace)
        named = [v for v in (self._version(doc, label) for label in parsed.get("versions") or []) if v]
        if asked is None and intent == "content_at" and named:
            asked = named[0][1]

        # Refuse when no version of the document was in force on the date asked.
        if asked is not None and intent in ("content_at", "content") and self._in_force(doc, asked) is None:
            graph = await self.graphs.doc(doc.key)
            report = await graph.check_answerable(question, terms=[doc.title], as_of=end_of(asked))
            trace["answerable"] = report.verdict
            if report.verdict != "answerable":
                first = doc.versions[0]
                return {
                    "answer": f"No version of {doc.title} was in force on {asked.isoformat()}: the earliest "
                              f"version is dated {first[0]}. I cannot answer from a version that did not exist yet.",
                    "refused": True, "trace": trace,
                }

        version_lines = [f"{doc.title}: versions {', '.join(v for v, _ in doc.versions)} "
                         f"(oldest {doc.versions[0][0]}, latest {doc.versions[-1][0]}, {len(doc.versions)} in total)"]
        context: list[str] = []
        if intent == "version_list":
            context = await self.passages(query, doc, None, k=2)
        elif intent == "change_between":
            ends = sorted(v[1] for v in named) if len(named) >= 2 else None
            if ends is None and asked:
                ends = [asked, doc.versions[-1][1]]
            if ends:
                context += await self.wording(doc, parsed.get("provision"), ends[0])
                context += await self.wording(doc, parsed.get("provision"), ends[-1])
                context += await self.passages(query, doc, ends[0], k=3)
                context += await self.passages(query, doc, ends[-1], k=3)
            context += await self.changes(doc, question, parsed.get("provision"), (ends[0], ends[-1]) if ends else None)
        elif intent == "change_when":
            context += await self.changes(doc, question, parsed.get("provision"), None)
            context += await self.passages(query, doc, None, k=3)
        else:
            context = await self.wording(doc, parsed.get("provision"), asked)
            context += await self.passages(query, doc, asked, k=config.TOP_K)
        for other in docs[1:2]:
            context += await self.passages(query, other, asked if asked else None, k=2)
        trace["route"] = intent
        trace["read_at"] = asked.isoformat() if asked else None
        return await self._generate(question, version_lines, context, trace)

    async def _generate(self, question: str, versions: list[str], context: list[str], trace: dict) -> dict:
        cite = getattr(self, "_cite", False)
        if cite and context:
            body = "\n\n".join(f"[{n}] {item}" for n, item in enumerate(context, 1))
            system = ANSWER_SYSTEM + CITE_RULE
        else:
            body = "\n\n".join(context) if context else "No relevant context was found."
            system = ANSWER_SYSTEM
        user = f"Version list:\n{chr(10).join(versions)}\n\nContext:\n{body}\n\nQuestion: {question}"
        text = await self.client.chat(system, user)
        trace["context_items"] = len(context)
        out = {"answer": text, "refused": False, "trace": json.loads(json.dumps(trace, default=str))}
        if cite:
            evidence = [{"n": n, "kind": "passage", "id": f"source-{n}", "text": item}
                        for n, item in enumerate(context, 1)]
            report = await self.graph.check_citations(text, evidence)
            out["sources"] = evidence
            out["citations"] = report.model_dump(mode="json")
        return out


def version_id_for(doc: DocInfo, label: str) -> str:
    return f"version:{slug(doc.key)}@{slug(label)}"


def _parse_date(value) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None
