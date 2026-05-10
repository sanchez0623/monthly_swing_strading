---
applyTo: "**/*.py"
description: >
  月度波段交易系统 Python 编码规范。Use when writing or reviewing Python code
  in this trading system project.
---

# Python Coding Standards for Trading System

## LLM Client Pattern

Always use the `openai` SDK with configurable `base_url` for provider switching:

```python
from openai import OpenAI

client = OpenAI(
    api_key=settings.llm.api_key,
    base_url=settings.llm.base_url,  # e.g., "https://api.deepseek.com/v1"
)
```

Never hardcode provider URLs or API keys. Always load from `config/settings.yaml` via `pydantic-settings`.

## Skill Module Pattern

Each skill module must expose:
```python
async def run(input: SkillInput, client: OpenAI) -> SkillOutput:
    """Single entry point for each skill."""
```

Skill system prompts are loaded from `skills/prompts/<skill_name>.md`, not inlined in code.

## Data Validation Rules

- All stock data must pass through Pydantic models before use
- Score total must equal sum of all dimension scores (assert this)
- Stock codes: A-share format validation (6 digits, prefix 60/00/30/68)
- Never accept float scores beyond 2 decimal places for display

## Error Handling

- LLM API errors: retry with exponential backoff (max 3 attempts)
- Missing market data: raise `DataUnavailableError`, do NOT fabricate values
- UGC data detected: raise `UGCDataError` with source details

## Security

- API keys must come from environment variables or encrypted config, never git-committed
- Add `config/settings.yaml` and `*.env` to `.gitignore`
