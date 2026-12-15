"""Naive vector RAG: embed every chunk, take the top 5 by cosine, answer.

Same chunks (512 tokens, 50 overlap), top 5, temperature and content prompt as
the VersionRAG paper's naive baseline; the answer model is the one Lagrange uses.
"""

from __future__ import annotations

import argparse
import asyncio

import numpy as np

from . import config
from .config import RUNS
from .data import load_chunks
from .llm import Client

# VersionRAG's content system prompt, verbatim (generation/prompts.py at d19f2cc).
CONTENT_SYSTEM_PROMPT = (
    "You are a technical documentation assistant. Answer the question based on "
    "the provided context. Be precise and concise. If the context contains "
    "relevant information, use it to formulate your answer even if it doesn't "
    "perfectly match the question. Only say 'I don't have enough information' "
    "if the context is completely unrelated to the question. "
    "Do not make up information."
)


def format_chunks(rows) -> str:
    parts = [f"--- Document: {r.document}, Version: {r.version_raw} ---\n{r.text}" for r in rows]
    return "\n\n".join(parts) if parts else "No relevant context was found."


class VectorIndex:
    def __init__(self, client: Client, dataset: str) -> None:
        self.client = client
        self.dataset = dataset
        self.chunks = load_chunks(dataset)
        self.path = RUNS / "index" / f"{dataset}-{config.EMBEDDING_MODEL.replace('/', '_')}.npy"
        self.matrix: np.ndarray | None = None

    async def build(self, batch: int = 64) -> None:
        """Embed every chunk once; partial progress is kept so a restart resumes."""
        if self.path.exists():
            self.matrix = np.load(self.path)
            return
        texts = self.chunks.text.tolist()
        parts = self.path.with_suffix(".parts")
        parts.mkdir(parents=True, exist_ok=True)
        starts = list(range(0, len(texts), batch))

        async def one(i: int) -> None:
            out = parts / f"{i:06d}.npy"
            if not out.exists():
                np.save(out, np.asarray(await self.client.embed(texts[i : i + batch], "passage"), dtype=np.float32))

        await asyncio.gather(*(one(i) for i in starts))
        m = np.concatenate([np.load(parts / f"{i:06d}.npy") for i in starts])
        m /= np.linalg.norm(m, axis=1, keepdims=True)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        np.save(self.path, m)
        self.matrix = m

    async def search(self, query: str, k: int = config.TOP_K):
        q = np.asarray((await self.client.embed([query], "query"))[0], dtype=np.float32)
        q /= np.linalg.norm(q)
        scores = self.matrix @ q
        top = np.argsort(-scores)[:k]
        return self.chunks.iloc[top]


def naive_rag(client: Client, index: VectorIndex):
    async def answer(question: str) -> dict:
        hits = await index.search(question)
        user = f"Context:\n{format_chunks(hits.itertuples())}\n\nQuestion: {question}"
        text = await client.chat(CONTENT_SYSTEM_PROMPT, user)
        return {"answer": text, "trace": {"chunks": hits.chunk_id.tolist()}}

    return answer


async def main() -> None:
    from .questions import select
    from .runner import answer_all, mark_all, run_dir

    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="legal", choices=["legal", "software"])
    ap.add_argument("--set", default="full", help="full | smoke | dev | probes")
    ap.add_argument("--answer-only", action="store_true", help="write answers; leave marking to eval/mark.py")
    args = ap.parse_args()
    client = Client()
    index = VectorIndex(client, args.dataset)
    await index.build()
    questions = select(args.dataset, args.set)
    out = run_dir(args.dataset, "naive-rag", args.set)
    await answer_all(questions, naive_rag(client, index), out)
    if args.answer_only:
        return
    marked = await mark_all(client, out)
    print(f"naive-rag {args.dataset}/{args.set}: {marked.score.mean():.3f} over {len(marked)}")


if __name__ == "__main__":
    asyncio.run(main())
