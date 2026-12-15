"""Mark the legal full and probe runs with a panel of judges.

A question is taken by whichever judge is free, and that judge marks both systems'
answers to it, so every comparison is between answers marked by the same model.
A question already half-marked goes back to the judge that started it. Judges whose
key is missing are left out. Resumes from what is already marked.

    uv run python eval/mark.py
"""
import asyncio
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from openai import AsyncOpenAI  # noqa: E402

from lagrange import config, judge  # noqa: E402
from lagrange.llm import parse_json  # noqa: E402
from lagrange.runner import _read, run_dir  # noqa: E402

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
NIM_JUDGES = ["mistralai/mistral-large-4-1t-a52b", "minimaxai/minimax-m3.1-flash",
              "stepfun-ai/step-5-preview", "thinkingmachines/inkling-2-small"]


def keys(name: str) -> list[str]:
    return [k.strip() for k in os.getenv(name, "").split(",") if k.strip()]


def seats() -> list[tuple]:
    """(judge id, base url, key, model, workers, minimum seconds between calls on that key)"""
    out = []
    for key in [config.NVIDIA_API_KEY, *keys("NVIDIA_API_KEYS_EXTRA")]:
        if key:
            out += [(f"nim:{m}", config.NIM_BASE_URL, key, m, 1, 0) for m in NIM_JUDGES]
    for key in keys("GEMINI_API_KEYS"):
        out.append(("gemini:gemini-flash-lite-latest", GEMINI_URL, key, "gemini-flash-lite-latest", 2, 4.2))
    if config.GROQ_API_KEY:
        out.append(("groq:qwen/qwen3.8-27b", config.GROQ_BASE_URL, config.GROQ_API_KEY, "qwen/qwen3.8-27b", 1, 13))
    return out


class Pace:
    def __init__(self, gap: float) -> None:
        self.gap, self.next, self.lock = gap, 0.0, asyncio.Lock()

    async def wait(self) -> None:
        async with self.lock:
            delay = self.next - time.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
            self.next = time.monotonic() + self.gap


def pending() -> tuple[list, dict]:
    pairs, locked = [], {}
    for tag in ("full", "probes"):
        outs = [run_dir("legal", s, tag) for s in ("naive-rag", "lagrange")]
        answers = [_read(o / "answers.jsonl") for o in outs]
        marked = [_read(o / "marks.jsonl") for o in outs]
        for qid in answers[0]:
            todo = [(o, a[qid]) for o, a, m in zip(outs, answers, marked) if qid in a and qid not in m]
            if not todo:
                continue
            done = [m[qid]["judge"][0] for m in marked if qid in m]
            (locked.setdefault(done[0], []) if done else pairs).append(todo)
    return pairs, locked


def write(out: Path, row: dict) -> None:
    with (out / "marks.jsonl").open("a") as f:
        f.write(json.dumps(row) + "\n")


async def main() -> None:
    panel = seats()
    if not panel:
        sys.exit("No judge keys set: add NVIDIA_API_KEY, GEMINI_API_KEYS or GROQ_API_KEY to .env")
    pairs, locked = pending()
    shared: asyncio.Queue = asyncio.Queue()
    for p in pairs:
        shared.put_nowait(p)
    own = {j: asyncio.Queue() for j, *_ in panel}
    for j, ps in locked.items():
        for p in ps:
            own.setdefault(j, asyncio.Queue()).put_nowait(p)
    total = len(pairs) + sum(len(v) for v in locked.values())
    print(f"{total} questions to mark with {len({s[0] for s in panel})} judges", flush=True)
    done = 0
    stopped: set = set()

    async def seat(jid, url, key, model, pace):
        nonlocal done
        client = AsyncOpenAI(base_url=url, api_key=key, max_retries=0, timeout=120)
        while (jid, key) not in stopped:
            q = own[jid] if not own[jid].empty() else shared
            if q.empty():
                return
            pair = q.get_nowait()
            rows = []
            try:
                for out, rec in pair:
                    await pace.wait()
                    user = (f"Question:\n{rec['question']}\n\nReference answer:\n{rec['gold']}\n\n"
                            f"Generated answer:\n{rec['answer']}")
                    resp = await client.chat.completions.create(
                        model=model, temperature=0.0, max_tokens=2048,
                        messages=[{"role": "system", "content": judge.SYSTEM}, {"role": "user", "content": user}])
                    res = parse_json(resp.choices[0].message.content or "")
                    rows.append((out, {"qid": rec["qid"], "score": 1 if str(res.get("score")).strip() == "1" else 0,
                                       "reason": str(res.get("reason", "")), "judge": [jid]}))
            except Exception as exc:
                code = getattr(exc, "status_code", None)
                if code == 429 and "per day" in str(exc):
                    stopped.add((jid, key))
                for out, row in rows:
                    write(out, row)
                (own[jid] if rows else q).put_nowait(pair[len(rows):])
                await asyncio.sleep(20 if code == 429 else 5)
                continue
            for out, row in rows:
                write(out, row)
            done += 1
            if done % 25 == 0:
                print(f"{done} of {total} questions marked", flush=True)

    tasks = []
    for jid, url, key, model, workers, gap in panel:
        pace = Pace(gap)
        tasks += [seat(jid, url, key, model, pace) for _ in range(workers)]
    await asyncio.gather(*tasks)
    left, held = pending()
    print(f"{done} questions marked; {len(left) + sum(len(v) for v in held.values())} left", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
