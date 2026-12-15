"""Accuracy by question type, refusals, cost and latency per question, and the probe results."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd

from .config import LLM_PRICE_IN, LLM_PRICE_OUT, LLM_MODEL, EMBEDDING_MODEL, FALLBACK_MODEL, RUNS
from .data import QUESTION_TYPES

SYSTEMS = ["naive-rag", "lagrange"]
# Published gpt-5.4-mini results on VersionQA-Legal (OpenAI models, not ours), from VersionRAG's released
# per-answer judgements (analysis/judge_audit/nli_long.csv at d19f2cc).
PAPER = {
    "Naive RAG (paper)": [0.333, 0.174, 0.309, 0.568, 0.022, 0.024, 0.245],
    "VersionRAG (paper)": [0.818, 0.653, 0.740, 1.000, 0.474, 0.781, 0.748],
}
_DECLINE = re.compile(
    r"(?:don't|do not|does not|doesn't|cannot|can't|unable to)\s+(?:have|contain|provide|find|answer|determine)|"
    r"not (?:enough|sufficient) information|no (?:relevant )?information|was in force on .* earliest version",
    re.I,
)


def load(dataset: str, tag: str, system: str) -> pd.DataFrame | None:
    out = RUNS / dataset / tag / system
    if not (out / "answers.jsonl").exists() or not (out / "marks.jsonl").exists():
        return None
    read = lambda p: pd.DataFrame([json.loads(x) for x in p.read_text().splitlines() if x.strip()])
    a = read(out / "answers.jsonl").drop_duplicates("qid", keep="last")
    m = read(out / "marks.jsonl").drop_duplicates("qid", keep="last")
    df = a.merge(m[["qid", "score", "judge"]], on="qid", how="inner")
    df["fallback_judge"] = df.judge.apply(lambda p: any(x == f"groq:{FALLBACK_MODEL}" for x in (p or [])))
    df["declined"] = df.refused | df.answer.fillna("").str.contains(_DECLINE)
    df.loc[df.refused & (df.qtype != "Probe: before the Act existed"), "score"] = 0  # every refusal counts as wrong
    return df


def accuracy_table(frames: dict[str, pd.DataFrame], with_paper: bool) -> str:
    cols = [t for t in QUESTION_TYPES if any(t in f.qtype.values for f in frames.values())]
    head = "| System | " + " | ".join(cols) + " | Overall | n |\n|---|" + "---:|" * (len(cols) + 2)
    rows = []
    for name, df in frames.items():
        by = df.groupby("qtype").score.mean()
        rows.append(f"| {name} | " + " | ".join(f"{by.get(c, float('nan')):.1%}" for c in cols)
                    + f" | **{df.score.mean():.1%}** | {len(df)} |")
    if with_paper:
        for name, vals in PAPER.items():
            rows.append(f"| {name} | " + " | ".join(f"{v:.1%}" for v in vals[:-1]) + f" | {vals[-1]:.1%} | 547 |")
    return "\n".join([head, *rows])


def cost_table(frames: dict[str, pd.DataFrame]) -> str:
    head = ("| System | Mean s / Q | Median s | p95 s | Model s / Q | Rate-limit wait s / Q | LLM calls / Q | "
            "Embedding calls / Q | Tokens in / Q | Tokens out / Q | List price $ / Q | List price $ / 1,000 Q | "
            "Answers via fallback |\n|---|" + "---:|" * 12)
    rows = []
    for name, df in frames.items():
        rows.append(
            f"| {name} | {df.seconds.mean():.2f} | {df.seconds.median():.2f} | {df.seconds.quantile(0.95):.2f} | "
            f"{df.model_seconds.mean():.2f} | {df.rate_wait_seconds.mean():.2f} | {df.llm_calls.mean():.2f} | "
            f"{df.embed_calls.mean():.2f} | {df.prompt_tokens.mean():.0f} | {df.completion_tokens.mean():.0f} | "
            f"{(usd := (df.prompt_tokens.mean() * LLM_PRICE_IN + df.completion_tokens.mean() * LLM_PRICE_OUT) / 1e6):.5f} | "
            f"{usd * 1000:.2f} | {int((df.fallback_calls > 0).sum())} |"
        )
    return "\n".join([head, *rows])


def refusal_table(frames: dict[str, pd.DataFrame]) -> str:
    cols = [t for t in QUESTION_TYPES if any(t in f.qtype.values for f in frames.values())]
    head = "| System | " + " | ".join(cols) + " | Total |\n|---|" + "---:|" * (len(cols) + 1)
    rows = []
    for name, df in frames.items():
        by = df.groupby("qtype").declined.sum()
        rows.append(f"| {name} | " + " | ".join(str(int(by.get(c, 0))) for c in cols) + f" | {int(df.declined.sum())} |")
    return "\n".join([head, *rows])


def build(dataset: str, tag: str) -> str:
    frames = {s: f for s in SYSTEMS if (f := load(dataset, tag, s)) is not None}
    if not frames:
        return f"No marked runs under runs/{dataset}/{tag}."
    marked_by_fallback = sum(int(f.fallback_judge.sum()) for f in frames.values())
    judges = pd.concat([f.judge.str[0] for f in frames.values()]).value_counts()
    if len(judges) == 1:
        marking = f"`{judges.index[0].split(':', 1)[1]}` marks each answer against the reference."
    else:
        panel = ", ".join(f"`{j.split(':', 1)[1]}` ({n // len(frames)})" for j, n in judges.items())
        marking = ("A panel of judges marks each answer against the reference. Each question goes to one judge, "
                   f"which marks both systems' answers to it. Questions per judge: {panel}.")
    lines = [f"# {dataset} / {tag}", "",
             f"Both systems answer with the same open model, `{LLM_MODEL}` on NVIDIA NIM, and search with "
             f"`{EMBEDDING_MODEL}`. {marking} "
             f"`{FALLBACK_MODEL}` on Groq answers only when NIM fails. Every refusal or non-answer counts as wrong.", "",
             "The paper's rows below used OpenAI models (gpt-5.4-mini answering, text-embedding-3-small, gpt-5.4 "
             "marking), so they are context, not a like-for-like comparison. The comparison this report makes is "
             "Lagrange against plain vector RAG on the same open model, the same text and the same judge for each question.", "",
             accuracy_table(frames, with_paper=(dataset == "legal" and tag == "full")), "",
             "## Refusals and non-answers", "", "Explicit refusals plus answers that decline by phrase match. Explicit refusals are scored 0; the marker also scores declining answers 0.", "", refusal_table(frames), "",
             "## Cost and latency per question (answering only)", "",
             "The benchmark ran on free tiers, so it cost nothing, but a deployment would pay for its model calls. "
             f"The list-price columns price every token at the answer model's paid rate, ${LLM_PRICE_IN:.2f} per million in and "
             f"${LLM_PRICE_OUT:.2f} per million out; the baseline's few embedding tokens are priced at the same input rate, "
             "which overstates them. Seconds include waiting for NIM's "
             "rate limit of about 40 requests a minute, which is shared by everything running at once; the "
             "wait column separates it out.", "", cost_table(frames), "",
             f"Answers marked by the fallback answering model: {marked_by_fallback}."]
    probes = {s: f for s in SYSTEMS if (f := load(dataset, "probes", s)) is not None} if dataset == "legal" else {}
    if probes:
        lines += ["", "## Refusal probes: questions dated before the Act existed", "",
                  "97 version-specific questions moved to three years before the Act's earliest version. "
                  "The correct response is to refuse. Controls are the same 97 questions at their original dates "
                  "(from the full run), where a refusal is a false refusal.", "",
                  "| System | Correct refusals | Answered anyway | False refusals on controls |", "|---|---:|---:|---:|"]
        for s, p in probes.items():
            ctl = frames.get(s)
            ctl = ctl[ctl.qtype == "Version-Specific Content Retrieval"] if ctl is not None else None
            false = f"{int(ctl.declined.sum())} / {len(ctl)}" if ctl is not None and len(ctl) else "n/a"
            lines.append(f"| {s} | {int(p.score.sum())} / {len(p)} | {int((p.score == 0).sum())} / {len(p)} | {false} |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="legal")
    ap.add_argument("--set", default="full")
    args = ap.parse_args()
    text = build(args.dataset, args.set)
    out = RUNS / args.dataset / args.set / "REPORT.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
