"""Marks a generated answer against the reference, 0 or 1, with the judge model.

The rule follows the VersionRAG audit codebook: judge only the fact the question
asks for; paraphrase and extra correct detail are fine; a wrong value, the right
item with wrong specifics, an omission, or a refusal is 0.
"""

from __future__ import annotations

from . import config
from .llm import Client

SYSTEM = """You grade answers to questions about versioned documents.

Decide whether the generated answer matches the reference answer.

1. Read the question and state to yourself the target fact it asks for: a version, a date, a name, a value, a behaviour, a change, a list.
2. Find that fact in the reference. The reference may add detail the question did not ask for; that extra detail is not required.
3. Output 1 if the generated answer asserts the same target fact. Ignore wording, formatting, units, length, and extra correct detail.
4. Output 0 if the generated answer gives a different or contradictory value, names the right item with the wrong version or specifics, leaves the target fact out, or declines, hedges or says the information is unavailable while the reference states a fact.
5. If the reference itself says no information is available, output 1 only when the generated answer also declines.

Reply with JSON only: {"reason": "<one short sentence>", "score": 0 or 1}"""


async def mark(client: Client, question: str, reference: str, answer: str) -> tuple[int, str]:
    user = f"Question:\n{question}\n\nReference answer:\n{reference}\n\nGenerated answer:\n{answer}"
    out = await client.chat_json(SYSTEM, user, model=config.JUDGE_MODEL)
    score = out.get("score")
    return (1 if str(score).strip() == "1" else 0), str(out.get("reason", ""))
