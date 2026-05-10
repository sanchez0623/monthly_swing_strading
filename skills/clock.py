from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator

from openai import AsyncOpenAI

from core.llm_client import get_llm_config

_PROMPT_PATH = Path(__file__).parent / "prompts" / "clock.md"


def _system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


async def run(
    input: dict,
    client: AsyncOpenAI,
    stream: bool = True,
) -> AsyncGenerator[str, None]:
    """Skill 4 — 策略时钟.

    input keys:
        context (str): 当前持仓状态描述，或用户当前问题
    """
    cfg = get_llm_config()
    context = input.get("context") or "请给出今天的策略时钟安排。"
    messages = [
        {"role": "system", "content": _system_prompt()},
        {"role": "user", "content": context},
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
