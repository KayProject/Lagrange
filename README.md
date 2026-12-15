# Lagrange

Lagrange shows what a UK law said on any date, what changed between two dates, and what changed since your team last reviewed it. Every answer names the version it read, the dates that version was in force, the Act or statutory instrument that made each change, and the legislation.gov.uk page it came from. When no version of the law existed on the date you ask about, it says so instead of answering from text that wasn't law yet.

It's built for compliance teams, whose recurring question is "what did this say when we last checked, and what's different now?" Pick Part 14 of the Equality Act 2010 and a review date of 30 June 2011. Lagrange lists the three sections whose wording changed since then, shows the old and new wording side by side, and names the amending legislation: section 194(3)(a) changed on 14 March 2012, when the Charities Act 2011 replaced its reference to the Charities Act 2006. Your team can sign off each change, and the review is saved so the next report starts from it.

Try it at [lagrange.namite.xyz](https://lagrange.namite.xyz), or watch the [walkthrough](https://youtu.be/OlOfCR2J1JY). Lagrange runs on [SelfGraph](https://pypi.org/project/selfgraph/) 0.3.0 over a local HydraDB 0.5.0 node. It covers 96 Parts of five Acts (355 published versions) from VersionQA-Legal.

## What you can do

- **Read a law on a date.** Choose a Part and a date to see every provision in force then, with the version's start and end dates and a link to that exact version on legislation.gov.uk. Each provision also shows every wording it has had and every amendment made to it.
- **See the versions.** A timeline of every version, with how many provisions each one added, changed or removed.
- **Compare two dates.** Every provision whose wording differs, old and new side by side with removed words struck through and inserted words underlined, and the amendment notes in between that name the Act or instrument and the citation.
- **Check what changed since your last review.** Record the date your team last reviewed a law, then get the comparison from that date to today. Sign off each change, or undo the sign-off.
- **Trace an amending Act.** List every provision an Act or statutory instrument changed, across all five Acts. For example, the Data Protection, Privacy and Electronic Communications (Amendments etc) (EU Exit) Regulations 2019 changed 546 provisions in the record.
- **Ask in plain English.** Lagrange works out the law, the date and what's being asked, reads the version in force on that date, and answers with numbered citations that SelfGraph checks against the sources.

The web app covers the first four. The API covers all of them; see [API.md](API.md).

## How it works

Loading the laws makes no model calls. Each Part's versions go into SelfGraph as successive versions of one source, each dated to the day it took effect. SelfGraph quotes a version only from that date until the next one replaces it, so a search "as of" a date reads only the text in force on that date.

Lagrange reads the text by rule. It splits each version into provisions, compares consecutive versions, and parses the amendment notes legislation.gov.uk prints under each provision. A catalog in the graph records:

- the wording of every provision, as one record revised at each version that changes it, so reading it as of a date gives the wording then
- which provisions each version added, changed or removed
- each amendment, with its date, what it did, and the Act or instrument that made it

Team reviews are SelfGraph decision records, watchlists are preferences, and sign-offs certify the change records. [NOTES.md](NOTES.md) lists every SelfGraph feature Lagrange uses and why the graph is shaped this way.

## Accuracy

On VersionQA-Legal (547 questions from the VersionRAG paper, [arXiv 2510.08109](https://arxiv.org/abs/2510.08109)), Lagrange is measured against plain vector RAG over the same text, with the same answering model and the same judges. Both use open models on NVIDIA NIM: `nvidia/nemotron-3.5-super-vl-120b-a12b` answers and `nvidia/nemotron-3.5-embed-1b` embeds for the baseline. Other models mark each answer right or wrong against the reference. Groq's `openai/gpt-oss-120b` answers only if NIM fails, and never marks.

The baseline follows the paper's naive RAG setup: the dataset's own 512-token chunks, the top 5 by cosine similarity, and VersionRAG's answering prompt, copied verbatim. Every refusal counts as wrong, because every one of the 547 questions has an answer in the record. Refusals are measured separately on 97 questions moved to dates before their Act existed, where refusing is the only correct answer.

All tuning was done on VersionQA-Software. No legal question was used to choose a setting.

### Results

All 547 questions, marked by a panel of six judges: `gemini-flash-lite-latest`, `stepfun-ai/step-5-preview`, `thinkingmachines/inkling-2-small`, `minimaxai/minimax-m3.1-flash`, `mistralai/mistral-large-4-1t-a52b` and `qwen/qwen3.8-27b`. Each question goes to one judge, which marks both systems' answers to it, so every comparison is between answers marked by the same model. None of the judges is the answering model.

| Question type | Plain RAG | Lagrange |
|---|---:|---:|
| Content retrieval | 68.8% | 66.7% |
| Content retrieval, complex | 43.0% | 50.0% |
| Content of a specific version | 66.0% | 82.5% |
| Listing versions | 28.4% | 100.0% |
| What changed, stated | 24.2% | 87.9% |
| What changed, implied | 32.9% | 87.1% |
| **Overall** | **44.2%** | **79.3%** |

Lagrange answers 35 more questions in every hundred. The gap is in the questions a compliance team actually asks: which versions exist, and what changed between them. Lagrange reads those from the graph, so it gets nearly all of them right, while plain RAG has to hope the right chunks come back from a similarity search and often answers that the context doesn't say. On plain content questions, where one section's text is enough, the two are level.

Plain RAG declined 188 of the 547 questions. Lagrange declined 71.

**Questions dated before the law existed.** On the 97 questions moved to three years before their Act's first version, Lagrange refused 94 and answered 3. Plain RAG refused all 97, because its search finds no text it can tie to that date either. On the same 97 questions at their real dates, Lagrange wrongly refused 15 and plain RAG 20.

**Cost.** The benchmark ran on free tiers, but a real deployment pays for its model calls. At the answer model's paid list price, $0.15 per million input tokens and $0.50 per million output tokens (DeepInfra and Together AI, December 2026), a Lagrange answer costs $0.0018 and a plain RAG answer $0.0003: $1.79 and $0.33 per thousand questions. Lagrange reads more of the law for each question, about 11,200 tokens in against 2,000, and that reading is where its accuracy comes from. Reading a law on a date, comparing two dates and recording reviews make no model calls at all; only plain-English questions do. Hosting is one container running HydraDB and the API with half a CPU and 1.5 GB of memory, always on, which is about $26 a month at Modal's list prices.

**Latency.** Per question, Lagrange spends 5.5 seconds in the model and plain RAG 2.3. Wall-clock time during the benchmark was about 55 seconds for both, almost all of it waiting on NVIDIA NIM's free limit of about 40 requests a minute. In the live app, reading a law, comparing dates and saving a review each take 1 to 2 seconds, and a plain-English question about 7.

The paper reports 24.5% for naive RAG and 74.8% for VersionRAG, but with OpenAI models, so those numbers are context rather than a like-for-like comparison. The full tables, including cost and time per question, are written to `runs/legal/full/REPORT.md` by `make eval`. The harness is described in [eval/README.md](eval/README.md).

## Run it

The quickest way is the container, which holds HydraDB, the API and the web app, and downloads the prebuilt graph from this repository's `graph-v1` release while it builds:

```bash
docker build -t lagrange .
docker run -p 8600:8600 -e NVIDIA_API_KEY=your-key lagrange    # http://localhost:8600
```

The key is only needed for plain-English questions. `deploy/modal_app.py` runs the same container on Modal.

To build everything from source instead, you need Docker, git, [uv](https://docs.astral.sh/uv/) and Node 20 or later.

```bash
make setup                    # Python env, local HydraDB store and token, .env from .env.example
make up                       # start HydraDB on loopback ports 17687, 18443, 19090
make data                     # download VersionQA-Legal and VersionQA-Software at pinned revisions
make ingest                   # load the laws into SelfGraph, no model calls
uv run python -m lagrange.ingest --dataset legal --wording   # each provision's wording by date
make web                      # build the web app into web/out
make serve                    # API and web app on http://localhost:8600
```

To reproduce the benchmark, add your keys to `.env`, then:

```bash
make ingest DATASET=software  # the tuning corpus
make smoke                    # both systems on 50 stratified legal questions
make eval                     # every published number: 547 questions and 97 probes, both systems, judge panel, report
```

## Configuration

`.env` holds:

- `NVIDIA_API_KEY`: NVIDIA NIM key, for answering, embeddings and marking
- `GROQ_API_KEY`: Groq key, for the fallback model
- `NVIDIA_API_KEYS_EXTRA`, `GEMINI_API_KEYS`: optional comma-separated keys that add judges and capacity to the marking panel
- `LLM_MODEL`, `JUDGE_MODEL`, `EMBEDDING_MODEL`, `FALLBACK_MODEL`: the models named above
- `LLM_PRICE_IN_PER_M`, `LLM_PRICE_OUT_PER_M`: the answer model's paid price in USD per million tokens, for the report's cost columns (0.15 and 0.50 by default)
- `NIM_REQUESTS_PER_MINUTE`: request budget shared by every process, 38 by default, under NIM's limit of about 40 a minute
- `SELFGRAPH_URI`: the HydraDB Bolt address, `bolt://127.0.0.1:17687`

Reading laws, comparing dates and recording reviews need no key. Only plain-English questions and the benchmark call models.

## Layout

```
Dockerfile       one container: HydraDB, the API and the web app, with the prebuilt graph
eval/            the benchmark harness: judge panel and how each number is produced
deploy/start.sh  starts HydraDB, waits until it is healthy, then serves the API
deploy/modal_app.py  runs the same container on Modal
src/lagrange/
  service.py     what the API answers: wording on a date, comparisons, reviews, sign-off, impact
  api.py         the HTTP API, which also serves the web app
  data.py        questions, chunks, and each document's versions in order
  structure.py   cleans the text, splits provisions, parses amendment notes, diffs versions
  ontology.py    the graph's entity and relation types
  ingest.py      loads a corpus into SelfGraph as dated facts
  pipeline.py    plain-English questions: parse, check the date, read as of it, answer
  baselines.py   plain vector RAG
  llm.py         NIM and Groq clients, the shared rate limit, per-question usage
  judge.py       marking
  questions.py   full, smoke, software dev and probe sets
  runner.py      runs a system over a set and records calls, tokens and time per question
  report.py      the results tables
web/             the web app (Next.js, exported as static files the API serves); design foundations in web/DESIGN.md
```

## Data

VersionQA-Legal and VersionQA-Software come from the VersionRAG paper and are published on Hugging Face under the `VersionRAG` organisation. The legal text is Crown copyright under the Open Government Licence v3.0.

## Licence

Apache-2.0. HydraDB is distributed under the Elastic License 2.0 and is pulled as an image, not bundled.
