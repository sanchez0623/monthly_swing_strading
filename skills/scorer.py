from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator

from openai import AsyncOpenAI

from core.llm_client import get_llm_config

_PROMPT_PATH = Path(__file__).parent / "prompts" / "scorer.md"


def _system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


async def run(
    input: dict,
    client: AsyncOpenAI,
    stream: bool = True,
) -> AsyncGenerator[str, None]:
    """Skill 2 — 多维度量化评分.

    input keys:
        candidates (str): 候选股票列表描述（可以是 Skill 1 的原始输出）
    """
    cfg = get_llm_config()
    candidates = input.get("candidates") or ""
    user_content = (
        f"请对以下候选股票进行多维度量化评分（五维度固定权重体系）：\n\n{candidates}"
    )
    messages = [
        {"role": "system", "content": _system_prompt()},
        {"role": "user", "content": user_content},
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
