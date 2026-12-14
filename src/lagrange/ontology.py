"""The schema Lagrange's graph follows, with the words compliance teams use for each type.

Synonyms only widen question matching (check_answerable, seeding); they never change ids.
"""

from selfgraph import Schema

SCHEMA = Schema(
    entities=[
        {"name": "Group", "description": "an Act of Parliament, or a software project",
         "synonyms": ["act", "statute", "law", "legislation", "project"], "certified": True},
        {"name": "Part", "description": "one Part or Schedule of an Act, published in dated versions",
         "synonyms": ["schedule", "chapter", "document"], "certified": True},
        {"name": "Version", "description": "the text of a Part as published from a date",
         "synonyms": ["revision", "edition", "point in time version"], "certified": True},
        {"name": "Provision", "description": "a section, or a paragraph of a schedule",
         "synonyms": ["section", "paragraph", "subsection", "clause", "article"], "certified": True},
        {"name": "Amendment", "description": "one textual amendment noted in the legislation",
         "synonyms": ["insertion", "substitution", "repeal", "omission", "modification"], "certified": True},
        {"name": "Instrument", "description": "the Act or statutory instrument that made an amendment",
         "synonyms": ["amending act", "statutory instrument", "regulation", "order"], "certified": True},
        {"name": "Team", "description": "a compliance team that reviews and watches laws",
         "synonyms": ["reviewer", "compliance team"]},
    ],
    relations=[
        {"type": "HAS_PART", "from": {"types": ["Group"]}, "to": {"types": ["Part"]}},
        {"type": "PUBLISHED_AS", "from": {"types": ["Part"]}, "to": {"types": ["Version"]},
         "synonyms": ["published", "versions"]},
        {"type": "IN_FORCE_AS", "from": {"types": ["Part"]}, "to": {"types": ["Version"]},
         "synonyms": ["in force", "current version"]},
        {"type": "IN_PART", "from": {"types": ["Provision"]}, "to": {"types": ["Part"]},
         "synonyms": ["wording", "text"]},
        {"type": "CHANGED_IN", "from": {"types": ["Provision"]}, "to": {"types": ["Version"]},
         "synonyms": ["changed", "added", "removed", "introduced"]},
        {"type": "AMENDED_BY", "from": {"types": ["Provision", "Part"]}, "to": {"types": ["Amendment"]},
         "synonyms": ["amended", "inserted", "substituted", "omitted", "repealed"]},
        {"type": "MADE_BY", "from": {"types": ["Amendment"]}, "to": {"types": ["Instrument"]},
         "synonyms": ["made by", "amending instrument"]},
    ],
)
