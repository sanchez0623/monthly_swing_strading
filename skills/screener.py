from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator

from openai import AsyncOpenAI

from core.llm_client import get_llm_config
from core.utils import parse_json_from_response

_PROMPT_PATH = Path(__file__).parent / "prompts" / "screener.md"

# JSON schema appended to user message when calling run_structured()
_JSON_SCHEMA = """

---
在完成上述分析后，请紧跟在分析文本后面额外输出如下 JSON 数据块：
```json
{
  "mainlines": ["板块名1", "板块名2", "板块名3"],
  "candidates": [
    {
      "code": "000000",
      "name": "股票名称",
      "sector": "所属主线板块",
      "reason": "入选核心理由（一句话）"
    }
  ]
}
```"""


def _system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


def _build_messages(
    query: str,
    history: list[dict] | None,
    json_suffix: str = "",
) -> list[dict]:
    messages: list[dict] = [{"role": "system", "content": _system_prompt()}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": query + json_suffix})
    return messages


async def run(
    input: dict,
    client: AsyncOpenAI,
    history: list[dict] | None = None,
    stream: bool = True,
) -> AsyncGenerator[str, None]:
    """Skill 1 — 候选池预筛选（流式输出）.

    input keys:
        query (str): 用户的选股需求描述
    history: 可选，注入前几轮对话实现模块内多轮追问
    """
    cfg = get_llm_config()
    query = input.get("query") or "请帮我筛选本月主线板块和候选股票池。"
    messages = _build_messages(query, history)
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
) -> "ScreenerResult":
    """Skill 1 — 返回结构化 ScreenerResult，供 pipeline JSON 串联使用.

    LLM 在人类可读分析之后额外输出 JSON 块，本函数负责解析。
    """
    from core.models import ScreenerResult, StockCandidate

    cfg = get_llm_config()
    query = input.get("query") or "请帮我筛选本月主线板块和候选股票池。"
    messages = _build_messages(query, history, json_suffix=_JSON_SCHEMA)
    response = await client.chat.completions.create(
        model=cfg.get("model", "deepseek-chat"),
        messages=messages,
        temperature=cfg.get("temperature", 0.3),
        max_tokens=cfg.get("max_tokens", 4096),
        stream=False,
    )
    content = response.choices[0].message.content or ""
    data = parse_json_from_response(content)

    candidates: list[StockCandidate] = []
    for item in data.get("candidates", []):
        try:
            candidates.append(StockCandidate(**item))
        except Exception:
            pass

    return ScreenerResult(
        mainlines=data.get("mainlines", []),
        candidates=candidates,
        raw_response=content,
    )
