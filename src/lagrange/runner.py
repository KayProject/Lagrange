"""Runs a system over questions, then marks the answers. Both steps resume."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

import pandas as pd

from . import judge
from .config import RUNS
from .llm import Client, Ledger, current

AnswerFn = Callable[[str], Awaitable[dict]]


def run_dir(dataset: str, system: str, tag: str) -> Path:
    path = RUNS / dataset / tag / system
    path.mkdir(parents=True, exist_ok=True)
    return path


def _read(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return {r["qid"]: r for r in rows}


async def answer_all(questions: pd.DataFrame, answer: AnswerFn, out: Path, concurrency: int = 8) -> None:
    path = out / "answers.jsonl"
    done = _read(path)
    todo = questions[~questions.qid.isin(done)]
    gate = asyncio.Semaphore(concurrency)
    lock = asyncio.Lock()
    finished = 0

    async def one(row) -> None:
        nonlocal finished
        async with gate:
            ledger = Ledger()
            token = current.set(ledger)
            start = time.perf_counter()
            try:
                result = await answer(row.question)
                error = None
            except Exception as exc:  # recorded and retried on the next run
                result, error = {"answer": ""}, f"{type(exc).__name__}: {exc}"
            finally:
                current.reset(token)
            record = {
                "qid": row.qid, "qtype": row.qtype, "question": row.question, "gold": row.answer,
                "answer": result.get("answer", ""), "refused": bool(result.get("refused", False)),
                "trace": result.get("trace", {}), "seconds": round(time.perf_counter() - start, 3),
                **ledger.summary(), "error": error,
            }
            if error is None:
                async with lock:
                    with path.open("a") as f:
                        f.write(json.dumps(record) + "\n")
            finished += 1
            if error or finished % 25 == 0:
                print(f"  {finished}/{len(todo)} {row.qid} {error or ''}", flush=True)

    await asyncio.gather(*(one(r) for r in todo.itertuples()))


async def mark_all(client: Client, out: Path, concurrency: int = 16) -> pd.DataFrame:
    answers = _read(out / "answers.jsonl")
    path = out / "marks.jsonl"
    marks = _read(path)
    gate = asyncio.Semaphore(concurrency)

    async def one(rec: dict) -> None:
        async with gate:
            ledger = Ledger()
            token = current.set(ledger)
            try:
                score, reason = await judge.mark(client, rec["question"], rec["gold"], rec["answer"])
            finally:
                current.reset(token)
            row = {"qid": rec["qid"], "score": score, "reason": reason, "judge": ledger.summary()["providers"]}
            with path.open("a") as f:
                f.write(json.dumps(row) + "\n")
            marks[rec["qid"]] = row

    await asyncio.gather(*(one(r) for q, r in answers.items() if q not in marks))
    df = pd.DataFrame(answers.values())
    m = pd.DataFrame(marks.values())[["qid", "score", "reason"]]
    return df.merge(m, on="qid", how="left")
