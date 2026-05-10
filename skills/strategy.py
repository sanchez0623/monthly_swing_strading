from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator

from openai import AsyncOpenAI

from core.llm_client import get_llm_config
from core.utils import parse_json_from_response

_PROMPT_PATH = Path(__file__).parent / "prompts" / "strategy.md"

_JSON_SCHEMA = """

---
在完成策略文档后，请额外输出如下 JSON 数据块：
```json
{
  "mode": "A",
  "signal": "🟢可建仓",
  "positions": [
    {"tier": 1, "trigger": "触发条件", "pct": 40.0, "price": 0.0, "shares": 0, "amount": 0.0}
  ],
  "stop_loss": 0.0,
  "take_profits": [
    {"level": 1, "trigger": "触发条件", "action": "操作说明"}
  ],
  "matrix": [
    {"scenario": "首仓阶段", "price": 0.0, "value": 0.0, "pnl": 0.0, "pnl_pct": 0.0}
  ]
}
```"""


def _system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


def _build_user_content(input: dict, json_suffix: str = "") -> str:
    ticker = input.get("ticker") or ""
    capital = input.get("capital", 500_000)
    context = input.get("context") or ""
    parts = [f"请为 {ticker} 生成完整的月度波段交易策略。"]
    parts.append(f"独立资金池大小：{capital:,.0f} 元。")
    if context:
        parts.append(context)
    return "\n".join(parts) + json_suffix


def _build_messages(
    input: dict, history: list[dict] | None, json_suffix: str = ""
) -> list[dict]:
    messages: list[dict] = [{"role": "system", "content": _system_prompt()}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": _build_user_content(input, json_suffix)})
    return messages


async def run(
    input: dict,
    client: AsyncOpenAI,
    history: list[dict] | None = None,
    stream: bool = True,
) -> AsyncGenerator[str, None]:
    """Skill 3 — 交易策略生成（单股，流式输出）.

    input keys:
        ticker  (str):   股票代码或名称
        capital (float): 独立资金池大小（元），默认 500_000
        context (str):   额外背景信息
    history: 可选，支持模块内多轮追问（如“为什么止费2设在XX元？”）
    """
    cfg = get_llm_config()
    messages = _build_messages(input, history)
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


async def run_structured(
    input: dict,
    client: AsyncOpenAI,
    history: list[dict] | None = None,
) -> "StrategyResult":
    """Skill 3 — 返回结构化 StrategyResult，供下游系统解析使用."""
    from core.models import PositionTier, StrategyResult

    cfg = get_llm_config()
    messages = _build_messages(input, history, json_suffix=_JSON_SCHEMA)
    response = await client.chat.completions.create(
        model=cfg.get("model", "deepseek-chat"),
        messages=messages,
        temperature=cfg.get("temperature", 0.3),
        max_tokens=cfg.get("max_tokens", 4096),
        stream=False,
    )
    content = response.choices[0].message.content or ""
    data = parse_json_from_response(content)

    positions: list[PositionTier] = []
    for item in data.get("positions", []):
        try:
            positions.append(PositionTier(**item))
        except Exception:
            pass

    return StrategyResult(
        ticker=input.get("ticker") or "",
        mode=data.get("mode", ""),
        signal=data.get("signal", ""),
        positions=positions,
        stop_loss=data.get("stop_loss", 0.0),
        take_profits=data.get("take_profits", []),
        matrix=data.get("matrix", []),
        raw_response=content,
    )
    if stream:
        async for chunk in response:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
    else:
        yield response.choices[0].message.content or ""
