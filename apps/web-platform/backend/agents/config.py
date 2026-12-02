from __future__ import annotations

import os
from pathlib import Path
from typing import Final

from dotenv import load_dotenv

ROOT_DIR: Final[Path] = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR.parent / ".env")
load_dotenv(ROOT_DIR / ".env", override=True)
DATA_DIR: Final[Path] = ROOT_DIR / "data"
RAW_DIR: Final[Path] = DATA_DIR / "raw"
PROCESSED_DIR: Final[Path] = DATA_DIR / "processed"
DRAFTS_DIR: Final[Path] = DATA_DIR / "drafts"
MEMORY_DB_PATH: Final[Path] = DATA_DIR / "memory.sqlite3"

for directory in (RAW_DIR, PROCESSED_DIR, DRAFTS_DIR):
    directory.mkdir(parents=True, exist_ok=True)

RSS_FEEDS: Final[list[str]] = [
    "https://news.google.com/rss/search?q=supply+chain+management&hl=en-US&gl=US&ceid=US:en",
    "https://news.google.com/rss/search?q=logistics+technology+supply+chain&hl=en-US&gl=US&ceid=US:en",
    "https://www.supplychaindive.com/feeds/news/",
]

OPENAI_API_KEY: Final[str | None] = os.getenv("OPENAI_API_KEY")
GEMINI_API_KEY: Final[str | None] = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
OPENROUTER_API_KEY: Final[str | None] = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL_NAME: Final[str] = os.getenv("OPENROUTER_MODEL_NAME", "nvidia/nemotron-3-ultra-550b-a55b:free")
OPENROUTER_FALLBACK_MODEL_NAME: Final[str] = "openrouter/free"
GROQ_API_KEY: Final[str | None] = os.getenv("GROQ_API_KEY")
GROQ_MODEL_NAME: Final[str] = os.getenv("GROQ_MODEL_NAME", "qwen/qwen3.8-27b")
CLOUDFLARE_API_TOKEN: Final[str | None] = os.getenv("CLOUDFLARE_AI_API_TOKEN") or os.getenv("CLOUDFLARE_API_TOKEN")
CLOUDFLARE_ACCOUNT_ID: Final[str | None] = os.getenv("CLOUDFLARE_ACCOUNT_ID")
CLOUDFLARE_AI_MODEL: Final[str] = os.getenv("CLOUDFLARE_AI_MODEL", "@cf/meta/llama-3.1-8b-instruct")
HUGGINGFACE_API_KEY: Final[str | None] = os.getenv("HUGGINGFACE_API_KEY") or os.getenv("HF_TOKEN")
HUGGINGFACE_MODEL_NAME: Final[str] = os.getenv("HUGGINGFACE_MODEL_NAME", "")
LLM_PROVIDER: Final[str] = "openrouter"
MODEL_NAME: Final[str] = os.getenv("MODEL_NAME", "gpt-4o-mini")
GEMINI_MODEL_NAME: Final[str] = os.getenv("GEMINI_MODEL_NAME", "gemini-2.5-flash")
TEMPERATURE: Final[float] = float(os.getenv("TEMPERATURE", "0.55"))

BACKEND_URL: Final[str] = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")
API_SECRET_TOKEN: Final[str] = os.getenv("API_SECRET_TOKEN", "")
AGENT_SERVICE_TOKEN: Final[str | None] = os.getenv("AGENT_SERVICE_TOKEN", "").strip() or None


def agent_service_headers() -> dict[str, str]:
    if not AGENT_SERVICE_TOKEN:
        raise RuntimeError("AGENT_SERVICE_TOKEN is required for agent-to-backend requests")
    return {"X-Agent-Service-Token": AGENT_SERVICE_TOKEN}

PIPELINE_BATCH_LIMIT: Final[int] = int(os.getenv("PIPELINE_BATCH_LIMIT", "8"))
MIN_SIMILARITY_TO_MERGE: Final[float] = float(os.getenv("MIN_SIMILARITY_TO_MERGE", "0.74"))
AUTO_APPROVE_PUBLISH: Final[bool] = os.getenv("AUTO_APPROVE_PUBLISH", "false").lower() == "true"
STRICT_LLM_ERRORS: Final[bool] = os.getenv("STRICT_LLM_ERRORS", "false").lower() == "true"
