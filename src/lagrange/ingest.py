"""Load a corpus into SelfGraph on HydraDB as dated, versioned facts. No model calls.

Each document version is inserted as the next version of one source, at the
version's date, so `as_of` reads passages and relations from the version in
force then. A catalog source holds the version list, the provision-level
changes between consecutive versions, and the amendment notes, each dated.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import time

from selfgraph import HydraDBStore, SelfGraph

from . import config
from .data import Document, load_documents, start_of
from .ontology import SCHEMA
from .structure import Provision, amendments, change, clean, legal_provisions, software_provisions


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:120]


class Graphs:
    """One HydraDB connection: the dataset's catalog namespace, and one namespace per document.

    A document's versions live in their own namespace, so a dated passage search
    scans only that document's versions.
    """

    def __init__(self, dataset: str) -> None:
        token = config.HYDRADB_TOKEN.read_text().strip()
        self.store = HydraDBStore(config.SELFGRAPH_URI, auth=token)
        self.dataset = dataset
        self.catalog = self._graph(f"lagrange-{dataset}")
        self._docs: dict[str, SelfGraph] = {}

    def _graph(self, namespace: str) -> SelfGraph:
        return SelfGraph(self.store, namespace=namespace, schema=SCHEMA, schema_mode="warn", extraction="regex",
                         resolver="exact", contradiction="off")

    async def doc(self, key: str) -> SelfGraph:
        if key not in self._docs:
            graph = self._graph(f"lagrange-{self.dataset}/{key}")
            await graph.initialize()
            self._docs[key] = graph
        return self._docs[key]

    async def __aenter__(self) -> Graphs:
        await self.catalog.initialize()
        return self

    async def __aexit__(self, *exc) -> None:
        await self.catalog.close()


def open_graph(dataset: str) -> Graphs:
    return Graphs(dataset)


def part_id(doc: Document) -> str:
    return f"part:{slug(doc.key)}"


def version_id(doc: Document, label: str) -> str:
    return f"version:{slug(doc.key)}@{slug(label)}"


def provision_id(doc: Document, ref: str) -> str:
    return f"provision:{slug(doc.key)}#{slug(ref)}"


def entities_by_id(entities: list[dict]) -> dict[str, dict]:
    return {e["id"]: e for e in entities}


def group_title(doc: Document) -> str:
    return doc.title.split(" - ")[0].strip() if " - " in doc.title else doc.group


def _provisions(dataset: str, text: str) -> list[Provision]:
    return legal_provisions(text) if dataset == "legal" else software_provisions(text)


def _provision_entity(doc: Document, p: Provision) -> dict:
    return {
        "id": provision_id(doc, p.ref),
        "type": "Provision",
        "name": f"{doc.title} {p.ref} {p.title}".strip()[:300],
        "properties": {"document": doc.key, "ref": p.ref, "title": p.title[:300]},
    }


async def ingest_document(graphs: Graphs, dataset: str, doc: Document) -> dict:
    text_graph = await graphs.doc(doc.key)
    pid = part_id(doc)
    gid = f"group:{slug(group_title(doc))}"
    part = {"id": pid, "type": "Part", "name": doc.title, "aliases": [doc.key],
            "properties": {"document": doc.key, "versions": [v.label for v in doc.versions]}}
    entities = [
        {"id": gid, "type": "Group", "name": group_title(doc)},
        part,
    ]
    relations = [{"from_entity": gid, "type": "HAS_PART", "to_entity": pid,
                  "event_time": start_of(doc.versions[0].valid_from).isoformat()}]
    before: dict[str, Provision] = {}
    seen_notes: set[tuple] = set()
    stats = {"versions": 0, "provisions": 0, "changes": 0, "amendments": 0}
    for i, v in enumerate(doc.versions):
        at = start_of(v.valid_from)
        vid = version_id(doc, v.label)
        text = clean(v.text)
        provs = _provisions(dataset, text)
        now = {p.ref: p for p in provs}
        entities.append({"id": vid, "type": "Version", "name": f"{doc.title} version {v.label}",
                         "properties": {"document": doc.key, "label": v.label, "ordinal": i,
                                        "valid_from": v.valid_from.isoformat()}})
        relations.append({"from_entity": pid, "type": "PUBLISHED_AS", "to_entity": vid, "event_time": at.isoformat(),
                          "properties": {"label": v.label, "ordinal": i}})
        prev_label = doc.versions[i - 1].label if i else None
        for ref in list(dict.fromkeys([*before, *now])):
            old, new = before.get(ref), now.get(ref)
            if old is not None and new is not None and old.digest == new.digest:
                continue
            kind, diff = change(old, new)
            if i == 0:
                kind = "present in first version"
            entities.append(_provision_entity(doc, new or old))
            relations.append({"from_entity": provision_id(doc, ref), "type": "CHANGED_IN", "to_entity": vid,
                              "event_time": at.isoformat(),
                              "properties": {"kind": kind, "from_version": prev_label or "", "to_version": v.label,
                                             "diff": diff if i else ""}})
            stats["changes"] += i > 0
        for a in amendments(text) if dataset == "legal" else []:
            key = (a.marker, a.target, a.on, a.instrument)
            if key in seen_notes:
                continue
            seen_notes.add(key)
            owner = next((p for p in provs if f"[{a.marker}]" in p.text), None)
            src = provision_id(doc, owner.ref) if owner else pid
            if owner:
                entities.append(_provision_entity(doc, owner))
            aid = f"amendment:{slug(doc.key)}-{a.marker.lower()}-{a.on.isoformat()}"
            iid = f"instrument:{slug(a.instrument)}"
            entities += [
                {"id": aid, "type": "Amendment", "name": f"{a.target} {a.action} by {a.instrument}"[:300],
                 "properties": {"action": a.action, "target": a.target, "date": a.on.isoformat(),
                                "citation": a.citation, "first_noted_in": v.label}},
                {"id": iid, "type": "Instrument", "name": a.instrument},
            ]
            relations += [
                {"from_entity": src, "type": "AMENDED_BY", "to_entity": aid, "event_time": start_of(a.on).isoformat(),
                 "properties": {"action": a.action, "date": a.on.isoformat(), "first_noted_in": v.label}},
                {"from_entity": aid, "type": "MADE_BY", "to_entity": iid, "event_time": start_of(a.on).isoformat()},
            ]
            stats["amendments"] += 1
        # The version's text as the next version of the document's source.
        # One relation per version: replace_source retires it when the next version takes effect.
        version_facts = {
            "entities": [part, entities_by_id(entities)[vid]],
            "relations": [{"from_entity": pid, "type": "IN_FORCE_AS", "to_entity": vid,
                           "properties": {"label": v.label, "provisions": len(provs)}}],
        }
        await text_graph.insert.text(text, source_id=f"doc:{doc.key}", event_time=at, replace_source=True,
                                chunking="markdown", facts=version_facts,
                                metadata={"document": doc.key, "version": v.label})
        before = now
        stats["versions"] += 1
        stats["provisions"] += len(provs)
    entities = list({e["id"]: e for e in entities}.values())
    await graphs.catalog.insert.facts({"entities": entities, "relations": relations}, source_id=f"catalog:{doc.key}")
    return stats


async def ingest_wording(graphs: Graphs, dataset: str, doc: Document) -> int:
    """Write each provision's wording as one IN_PART relation, revised at each version that changes it.

    The revision's event_time is the version date, so neighbors(part, as_of=date) returns the
    provisions in force on that date with their exact text, and relations.versions() is a
    provision's history. A provision that disappears gets a revision marked repealed.
    """
    pid = part_id(doc)
    before: dict[str, Provision] = {}
    writes = 0
    for i, v in enumerate(doc.versions):
        at = start_of(v.valid_from).isoformat()
        provs = _provisions(dataset, clean(v.text))
        now = {p.ref: p for p in provs}
        order = {p.ref: n for n, p in enumerate(provs)}
        entities, relations = [], []
        for ref, p in now.items():
            if ref in before and before[ref].digest == p.digest:
                continue
            entities.append(_provision_entity(doc, p))
            relations.append({"from_entity": provision_id(doc, ref), "type": "IN_PART", "to_entity": pid,
                              "event_time": at,
                              "properties": {"status": "in force", "version": v.label, "order": order[ref],
                                             "ref": ref, "title": p.title[:300], "text": p.text[:20000],
                                             "digest": p.digest}})
        for ref, p in before.items():
            if ref not in now:
                relations.append({"from_entity": provision_id(doc, ref), "type": "IN_PART", "to_entity": pid,
                                  "event_time": at,
                                  "properties": {"status": "repealed", "version": v.label, "order": -1, "ref": ref,
                                                 "title": p.title[:300], "text": "", "digest": ""}})
        if relations:
            await graphs.catalog.insert.facts({"entities": entities, "relations": relations},
                                              source_id=f"wording:{doc.key}")
            writes += len(relations)
        before = now
    return writes


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="legal", choices=["legal", "software"])
    ap.add_argument("--only", help="ingest one document key")
    ap.add_argument("--wording", action="store_true", help="write provision wording only")
    args = ap.parse_args()
    docs = load_documents(args.dataset)
    keys = [args.only] if args.only else sorted(docs)
    start = time.perf_counter()
    async with open_graph(args.dataset) as graphs:
        for n, key in enumerate(keys, 1):
            t = time.perf_counter()
            if args.wording:
                stats = {"wording_revisions": await ingest_wording(graphs, args.dataset, docs[key])}
            else:
                stats = await ingest_document(graphs, args.dataset, docs[key])
                stats["wording_revisions"] = await ingest_wording(graphs, args.dataset, docs[key])
            print(f"[{n}/{len(keys)}] {key} {stats} {time.perf_counter() - t:.1f}s", flush=True)
    print(f"ingested {len(keys)} documents in {time.perf_counter() - start:.0f}s")


if __name__ == "__main__":
    asyncio.run(main())
