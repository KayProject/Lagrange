"""Model calls on NVIDIA NIM with a Groq fallback, a shared rate limit, and a per-question ledger.

The rate limit is kept in a file under runs/ so every process on this machine
(benchmark runs, the API) shares NIM's per-key budget. Time spent waiting for
the limit is recorded apart from model time.
"""

from __future__ import annotations

import asyncio
import fcntl
import json
import re
import time
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path

from openai import (APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI, InternalServerError,
                    RateLimitError)

from . import config

_RETRY = (RateLimitError, APIConnectionError, APITimeoutError, InternalServerError)
_JSON = re.compile(r"\{.*\}", re.S)


class RateLimit:
    """A sliding one-minute window shared through a locked file."""

    def __init__(self, name: str, per_minute: int) -> None:
        self.path = config.RUNS / f".ratelimit-{name}"
        self.per_minute = per_minute

    def _take(self) -> float:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            try:
                stamps = json.loads(f.read() or "[]")
            except json.JSONDecodeError:
                stamps = []
            now = time.time()
            stamps = [s for s in stamps if now - s < 60]
            if len(stamps) >= self.per_minute:
                return 60 - (now - stamps[0]) + 0.05
            stamps.append(now)
            f.seek(0)
            f.truncate()
            f.write(json.dumps(stamps))
            return 0.0

    async def acquire(self) -> float:
        waited = 0.0
        while (delay := await asyncio.to_thread(self._take)) > 0:
            await asyncio.sleep(delay)
            waited += delay
        return waited


@dataclass
class Ledger:
    calls: list[dict] = field(default_factory=list)

    def add(self, provider: str, model: str, kind: str, prompt: int, completion: int, seconds: float,
            waited: float) -> None:
        self.calls.append({"provider": provider, "model": model, "kind": kind, "prompt": prompt,
                           "completion": completion, "seconds": round(seconds, 3), "waited": round(waited, 3)})

    def summary(self) -> dict:
        chats = [c for c in self.calls if c["kind"] == "chat"]
        return {
            "llm_calls": len(chats),
            "embed_calls": len(self.calls) - len(chats),
            "prompt_tokens": sum(c["prompt"] for c in self.calls),
            "completion_tokens": sum(c["completion"] for c in self.calls),
            "model_seconds": round(sum(c["seconds"] for c in self.calls), 3),
            "rate_wait_seconds": round(sum(c["waited"] for c in self.calls), 3),
            "providers": sorted({f"{c['provider']}:{c['model']}" for c in self.calls}),
            "fallback_calls": sum(c["provider"] == "groq" for c in self.calls),
        }


current: ContextVar[Ledger | None] = ContextVar("ledger", default=None)


def parse_json(text: str) -> dict:
    """The first JSON object in a reply, or {}."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    m = _JSON.search(text)
    if not m:
        return {}
    try:
        return json.loads(m.group())
    except json.JSONDecodeError:
        return {}


class Client:
    def __init__(self, concurrency: int = 6) -> None:
        self.nim = AsyncOpenAI(base_url=config.NIM_BASE_URL, api_key=config.require_key(), max_retries=0,
                               timeout=120)
        self.groq = (AsyncOpenAI(base_url=config.GROQ_BASE_URL, api_key=config.GROQ_API_KEY, max_retries=0,
                                 timeout=120) if config.GROQ_API_KEY else None)
        self.nim_limit = RateLimit("nim", config.NIM_RPM)
        self.groq_limit = RateLimit("groq", config.GROQ_RPM)
        self._gate = asyncio.Semaphore(concurrency)

    def _record(self, *args) -> None:
        ledger = current.get()
        if ledger is not None:
            ledger.add(*args)

    async def _nim(self, call, attempts: int = 5):
        """Run a NIM request under the shared limit, retrying transient failures. Returns (result, seconds, waited)."""
        waited = 0.0
        for attempt in range(attempts):
            waited += await self.nim_limit.acquire()
            start = time.perf_counter()
            try:
                async with self._gate:
                    return await call(), time.perf_counter() - start, waited
            except _RETRY:
                if attempt == attempts - 1:
                    raise
            except APIStatusError as exc:
                if exc.status_code < 500 and exc.status_code != 429:
                    raise
                if attempt == attempts - 1:
                    raise
            backoff = min(30, 2 ** attempt)
            await asyncio.sleep(backoff)
            waited += backoff

    async def chat(self, system: str, user: str, *, model: str | None = None, max_tokens: int = 2048) -> str:
        model = model or config.LLM_MODEL
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        extra = {"chat_template_kwargs": {"enable_thinking": False}} if model.startswith("nvidia/") else None
        try:
            resp, seconds, waited = await self._nim(lambda: self.nim.chat.completions.create(
                model=model, messages=messages, temperature=0.0, max_tokens=max_tokens, extra_body=extra))
            provider = "nim"
        except Exception:
            if self.groq is None:
                raise
            waited = await self.groq_limit.acquire()
            start = time.perf_counter()
            resp = await self.groq.chat.completions.create(
                model=config.FALLBACK_MODEL, messages=messages, temperature=0.0, max_tokens=max_tokens + 2048,
                reasoning_effort="low")
            seconds, provider, model = time.perf_counter() - start, "groq", config.FALLBACK_MODEL
        u = resp.usage
        self._record(provider, model, "chat", u.prompt_tokens if u else 0, u.completion_tokens if u else 0,
                     seconds, waited)
        return re.sub(r"<think>.*?</think>", "", resp.choices[0].message.content or "", flags=re.S).strip()

    async def chat_json(self, system: str, user: str, *, model: str | None = None) -> dict:
        return parse_json(await self.chat(system, user, model=model))

    async def embed(self, texts: list[str], input_type: str = "passage") -> list[list[float]]:
        model = config.EMBEDDING_MODEL
        resp, seconds, waited = await self._nim(lambda: self.nim.embeddings.create(
            model=model, input=texts, extra_body={"input_type": input_type, "truncate": "END"}))
        self._record("nim", model, "embed", resp.usage.prompt_tokens, 0, seconds, waited)
        return [d.embedding for d in resp.data]
