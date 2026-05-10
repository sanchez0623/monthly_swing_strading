from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from openai import AsyncOpenAI, OpenAI

_PROVIDER_BASE_URLS: dict[str, str] = {
    "openai":   "https://api.openai.com/v1",
    "deepseek": "https://api.deepseek.com/v1",
    "qwen":     "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "azure":    "",   # Requires explicit base_url in config/settings.yaml
    "local":    "http://localhost:11434/v1",  # Ollama
}


@lru_cache(maxsize=1)
def load_settings() -> dict:
    """Load config/settings.yaml once and cache it.

    The real settings.yaml is gitignored. Copy config/settings.yaml.example
    and set LLM_API_KEY in your environment before running.
    """
    path = Path(__file__).parent.parent / "config" / "settings.yaml"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def get_llm_config() -> dict:
    return load_settings().get("llm", {})


def _resolve_client_params() -> tuple[str, str]:
    """Return (api_key, base_url) from env vars + settings."""
    cfg = get_llm_config()
    provider = cfg.get("provider", "openai")
    base_url = cfg.get("base_url") or _PROVIDER_BASE_URLS.get(
        provider, _PROVIDER_BASE_URLS["openai"]
    )
    api_key = (
        os.environ.get("LLM_API_KEY")
        or cfg.get("api_key")
        or "sk-placeholder"
    )
    return api_key, base_url


def create_client() -> OpenAI:
    """Synchronous OpenAI-compatible client."""
    api_key, base_url = _resolve_client_params()
    return OpenAI(api_key=api_key, base_url=base_url)


def create_async_client() -> AsyncOpenAI:
    """Async OpenAI-compatible client (for skills and FastAPI)."""
    api_key, base_url = _resolve_client_params()
    return AsyncOpenAI(api_key=api_key, base_url=base_url)
