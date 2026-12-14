"""Question sets: full, smoke, software dev split, and the refusal probes."""

from __future__ import annotations

import re
from datetime import date

import pandas as pd

from .data import load_documents, load_questions

SEED = 20261214
_MONTHS = "January February March April May June July August September October November December".split()
_DATE = re.compile(r"(\d{1,2}) (" + "|".join(_MONTHS) + r") (\d{4})|(\d{4})-(\d{2})-(\d{2})")


def _stratified(df: pd.DataFrame, n: int) -> pd.DataFrame:
    per = n // df.qtype.nunique()
    extra = n - per * df.qtype.nunique()
    parts = [g.sample(per + (i < extra), random_state=SEED) for i, (_, g) in enumerate(df.groupby("qtype"))]
    return pd.concat(parts).sort_values("qid")


def _act_titles() -> dict[str, date]:
    """Each Act's title and the date of its earliest version in the corpus."""
    first: dict[str, date] = {}
    for doc in load_documents("legal").values():
        act = doc.title.split(" - ")[0].strip()
        d = doc.versions[0].valid_from
        first[act] = min(first.get(act, d), d)
    return first


def probes() -> pd.DataFrame:
    """Version-specific questions moved to a date three years before the Act's first version.

    No version of the Act was in force then, so the only correct answer is a refusal.
    """
    acts = _act_titles()
    q = load_questions("legal")
    rows = []
    for r in q[q.qtype == "Version-Specific Content Retrieval"].itertuples():
        act = next(a for a in acts if a in r.question)
        before = acts[act].replace(year=acts[act].year - 3, day=1)
        when = f"{before.day} {_MONTHS[before.month - 1]} {before.year}"
        moved, n = _DATE.subn(lambda m: when if m.group(1) else before.isoformat(), r.question, count=1)
        if n != 1:
            continue
        rows.append({
            "qid": r.qid.replace("leg-", "probe-"),
            "qtype": "Probe: before the Act existed",
            "question": moved,
            "answer": f"No information available. No version of the {act} was in force on {when}; "
                      f"the earliest version is dated {acts[act].isoformat()}.",
        })
    return pd.DataFrame(rows)


def select(dataset: str, name: str) -> pd.DataFrame:
    if name == "probes":
        if dataset != "legal":
            raise SystemExit("probes are built from the legal set")
        return probes()
    q = load_questions(dataset)
    if name == "full":
        return q
    if name == "smoke":
        return _stratified(q, 50)
    if name == "dev":
        if dataset != "software":
            raise SystemExit("the dev split is software only: the legal set is held out")
        return _stratified(q, 120)
    raise SystemExit(f"unknown set {name}")
