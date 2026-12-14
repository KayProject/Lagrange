"""Questions, chunks and per-document version histories for both datasets."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import cache

import pandas as pd

from .config import DATA

QUESTION_TYPES = [
    "Content Retrieval",
    "Content Retrieval Complex",
    "Version-Specific Content Retrieval",
    "Version Listing & Inquiry",
    "Change Retrieval (e)",
    "Change Retrieval (i)",
]

_HEADER_VERSION = re.compile(r"^Version:\s*(\S+)", re.M)
_HEADER_TITLE = re.compile(r"^#\s+(.+)$", re.M)
# Software versions have no dates; each one is placed on an ordinal day so the
# same valid-time reads work on both corpora.
_SOFTWARE_EPOCH = date(2000, 1, 1)


@dataclass
class Version:
    label: str  # the version as people write it: an ISO date, or "1.21.0"
    raw: str  # the dataset's version key
    valid_from: date  # when this version takes effect on the valid-time axis
    path: str
    text: str = field(repr=False, default="")


@dataclass
class Document:
    key: str  # e.g. finance_act_2003__part_1
    title: str  # e.g. Finance Act 2003 - Part 1
    group: str  # act or project
    versions: list[Version]  # oldest first


def load_questions(dataset: str) -> pd.DataFrame:
    df = pd.read_parquet(DATA / dataset / "evaluation" / "evaluation_set.parquet")
    df.columns = [c.lower() for c in df.columns]
    df = df.rename(columns={"type": "qtype"}).reset_index(names="qid")
    df["qid"] = df["qid"].map(lambda i: f"{dataset[:3]}-{i:04d}")
    return df[["qid", "qtype", "question", "answer"]]


@cache
def load_chunks(dataset: str) -> pd.DataFrame:
    df = pd.read_parquet(DATA / dataset / "chunks" / "chunks.parquet")
    return df.reset_index(drop=True)


def _version_key(label: str) -> tuple:
    """Order software versions such as go1.21.0, 0.10.x, 2.0.0rc5, jazzy."""
    label = label.lower().lstrip("v").removeprefix("go")
    parts = re.findall(r"\d+|[a-z]+", label)
    key = []
    for p in parts:
        if p.isdigit():
            key.append((1, int(p), ""))
        elif p in ("x",):
            key.append((1, 0, ""))
        elif p in ("rc", "beta", "alpha", "a", "b", "dev", "pre"):
            key.append((0, 0, p))  # pre-release sorts before the release
        else:
            key.append((1, 0, p))
    return tuple(key) + ((2, 0, ""),)


def _corpus_path(dataset: str, file_path: str) -> str:
    rel = file_path.split("/", 1)[1] if file_path.startswith("raw/") else file_path
    path = DATA / dataset / "corpus" / rel
    if not path.exists():
        hits = list((DATA / dataset / "corpus").rglob(path.name))
        if len(hits) != 1:
            raise FileNotFoundError(file_path)
        path = hits[0]
    return str(path)


@cache
def load_documents(dataset: str) -> dict[str, Document]:
    chunks = load_chunks(dataset)
    rows = chunks.drop_duplicates(["document", "version_raw"])[["category", "document", "version_raw", "file_path"]]
    docs: dict[str, Document] = {}
    for key, group in rows.groupby("document"):
        versions, title = [], key
        for _, r in group.iterrows():
            path = _corpus_path(dataset, r.file_path)
            text = open(path, encoding="utf-8").read()
            m = _HEADER_VERSION.search("\n".join(text.splitlines()[:6]))
            label = m.group(1) if m else r.version_raw
            t = _HEADER_TITLE.search(text[:500])
            title = t.group(1).strip() if t else key
            valid = date.fromisoformat(label) if dataset == "legal" else _SOFTWARE_EPOCH
            versions.append(Version(label=label, raw=r.version_raw, valid_from=valid, path=path, text=text))
        if dataset == "legal":
            versions.sort(key=lambda v: v.valid_from)
        else:
            versions.sort(key=lambda v: _version_key(v.label))
            for i, v in enumerate(versions):
                v.valid_from = _SOFTWARE_EPOCH + timedelta(days=i)
        docs[key] = Document(key=key, title=title, group=group.category.iloc[0], versions=versions)
    return docs


def start_of(d: date) -> datetime:
    """When a version dated d takes effect."""
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


def end_of(d: date) -> datetime:
    """The read time for "in force on d": a version dated that day counts."""
    return datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=timezone.utc)
