# Benchmark harness

`make eval` reruns every published number: both systems answer all 547 VersionQA-Legal questions and the 97 refusal probes, a panel of judges marks the answers, and the report is written to `runs/legal/full/REPORT.md`. Answers and marks are saved per question, so an interrupted run resumes where it stopped.

| Step | Code |
|---|---|
| Question sets: full, smoke, software dev, probes | `src/lagrange/questions.py` |
| Plain vector RAG, the paper's naive setup | `src/lagrange/baselines.py` |
| Lagrange | `src/lagrange/run.py`, `src/lagrange/pipeline.py` |
| Answering every question, with calls, tokens and seconds per question | `src/lagrange/runner.py` |
| The marking prompt | `src/lagrange/judge.py` |
| The judge panel | `eval/mark.py` |
| Accuracy, refusals, cost and latency tables | `src/lagrange/report.py` |

## The judge panel

Each question goes to one judge, which marks both systems' answers to it, so every comparison is between answers marked by the same model. None of the judges is the answering model. The published run used `gemini-flash-lite-latest`, four models on NVIDIA NIM (`mistralai/mistral-large-4-1t-a52b`, `minimaxai/minimax-m3.1-flash`, `stepfun-ai/step-5-preview`, `thinkingmachines/inkling-2-small`) and `qwen/qwen3.8-27b` on Groq. Judges whose key is missing from `.env` are left out, and the rest take their share.

## Fairness rules

- Both systems answer with the same model and see the same text.
- The baseline copies the paper's naive RAG: the dataset's own 512-token chunks, the top 5 by cosine similarity, and VersionRAG's answering prompt verbatim.
- Every refusal on the 547 questions counts as wrong, because each has an answer in the record.
- All tuning used VersionQA-Software. No legal question chose a setting.
