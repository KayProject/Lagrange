"""Deterministic parsing of a document version: clean text, provisions, amendment notes.

No model is involved. Legal provisions are sections and schedule paragraphs;
software provisions are markdown sections.
"""

from __future__ import annotations

import difflib
import hashlib
import re
from dataclasses import dataclass
from datetime import date

_LINK = re.compile(r"\[([^\[\]]*)\]\((?:[^()\s]|\([^()]*\))*(?:\s+\"[^\"]*\")?\)")
_NOTE_MARK = re.compile(r"^(?:F|C|E|M|I|X)\d+$")
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_NUMBERED = re.compile(r"^(\d{1,4}[A-Z]{0,3})(?=[A-Z(\[“\"]|\s[A-Z])")
_UK = re.compile(r"\s*U\.K\.\s*$")
_ACTION = r"(inserted|substituted|omitted|repealed|added|amended|renumbered|ceased to have effect)"
_AMEND = re.compile(
    r"^\[?(F\d+)\]?\s*(.*?)\s+" + _ACTION + r"\s*\((\d{1,2})\.(\d{1,2})\.(\d{4})[^)]*\)\s*(?:by virtue of|by|in accordance with)\s+(.+)$",
    re.I,
)


def clean(text: str) -> str:
    """Replace markdown links by their text, keeping commentary markers as [F12]."""
    prev = None
    while prev != text:
        prev = text
        text = _LINK.sub(lambda m: f"[{m.group(1)}]" if _NOTE_MARK.match(m.group(1)) else m.group(1), text)
    text = text.replace("**", "")
    return re.sub(r"\[\[(F\d+)\]", r"[\1] ", text)


@dataclass
class Provision:
    ref: str  # "21A", or a section path for software
    title: str  # nearest heading
    text: str

    @property
    def digest(self) -> str:
        body = re.sub(r"\[(?:F|C|E|M|I|X)\d+\]", "", self.text)
        return hashlib.sha1(" ".join(body.split()).encode()).hexdigest()[:16]


@dataclass
class Amendment:
    marker: str
    target: str
    action: str
    on: date
    instrument: str  # the amending Act or S.I., e.g. "Finance Act 2014 (c. 26)"
    citation: str  # the rest of the note, e.g. "Sch. 8 para. 3(2)"


def _heading_text(line: str) -> str:
    m = _HEADING.match(line)
    t = m.group(2) if m else line
    t = re.sub(r"\[(?:F|C|E|M|I|X)\d+\]\s*", "", t)
    return _UK.sub("", t.strip(" []")).strip()


def legal_provisions(text: str) -> list[Provision]:
    """Split a cleaned legal version into sections or schedule paragraphs."""
    provisions: list[Provision] = []
    title, ref, buf = "", None, []

    def flush() -> None:
        if ref is not None and buf:
            provisions.append(Provision(ref=ref, title=title, text="\n".join(buf).strip()))

    for line in text.splitlines():
        h = _HEADING.match(line)
        if h and _heading_text(line).startswith(("“", '"', "‘")):
            h = None  # a heading inside quoted amending text is body
        if h:
            heading = _heading_text(line)
            num = _NUMBERED.match(heading)
            if num and len(h.group(1)) >= 3:
                flush()
                ref, title, buf = num.group(1), heading[len(num.group(1)):].strip(), [line]
                continue
            if len(h.group(1)) <= 3 and ref is not None:  # a new Part or Chapter closes the provision
                flush()
                ref, buf = None, []
            title = heading
            if ref is not None:
                buf.append(line)
            continue
        body = re.sub(r"^\[(?:F|C|E|M|I|X)\d+\]\s*", "", line)
        num = _NUMBERED.match(body)
        if num and (body[len(num.group(1)) :].startswith(("(", "[")) or body[len(num.group(1)):][:1].isupper()):
            new_ref = num.group(1)
            if new_ref != ref and _plausible_next(ref, new_ref):
                flush()
                ref, buf = new_ref, []
        if ref is not None:
            buf.append(line)
    flush()
    if not provisions:  # lists with no numbered paragraphs, such as schedules of bodies
        return software_provisions(text)
    merged: dict[str, Provision] = {}
    for p in provisions:  # a ref split by a cross-heading is one provision
        if p.ref in merged:
            merged[p.ref].text += "\n" + p.text
        else:
            merged[p.ref] = p
    return list(merged.values())


def _plausible_next(current: str | None, new: str) -> bool:
    """Reject numbered lines that are list items or years rather than a new paragraph."""
    n = int(re.match(r"\d+", new).group())
    if n > 1500:
        return False
    if current is None:
        return True
    c = int(re.match(r"\d+", current).group())
    return c <= n <= c + 25


def software_provisions(text: str) -> list[Provision]:
    """Split a software version into markdown sections keyed by their heading path."""
    provisions: list[Provision] = []
    path: list[str] = []
    buf: list[str] = []
    seen: dict[str, int] = {}

    def flush() -> None:
        if path and buf and any(line.strip() for line in buf[1:]):
            ref = " > ".join(path)[:200]
            seen[ref] = seen.get(ref, 0) + 1
            if seen[ref] > 1:
                ref = f"{ref} ({seen[ref]})"
            provisions.append(Provision(ref=ref, title=path[-1], text="\n".join(buf).strip()))

    fenced = False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        h = None if fenced else _HEADING.match(line)
        if h and len(h.group(1)) >= 2:
            flush()
            level = len(h.group(1)) - 2
            path = path[:level] + [_heading_text(line)[:80]]
            buf = [line]
        else:
            buf.append(line)
    flush()
    return provisions


# An Act or instrument name ends at its chapter or SI number, e.g. "(c. 25)" or "(S.I. 2019/419)".
_CITED = re.compile(r"^(.+?\((?:c\.|S\.I\.|S\.S\.I\.|S\.R\.|asp|anaw|asc|nia|N\.I\.)\s*[^)]*\))")


def instrument_name(citation: str) -> str:
    """The amending Act or instrument named at the start of an amendment note's citation."""
    m = _CITED.match(citation.strip())
    if m and len(m.group(1)) <= 200:
        return m.group(1).strip()
    return re.split(r"\s*,\s*|\s+\(with\b|;", citation, maxsplit=1)[0].strip()


def amendments(text: str) -> list[Amendment]:
    found = []
    for line in text.splitlines():
        m = _AMEND.match(line.strip())
        if not m:
            continue
        marker, target, action, d, mo, y, rest = m.groups()
        try:
            on = date(int(y), int(mo), int(d))
        except ValueError:
            continue
        instrument = instrument_name(rest)
        found.append(Amendment(marker, target.strip(" ,"), action.lower(), on, instrument[:160], rest[:400]))
    return found


def change(before: Provision | None, after: Provision | None, limit: int = 1800) -> tuple[str, str]:
    """The kind of change between two states of a provision and a compact line diff."""
    if before is None and after is not None:
        return "added", after.text[:limit]
    if after is None and before is not None:
        return "removed", before.text[:limit]
    a = [x for x in before.text.splitlines() if x.strip()]
    b = [x for x in after.text.splitlines() if x.strip()]
    lines = [x for x in difflib.unified_diff(a, b, lineterm="", n=0) if not x.startswith(("---", "+++", "@@"))]
    return "modified", "\n".join(lines)[:limit]
