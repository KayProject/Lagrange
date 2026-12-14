# Lagrange API

The API answers what a UK law said on a date, what changed between two dates, and what changed since a team last reviewed it. Every answer names the version it read, the dates that version was in force, and the legislation.gov.uk page it came from.

Start it with `uv run uvicorn lagrange.api:app --port 8600`. It also serves the web app from `web/dist` when that has been built. FastAPI publishes the full schema at `/docs` and `/openapi.json`.

Laws are addressed by key, for example `equality_act_2010__part_14`; `GET /api/laws` lists them all. Dates are ISO dates (`2012-06-01`), and a date means the law as it stood at the end of that day.

## Refusals

When no version of a law was in force on the date asked, the API answers with status 200 and a refusal instead of guessing:

```json
{
  "refused": true,
  "reason": "No version of Equality Act 2010 - Part 14 was in force on 2005-01-01. The earliest version in the record took effect on 2010-10-01.",
  "law": "equality_act_2010__part_14",
  "date": "2005-01-01",
  "earliest_version": {"label": "2010-10-01", "valid_from": "2010-10-01", "valid_until": "2012-03-13", "source_url": "https://www.legislation.gov.uk/ukpga/2010/15/part/14/2010-10-01"},
  "check_answerable": "not_answerable"
}
```

`check_answerable` is SelfGraph's own verdict on that law's text as of the date, so the refusal is confirmed by the graph and not only by the date arithmetic.

Errors use ordinary status codes with `{"error": "..."}`: 404 for an unknown law, provision or instrument, 422 for invalid input.

## Reading a law

### `GET /api/laws`

The catalogue: each Act with its Parts, their first and latest version dates, and how many versions there are.

### `GET /api/laws/{law}/wording?date=YYYY-MM-DD[&provision=194]`

The wording in force on the date: the version (`label`, `valid_from`, `valid_until`, `source_url`) and every provision in force, in order, each with `ref`, `title`, `text` and `wording_from_version` (the version whose text it still carries). With `provision`, only that provision, plus the amendments made to it up to the date.

### `GET /api/laws/{law}/timeline`

Every version with its dates and source link, and how many provisions each one added, modified or removed.

### `GET /api/laws/{law}/provisions/{ref}/history`

Every wording a provision has had, with the date each took effect, and every amendment note recorded against it.

## Comparing dates

### `GET /api/laws/{law}/compare?from=YYYY-MM-DD&to=YYYY-MM-DD`

Every provision whose wording differs between the two dates. Each change has:

- `kind`: `added`, `modified` or `removed`
- `old` and `new`: the full wording on each date
- `diff`: word-level segments (`equal`, `delete`, `insert`) for showing the two side by side
- `amendments`: the amendment notes dated inside the window, each naming the amending Act or instrument, the action (substituted, inserted, omitted and so on) and the full citation
- `change_records`: the graph's change records for the provision, with who signed each off and when

If `from` is before the law existed, the comparison starts at the first version and says so in `note`. If `to` is before the law existed, the answer is a refusal.

### `GET /api/instruments/{instrument_id}/impact`

Every provision an amending Act or instrument changed, across all the laws in the catalogue, for example `instrument:charities-act-2011-c-25`. Instrument ids appear in every amendment.

## Reviews and sign-off

### `POST /api/reviews`

```json
{"team": "Charity compliance", "law": "equality_act_2010__part_14", "reviewed_on": "2011-06-30", "note": "Annual check"}
```

Records that the team reviewed the law as it stood on `reviewed_on`. The review is stored as a SelfGraph decision, with the team as the actor and the law as the outcome.

### `GET /api/reviews?team=...[&law=...]`

The team's reviews, newest first.

### `GET /api/laws/{law}/since-review?team=...`

The team's last review compared with today: the same shape as `compare`, plus `review` (the review it starts from) and `learned_since_review` (records added to the graph since the review was recorded).

### `POST /api/watchlist` and `GET /api/watchlist?team=...`

A team follows a law with `{"team": "...", "law": "..."}`. The list shows each law with the team's last review and the law's latest version date.

### `POST /api/changes/{relation_id}/certify` and `DELETE` on the same path

Signs off a change record with `{"by": "name"}`, or removes the sign-off. The `relation_id` comes from a change's `change_records`.

## Questions in plain English

### `POST /api/ask`

```json
{"question": "What did section 194(3)(a) of the Equality Act 2010 say in 2011?"}
```

Lagrange works out the law, the date and what is being asked, reads the version in force on that date, and answers with numbered citations. The response includes `sources` (the text each number points at) and `citations` (SelfGraph's check that every citation points at a real source). Questions about a date before the law existed are refused. This endpoint needs `NVIDIA_API_KEY`; without it, it answers 503.

## Health

### `GET /api/health`

The number of laws loaded and SelfGraph's readiness report for the catalogue. The readiness check reads the whole catalogue, so it runs once at start-up and shows `"checking"` until it finishes.
