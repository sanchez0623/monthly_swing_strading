from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator

from openai import AsyncOpenAI

from core.llm_client import get_llm_config

_PROMPT_PATH = Path(__file__).parent / "prompts" / "screener.md"


def _system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


async def run(
    input: dict,
    client: AsyncOpenAI,
    stream: bool = True,
) -> AsyncGenerator[str, None]:
    """Skill 1 — 候选池预筛选.

    input keys:
        query (str): 用户的选股需求描述
    """
    cfg = get_llm_config()
    query = input.get("query") or "请帮我筛选本月主线板块和候选股票池。"
    messages = [
        {"role": "system", "content": _system_prompt()},
        {"role": "user", "content": query},
    ]
    response = await client.chat.completions.create(
        model=cfg.get("model", "deepseek-chat"),
        messages=messages,
        temperature=cfg.get("temperature", 0.3),
        max_tokens=cfg.get("max_tokens", 4096),
        stream=stream,
    )
    if stream:
        async for chunk in response:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
    else:
        yield response.choices[0].message.content or ""
