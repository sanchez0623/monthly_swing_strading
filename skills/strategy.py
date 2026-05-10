from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator

from openai import AsyncOpenAI

from core.llm_client import get_llm_config

_PROMPT_PATH = Path(__file__).parent / "prompts" / "strategy.md"


def _system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


async def run(
    input: dict,
    client: AsyncOpenAI,
    stream: bool = True,
) -> AsyncGenerator[str, None]:
    """Skill 3 — 阶梯仓位交易策略生成（单股）.

    input keys:
        ticker (str):   股票代码或名称
        capital (float): 独立资金池大小（元），默认 500_000
        context (str):  额外背景信息（技术面/资金面数据、催化事件等）
    """
    cfg = get_llm_config()
    ticker = input.get("ticker") or ""
    capital = input.get("capital", 500_000)
    context = input.get("context") or ""

    parts = [f"请为 {ticker} 生成完整的月度波段交易策略。"]
    parts.append(f"独立资金池大小：{capital:,.0f} 元。")
    if context:
        parts.append(context)
    user_content = "\n".join(parts)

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
