"""What compliance teams ask of Lagrange, answered from the SelfGraph graph.

Nothing here calls a model except `ask`. Each answer carries the version it
read, the dates that version was in force, and the source text it came from.
"""

from __future__ import annotations

import asyncio
import difflib
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone

from selfgraph import NotFoundError

from .data import end_of, load_documents
from .ingest import Graphs, part_id, provision_id, slug
from .pipeline import Lagrange

_SOURCE = re.compile(r"^Source:\s*(\S+)", re.M)
# legislation.gov.uk appends territorial extent to headings, e.g. "CharitiesE+W+S" or "DutiesU.K."
_EXTENT = re.compile(r"(?:U\.K\.|(?:E|W|S|N\.I\.)(?:\+(?:E|W|S|N\.I\.))*)\s*$")


def body(text: str) -> str:
    """Provision text without its leading heading line, which repeats the number and title."""
    first, _, rest = text.partition("\n")
    return rest.strip() if first.startswith("#") else text


def tidy_title(title: str) -> str:
    return _EXTENT.sub("", title or "").strip()


class Refusal(Exception):
    """No version of the law applies to the date asked."""

    def __init__(self, payload: dict) -> None:
        super().__init__(payload["reason"])
        self.payload = payload


@dataclass
class VersionInfo:
    label: str
    valid_from: date
    valid_until: date | None  # the day before the next version took effect, or None while current
    source_url: str | None


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def _words(text: str) -> list[str]:
    return re.findall(r"\s+|[^\s]+", text)


def word_diff(old: str, new: str) -> list[dict]:
    """Word-level segments of old against new: equal, delete (old only) and insert (new only)."""
    a, b = _words(old), _words(new)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            out.append({"op": "equal", "text": "".join(a[i1:i2])})
            continue
        if i2 > i1:
            out.append({"op": "delete", "text": "".join(a[i1:i2])})
        if j2 > j1:
            out.append({"op": "insert", "text": "".join(b[j1:j2])})
    return out


