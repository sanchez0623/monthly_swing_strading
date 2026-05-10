from __future__ import annotations

import json
from pathlib import Path
from typing import AsyncGenerator

from openai import AsyncOpenAI

from core.llm_client import get_llm_config
from core.utils import parse_json_from_response

_PROMPT_PATH = Path(__file__).parent / "prompts" / "scorer.md"

_JSON_SCHEMA = """

---
在完成分析后，请紧跟在分析文本后额外输出如下 JSON 数据块：
```json
{
  "rankings": [
    {
      "rank": 1,
      "name": "股票名称",
      "code": "000000",
      "scores": {
        "technical": 26.0,
        "capital_flow": 18.0,
        "macro_industry": 19.0,
        "fundamental": 14.0,
        "sentiment": 7.0
      }
    }
  ],
  "top3": ["首选股票名", "次选股票名", "备选股票名"]
}
```"""


def _system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8")


def _build_user_content(input: dict, json_suffix: str = "") -> str:
    candidates = input.get("candidates") or ""
    mainlines = input.get("mainlines", [])
    mainlines_str = "、".join(mainlines) if isinstance(mainlines, list) else str(mainlines)
    parts = []
    if mainlines_str:
        parts.append(f"本月主线：{mainlines_str}")
    parts.append(
        f"候选股票（来自预筛选模块）：\n{candidates}"
    )
    return "\n\n".join(parts) + json_suffix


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
    """Skill 2 — 多维度量化评分（流式输出）.

    input keys:
        candidates (str | list): 候选股票列表（可以是文本或 JSON 字符串）
        mainlines  (list[str]):  主线板块名称（可选，来自 M1 输出）
    history: 可选，支持模块内多轮追问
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
) -> "ScorerResult":
    """Skill 2 — 返回结构化 ScorerResult，供 pipeline JSON 串联使用."""
    from core.models import DimensionScore, ScorerResult, StockScore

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

    rankings: list[StockScore] = []
    for item in data.get("rankings", []):
        try:
            scores_raw = item.get("scores", {})
            rankings.append(
                StockScore(
                    rank=item["rank"],
                    name=item["name"],
                    code=item.get("code", ""),
                    scores=DimensionScore(**scores_raw),
                )
            )
        except Exception:
            pass

    return ScorerResult(
        rankings=rankings,
        top3=data.get("top3", []),
        raw_response=content,
    )
