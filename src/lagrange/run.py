"""Run Lagrange over a question set, then mark it."""

from __future__ import annotations

import argparse
import asyncio

from .ingest import open_graph
from .llm import Client
from .pipeline import Lagrange
from .questions import select
from .runner import answer_all, mark_all, run_dir


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="legal", choices=["legal", "software"])
    ap.add_argument("--set", default="full", help="full | smoke | dev | probes")
    ap.add_argument("--answer-only", action="store_true", help="write answers; leave marking to eval/mark.py")
    args = ap.parse_args()
    client = Client()
    async with open_graph(args.dataset) as graphs:
        system = Lagrange(client, graphs, args.dataset)
        await system.load_catalog()
        out = run_dir(args.dataset, "lagrange", args.set)
        await answer_all(select(args.dataset, args.set), system.answer, out)
    if args.answer_only:
        return
    marked = await mark_all(client, out)
    print(f"lagrange {args.dataset}/{args.set}: {marked.score.mean():.3f} over {len(marked)}")


if __name__ == "__main__":
    asyncio.run(main())