class Service:
    def __init__(self, graphs: Graphs, dataset: str = "legal", answerer: Lagrange | None = None) -> None:
        self.graphs = graphs
        self.graph = graphs.catalog
        self.dataset = dataset
        self.answerer = answerer
        self.docs = {}
        self.urls: dict[tuple[str, str], str] = {}

    async def load(self) -> None:
        catalog = Lagrange(None, self.graphs, self.dataset)
        await catalog.load_catalog()
        self.docs = catalog.docs
        if self.answerer is not None:
            self.answerer.docs, self.answerer.catalog = catalog.docs, catalog.catalog
        for key, doc in load_documents(self.dataset).items():
            for v in doc.versions:
                m = _SOURCE.search(v.text[:600])
                if m:
                    self.urls[(key, v.label)] = m.group(1)

    # -- catalog -----------------------------------------------------------

    def _doc(self, key: str):
        if key not in self.docs:
            raise NotFoundError("Law", key, f"No law with key {key!r}")
        return self.docs[key]

    def versions(self, key: str) -> list[VersionInfo]:
        doc = self._doc(key)
        out = []
        for i, (label, start) in enumerate(doc.versions):
            nxt = doc.versions[i + 1][1] if i + 1 < len(doc.versions) else None
            until = date.fromordinal(nxt.toordinal() - 1) if nxt else None
            out.append(VersionInfo(label, start, until, self.urls.get((key, label))))
        return out

    def in_force(self, key: str, on: date) -> VersionInfo | None:
        live = [v for v in self.versions(key) if v.valid_from <= on]
        return live[-1] if live else None

    def laws(self) -> list[dict]:
        acts: dict[str, list[dict]] = {}
        for key, doc in sorted(self.docs.items()):
            act, _, part = doc.title.partition(" - ")
            acts.setdefault(act, []).append({
                "key": key, "title": doc.title, "part": part or doc.title,
                "first_version": _iso(doc.versions[0][1]), "latest_version": _iso(doc.versions[-1][1]),
                "versions": len(doc.versions),
            })
        return [{"act": act, "parts": parts} for act, parts in acts.items()]

    def _version_json(self, v: VersionInfo | None) -> dict | None:
        if v is None:
            return None
        return {"label": v.label, "valid_from": _iso(v.valid_from), "valid_until": _iso(v.valid_until),
                "source_url": v.source_url}

    async def _refuse(self, key: str, on: date) -> None:
        """Raise a plain refusal when no version of the Part was in force on the date."""
        doc = self._doc(key)
        graph = await self.graphs.doc(key)
        report = await graph.check_answerable(f"{doc.title} as in force on {on.isoformat()}", terms=[doc.title],
                                              as_of=end_of(on))
        first = self.versions(key)[0]
        raise Refusal({
            "refused": True,
            "reason": f"No version of {doc.title} was in force on {on.isoformat()}. "
                      f"The earliest version in the record took effect on {first.valid_from.isoformat()}.",
            "law": key, "date": on.isoformat(), "earliest_version": self._version_json(first),
            "check_answerable": report.verdict,
        })

    # -- wording -----------------------------------------------------------

    async def _provisions_at(self, key: str, on: date) -> dict[str, dict]:
        """The provisions in force on a date, from the IN_PART relation versions valid then."""
        result = await self.graph.neighbors(part_id(self._doc(key)), direction="in", types=["IN_PART"],
                                            as_of=end_of(on), limit=2000)
        out = {}
        for r in result.relations:
            p = r.properties
            if p.get("status") == "in force":
                out[p["ref"]] = {"ref": p["ref"], "title": tidy_title(p.get("title", "")), "text": body(p.get("text", "")),
                                 "order": p.get("order", 0), "wording_from_version": p.get("version"),
                                 "relation_id": r.id, "revision": r.revision}
        return out

    async def wording(self, key: str, on: date, provision: str | None = None) -> dict:
        doc = self._doc(key)
        version = self.in_force(key, on)
        if version is None:
            await self._refuse(key, on)
        provisions = await self._provisions_at(key, on)
        items = sorted(provisions.values(), key=lambda p: p["order"])
        if provision:
            want = slug(provision.split()[-1])
            items = [p for p in items if slug(p["ref"]) == want]
            if not items:
                return {"refused": True, "law": key, "date": on.isoformat(), "version": self._version_json(version),
                        "reason": f"{doc.title} as in force on {on.isoformat()} has no provision {provision}."}
            for p in items:
                p["amendments"] = await self.amendments(key, p["ref"], until=on)
        return {"refused": False, "law": key, "title": doc.title, "date": on.isoformat(),
                "version": self._version_json(version), "provisions": items}

    async def amendments(self, key: str, ref: str, since: date | None = None, until: date | None = None) -> list[dict]:
        """Amendment notes on a provision, with the instrument that made each, optionally within (since, until]."""
        pid = provision_id(self._doc(key), ref)
        rels = await self.graph.relations.list(from_entity=pid, type="AMENDED_BY", limit=200)
        out, seen = [], set()
        for r in rels.items:
            on = date.fromisoformat(r.properties.get("date", "1900-01-01"))
            if (since and on <= since) or (until and on > until):
                continue
            a = await self.graph.entities.get(r.to_entity)
            if a is None:
                continue
            p = a.properties
            made = await self.graph.relations.list(from_entity=a.id, type="MADE_BY", limit=1)
            instrument = await self.graph.entities.get(made.items[0].to_entity) if made.items else None
            row = {"date": p.get("date"), "action": p.get("action"), "target": p.get("target"),
                   "instrument": instrument.name if instrument else None,
                   "instrument_id": instrument.id if instrument else None, "citation": p.get("citation"),
                   "first_noted_in": p.get("first_noted_in")}
            sig = (row["date"], row["action"], row["target"], row["instrument"])
            if sig not in seen:
                seen.add(sig)
                out.append(row)
        return sorted(out, key=lambda r: r["date"] or "")

    async def history(self, key: str, ref: str) -> dict:
        """Every wording a provision has had, from relations.versions on its IN_PART relation."""
        doc = self._doc(key)
        rels = await self.graph.relations.list(from_entity=provision_id(doc, ref), type="IN_PART", limit=5,
                                               include_invalidated=True)
        if not rels.items:
            raise NotFoundError("Provision", ref, f"{doc.title} has no provision {ref}")
        revisions = await self.graph.relations.versions(rels.items[0].id)
        rows = sorted(revisions, key=lambda v: v.event_time)
        return {"law": key, "title": doc.title, "ref": ref,
                "revisions": [{"revision": v.revision, "from": _iso(v.event_time.date()),
                               "version": v.properties.get("version"), "status": v.properties.get("status"),
                               "text": body(v.properties.get("text", ""))} for v in rows],
                "amendments": await self.amendments(key, ref)}

    # -- comparisons -------------------------------------------------------

    async def timeline(self, key: str) -> dict:
        """Each version with what changed in it and the instruments behind those changes."""
        doc = self._doc(key)
        out = []
        for i, v in enumerate(self.versions(key)):
            vid = f"version:{slug(doc.key)}@{slug(v.label)}"
            changed = await self.graph.relations.list(to_entity=vid, type="CHANGED_IN", limit=1000)
            kinds: dict[str, int] = {}
            for r in changed.items:
                kinds[r.properties.get("kind", "")] = kinds.get(r.properties.get("kind", ""), 0) + 1
            out.append({**self._version_json(v), "index": i,
                        "changes": {} if i == 0 else kinds,
                        "provisions_changed": 0 if i == 0 else len(changed.items)})
        return {"law": key, "title": doc.title, "versions": out}

    async def compare(self, key: str, since: date, until: date) -> dict:
        """Every provision whose wording differs between two dates, old and new side by side, with amendments."""
        doc = self._doc(key)
        if until < since:
            since, until = until, since
        old_v, new_v = self.in_force(key, since), self.in_force(key, until)
        if new_v is None:
            await self._refuse(key, until)
        note = None
        if old_v is None:
            note = (f"No version of {doc.title} was in force on {since.isoformat()}; the comparison starts from "
                    f"its first version, {self.versions(key)[0].valid_from.isoformat()}, and lists every provision as added.")
        old, new = await asyncio.gather(
            self._provisions_at(key, since) if old_v else asyncio.sleep(0, result={}),
            self._provisions_at(key, until),
        )
        changes = []
        for ref in sorted(set(old) | set(new), key=lambda r: (new.get(r) or old.get(r))["order"]):
            a, b = old.get(ref), new.get(ref)
            if a and b and a["text"] == b["text"]:
                continue
            kind = "added" if a is None else "removed" if b is None else "modified"
            changes.append({
                "ref": ref, "title": (b or a)["title"], "kind": kind,
                "old": a["text"] if a else "", "new": b["text"] if b else "",
                "old_from_version": a["wording_from_version"] if a else None,
                "new_from_version": b["wording_from_version"] if b else None,
                "diff": word_diff(a["text"] if a else "", b["text"] if b else ""),
                "amendments": await self.amendments(key, ref, since=since, until=until),
                "change_records": await self._change_records(key, ref, since, until),
            })
        return {"law": key, "title": doc.title, "since": since.isoformat(), "until": until.isoformat(),
                "from_version": self._version_json(old_v), "to_version": self._version_json(new_v),
                "note": note, "changes": changes,
                "summary": {k: sum(c["kind"] == k for c in changes) for k in ("added", "modified", "removed")}}

    async def _change_records(self, key: str, ref: str, since: date, until: date) -> list[dict]:
        """The CHANGED_IN records for a provision in (since, until], with their certification."""
        rels = await self.graph.relations.list(from_entity=provision_id(self._doc(key), ref), type="CHANGED_IN",
                                               limit=200)
        out = []
        for r in rels.items:
            on = r.event_time.date()
            if since < on <= until:
                out.append({"relation_id": r.id, "version": r.properties.get("to_version"),
                            "kind": r.properties.get("kind"), "certified_by": r.certified_by,
                            "certified_at": r.certified_at.isoformat() if r.certified_at else None})
        return out

    # -- reviews, watchlists, sign-off ---------------------------------------

    async def _team(self, team: str) -> str:
        tid = f"team:{slug(team)}"
        if await self.graph.entities.get(tid) is None:
            await self.graph.insert.facts({"entities": [{"id": tid, "type": "Team", "name": team}]})
        return tid

    async def record_review(self, team: str, key: str, reviewed_on: date, note: str | None = None) -> dict:
        """Save a team's review of a law as of a date, as a SelfGraph decision trace."""
        doc = self._doc(key)
        tid = await self._team(team)
        version = self.in_force(key, reviewed_on)
        did = f"decision:review-{slug(team)}-{slug(key)}-{reviewed_on.isoformat()}"
        existing = await self.graph.decisions.get(did)
        if existing is not None:  # the same review saved again
            return self._review_json(existing)
        trace = await self.graph.decisions.create(
            f"Review of {doc.title}", id=did, actor_entity=tid, outcome_entity=part_id(doc),
            summary=f"Version {version.label}, in force from {version.valid_from.isoformat()}" if version
                    else "Before the first version in the record",
            rationale=note, event_time=datetime(reviewed_on.year, reviewed_on.month, reviewed_on.day,
                                                tzinfo=timezone.utc))
        return self._review_json(trace)

    def _review_json(self, d) -> dict:
        return {"id": d.id, "law": next((k for k, doc in self.docs.items() if part_id(doc) == d.outcome_entity), None),
                "title": d.title, "reviewed_on": d.event_time.date().isoformat() if d.event_time else None,
                "summary": d.summary, "note": d.rationale, "recorded_at": d.created_at.isoformat()}

    async def reviews(self, team: str, key: str | None = None) -> list[dict]:
        tid = f"team:{slug(team)}"
        page = await self.graph.decisions.list(actor_entity=tid, limit=500)
        rows = [self._review_json(d) for d in page.items]
        if key:
            rows = [r for r in rows if r["law"] == key]
        return sorted(rows, key=lambda r: r["reviewed_on"] or "", reverse=True)

    async def since_review(self, team: str, key: str, today: date | None = None) -> dict:
        """What changed in a law since the team's last review: changes in force, and records learned since."""
        today = today or date.today()
        past = await self.reviews(team, key)
        if not past:
            return {"law": key, "team": team, "review": None,
                    "reason": f"{team} has no recorded review of this law. Record one to start tracking changes."}
        last = past[0]
        reviewed_on = date.fromisoformat(last["reviewed_on"])
        report = await self.compare(key, reviewed_on, today)
        learned = await self.graph.diff(last["recorded_at"], entity=part_id(self._doc(key)))
        report.update({
            "team": team, "review": last,
            "learned_since_review": [{"at": e.at.isoformat(), "change": e.change, "id": getattr(e.record, "id", None)}
                                     for e in learned.timeline() if e.change.startswith(("relation", "source"))],
        })
        return report

    async def watch(self, team: str, key: str) -> dict:
        tid = await self._team(team)
        law = part_id(self._doc(key))
        page = await self.graph.preferences.list(tid, key="watches")
        pref = next((p for p in page.items if p.value_entity == law), None)  # already on the list
        if pref is None:
            pref = await self.graph.preferences.create(tid, "watches", law, strength=1.0)
        return {"team": team, "law": key, "id": pref.id}

    async def watchlist(self, team: str) -> list[dict]:
        page = await self.graph.preferences.list(f"team:{slug(team)}", key="watches")
        keys = {part_id(doc): k for k, doc in self.docs.items()}
        out = []
        for p in page.items:
            key = keys.get(p.value_entity)
            if key:
                past = await self.reviews(team, key)
                out.append({"law": key, "title": self.docs[key].title,
                            "last_review": past[0] if past else None,
                            "latest_version": _iso(self.docs[key].versions[-1][1])})
        return out

    async def certify(self, relation_id: str, by: str) -> dict:
        r = await self.graph.relations.certify(relation_id, by=by)
        return {"relation_id": r.id, "certified_by": r.certified_by,
                "certified_at": r.certified_at.isoformat() if r.certified_at else None}

    async def uncertify(self, relation_id: str) -> dict:
        r = await self.graph.relations.uncertify(relation_id)
        return {"relation_id": r.id, "certified_by": r.certified_by}

    # -- impact and health ---------------------------------------------------

    async def instrument_impact(self, instrument_id: str) -> dict:
        """Every provision an amending Act or instrument changed, walking the graph backwards from it."""
        start = await self.graph.entities.get(instrument_id)
        if start is None:
            raise NotFoundError("Instrument", instrument_id, f"No instrument {instrument_id}")
        result = await self.graph.neighbors(instrument_id, depth=2, direction="in", types=["MADE_BY", "AMENDED_BY"],
                                            limit=1000)
        names = {n.entity.id: n.entity for n in result.neighbors}
        rows = []
        for r in result.relations:
            if r.type != "AMENDED_BY":
                continue
            target, amendment = names.get(r.from_entity), names.get(r.to_entity)
            if target is None or amendment is None:
                continue
            rows.append({"provision": tidy_title(target.name), "law": target.properties.get("document"),
                         "ref": target.properties.get("ref"), "date": amendment.properties.get("date"),
                         "action": amendment.properties.get("action"), "target": amendment.properties.get("target")})
        return {"instrument": start.name, "id": start.id,
                "changes": sorted(rows, key=lambda r: (r["date"] or "", r["law"] or ""))}

    async def check_readiness(self) -> None:
        """Run SelfGraph's readiness report once; it reads the whole namespace, so it is cached."""
        r = await self.graph.readiness()
        self.readiness = {"ready": r.ready, "reachable": r.reachable, "namespace": r.namespace, "counts": r.counts,
                          "lint": [{"code": x.code, "count": x.count} for x in r.lint]}

    async def health(self) -> dict:
        return {"laws": len(self.docs), "readiness": getattr(self, "readiness", None) or "checking"}

    async def ask(self, question: str) -> dict:
        if self.answerer is None:
            raise RuntimeError("no model configured")
        return await self.answerer.answer(question, cite=True)
