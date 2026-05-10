from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator

from openai import AsyncOpenAI

from core.llm_client import get_llm_config
from core.utils import parse_json_from_response

_PROMPT_PATH = Path(__file__).parent / "prompts" / "clock.md"

_JSON_SCHEMA = """

---
在输出任务清单后，请额外输出如下 JSON 数据块：
```json
{
  "time_slot": "盘前",
  "tasks": [
    {"time": "08:30", "action": "推演高开低开四条路径", "priority": "high"}
  ],
  "alerts": ["禁止操作1", "禁止操作2"],
  "next_consultation": "11:30 持仓诊断"
}
```"""


def _system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


def _build_messages(
    context: str, history: list[dict] | None, json_suffix: str = ""
) -> list[dict]:
    messages: list[dict] = [{"role": "system", "content": _system_prompt()}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": context + json_suffix})
    return messages


async def run(
    input: dict,
    client: AsyncOpenAI,
    history: list[dict] | None = None,
    stream: bool = True,
) -> AsyncGenerator[str, None]:
    """Skill 4 — 策略时钟（流式输出）.

    input keys:
        context (str): 当前持仓状态描述，或用户当前问题
    history: 可选，支持模块内多轮追问
    """
    cfg = get_llm_config()
    context = input.get("context") or "请给出今天的策略时钟安排。"
    messages = _build_messages(context, history)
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
) -> "ClockResult":
    """Skill 4 — 返回结构化 ClockResult."""
    from core.models import ClockResult, ClockTask

    cfg = get_llm_config()
    context = input.get("context") or "请给出今天的策略时钟安排。"
    messages = _build_messages(context, history, json_suffix=_JSON_SCHEMA)
    response = await client.chat.completions.create(
        model=cfg.get("model", "deepseek-chat"),
        messages=messages,
        temperature=cfg.get("temperature", 0.3),
        max_tokens=cfg.get("max_tokens", 4096),
        stream=False,
    )
    content = response.choices[0].message.content or ""
    data = parse_json_from_response(content)

    tasks: list[ClockTask] = []
    for item in data.get("tasks", []):
        try:
            tasks.append(ClockTask(**item))
        except Exception:
            pass

    return ClockResult(
        time_slot=data.get("time_slot", ""),
        tasks=tasks,
        alerts=data.get("alerts", []),
        next_consultation=data.get("next_consultation", ""),
        raw_response=content,
    )
