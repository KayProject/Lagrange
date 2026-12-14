# Design notes

How Lagrange uses SelfGraph, why the graph is shaped the way it is, and where the limits are.

## The graph

Each Part of an Act gets two kinds of storage.

**A text namespace per Part** (`lagrange-legal/<law key>`). Every published version of the Part is inserted as the next version of one source (`doc:<key>`) with `replace_source=True` and `event_time` set to the date the version took effect. SelfGraph quotes a source version only from its `event_time` until the next version replaces it, so `search(kinds=["passage"], as_of=date)` returns text from the version in force on that date and nothing else. Separate namespaces keep that search to one Part's handful of versions: over the whole corpus in one namespace, the same dated search took 4 to 7 seconds.

**One catalog namespace** (`lagrange-legal`) for everything between versions:

| Relation | From, to | What it records |
|---|---|---|
| `HAS_PART` | Act, Part | which Parts make up an Act |
| `PUBLISHED_AS` | Part, Version | each version with its label and position, dated to when it took effect |
| `IN_PART` | Provision, Part | the provision's wording, one relation revised at each version that changes it |
| `CHANGED_IN` | Provision, Version | added, modified or removed, with a line diff |
| `AMENDED_BY` | Provision, Amendment | each amendment note: what was inserted, substituted or omitted, and when |
| `MADE_BY` | Amendment, Instrument | the Act or statutory instrument that made the amendment |

The types are declared in an ontology (`src/lagrange/ontology.py`) with synonyms, and the graph runs with `schema_mode="warn"` so an unexpected fact is reported, not dropped.

Loading makes no model calls. Provisions, amendment notes and diffs come from the text by rule (`src/lagrange/structure.py`).

## SelfGraph features in use

| Feature | Where |
|---|---|
| Versioned sources with `event_time` and `replace_source` | each Part's text, one source revised per version |
| `search(..., as_of=)` | passages in force on a date, for answers |
| Relation revisions with `event_time` | `IN_PART` holds each provision's wording; reading it `as_of` a date gives the wording then |
| `neighbors(..., as_of=)` | all provisions of a Part as they stood on a date, in one call |
| `relations.versions()` | every wording a provision has had, for its history |
| `check_answerable(as_of=)` | confirms a refusal when the date is before the first version |
| `check_citations` | `/api/ask` numbers its sources, cites them, and SelfGraph checks each citation points at a real source |
| `decisions.create` and `decisions.list(actor_entity=)` | team reviews, with the team as actor and the law as outcome |
| `preferences.create` and `preferences.list` | a team's watchlist |
| `relations.certify` and `uncertify` | signing off a change record |
| `diff(since=, entity=)` and `.timeline()` | records added to the graph since a review was saved |
| `readiness()` | the health report, run once at start-up |
| Schema with entity and relation types, synonyms and `schema_mode` | the ontology above |

Two features did not fit. `run_cypher` would have been the fastest way to pull wording out of passages, but HydraDB's physical layout does not use SelfGraph's labels, so the queries return nothing; the wording lives in `IN_PART` relations instead. Entity extraction by model was left off: the structure of a statute (numbered provisions, F-notes naming the amending instrument) is regular enough to read by rule, and rules make no mistakes a model would have to be checked for.

## Answering a question

`src/lagrange/pipeline.py` makes two model calls per question. The first maps the question onto the catalog: which Part, which date or versions, which provision, and whether it asks for content, a version list or a change. The second writes the answer from what the graph returned:

- content on a date: passages from the version in force on that date
- a version list: the Part's versions from `PUBLISHED_AS`
- a change between two versions: passages from both, plus the `CHANGED_IN` and `AMENDED_BY` records in between
- when something changed: all `CHANGED_IN` records for the provision, plus amendment notes

When the date is before the Part's first version, `check_answerable` on that Part's namespace confirms there is nothing to quote, and Lagrange refuses without a second model call.

## Costs to know about

- `check_answerable` and `readiness()` read every item in a namespace. On a Part's namespace that takes well under a second. On the catalog it runs for minutes, so refusals check the Part's namespace only, and readiness runs once in the background.
- `replace_source` retires the facts attached to the previous version of a source. With a relation per provision attached to each version, every version cost 13 to 29 seconds to load. Attaching one `IN_FORCE_AS` relation per version brought a Part from 63 seconds to under 2.
- `HAS_VERSION` is reserved by SelfGraph, so versions hang off `PUBLISHED_AS`.

## Known limits

- Provisions are split from legislation.gov.uk's markdown by heading and numbering. A schedule laid out without numbered headings is kept as one block.
- An amendment note is tied to the provision whose text carries its F-marker. A note whose marker sits in a heading or a cross-heading is tied to the Part instead.
- An instrument's name is read from the start of the note's citation, up to its chapter or SI number. A citation without one keeps the text up to the first comma.
- The record covers the versions in VersionQA-Legal. A version legislation.gov.uk published that the dataset lacks is invisible to Lagrange, and the comparison spans it silently.
