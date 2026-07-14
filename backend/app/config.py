from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Dataclass holding all runtime configuration settings for the backend.
    
    Attributes:
        database_path: Absolute path to the SQLite DB file.
        openai_api_key: Optional API key. If absent, backend defaults to local token hashing and extractive summaries.
        openai_api_base: Base URL for OpenAI/OpenRouter API calls.
        embedding_model: Model used for text vectorization.
        response_model: Model used to generate answer responses.
    """
    database_path: Path
    openai_api_key: str | None
    openai_api_base: str
    embedding_model: str
    response_model: str


def get_settings() -> Settings:
    """Loads backend configuration from the backend/.env file and applies default values."""
    root = Path(__file__).resolve().parents[2]
    load_dotenv(root / "backend" / ".env")
    
    openai_api_key = os.getenv("OPENAI_API_KEY")
    
    # Infer default API base url dynamically if not specified:
    # OpenRouter keys traditionally start with 'or-' or 'sk-or-'.
    default_base = (
        "https://openrouter.ai/api/v1"
        if openai_api_key and (openai_api_key.startswith("or-") or openai_api_key.startswith("sk-or-"))
        else "https://api.openai.com/v1"
    )
    openai_api_base = os.getenv("OPENAI_API_BASE", default_base)
    
    # Fallback to gpt-4o-mini if using OpenRouter and model is undefined
    response_model = os.getenv("OPENAI_RESPONSE_MODEL")
    if not response_model and "openrouter.ai" in openai_api_base:
        response_model = "gpt-4o-mini"
        
    return Settings(
        database_path=root / "data" / "knowledge_inbox.sqlite3",
        openai_api_key=openai_api_key,
        openai_api_base=openai_api_base,
        embedding_model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
        response_model=response_model or "gpt-4.1-mini",
    )

