"""Paths, pinned dataset revisions and model settings."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RUNS = ROOT / "runs"
HYDRADB_TOKEN = ROOT / ".hydradb" / "auth-token"

load_dotenv(ROOT / ".env")

DATASETS = {
    "legal": ("VersionRAG/VersionQA-Legal", "6490cd770a69ddb451fed57a7cddf8ada9824f16"),
    "software": ("VersionRAG/VersionQA-Software", "6b76a11a2337597adf555c2d953a0432b0d17634"),
}

VERSIONRAG_REPO = "https://github.com/jofulab/versionrag"
VERSIONRAG_COMMIT = "d19f2cc37d96dd936a2c18fad63618a55c8f43b2"

NIM_BASE_URL = "https://integrate.api.nvidia.com/v1"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY") or ""
GROQ_API_KEY = os.getenv("GROQ_API_KEY") or ""

LLM_MODEL = os.getenv("LLM_MODEL") or "nvidia/nemotron-3.5-super-vl-120b-a12b"
JUDGE_MODEL = os.getenv("JUDGE_MODEL") or "nvidia/nemotron-3-ultra-550b-a55b"
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL") or "nvidia/nemotron-3.5-embed-1b"
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL") or "openai/gpt-oss-120b"
NIM_RPM = int(os.getenv("NIM_REQUESTS_PER_MINUTE") or 38)
# Paid list price of the answer model in USD per million tokens, for the report's cost column.
LLM_PRICE_IN = float(os.getenv("LLM_PRICE_IN_PER_M") or 0.15)
LLM_PRICE_OUT = float(os.getenv("LLM_PRICE_OUT_PER_M") or 0.50)
GROQ_RPM = 25

SELFGRAPH_URI = os.getenv("SELFGRAPH_URI") or "bolt://127.0.0.1:17687"

# Same retrieval depth as the VersionRAG query API default.
TOP_K = 5


def require_key() -> str:
    if not NVIDIA_API_KEY:
        raise SystemExit("NVIDIA_API_KEY is empty in .env: model steps cannot run.")
    return NVIDIA_API_KEY
