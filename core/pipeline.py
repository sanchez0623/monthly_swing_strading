from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator, Callable

import aiosqlite
from openai import AsyncOpenAI

from .llm_client import create_async_client, load_settings
from .models import ClockResult, PipelineResult, ScreenerResult, ScorerResult

# Ordered pipeline stages (strategy is interactive-only, excluded from auto-chain)
_SKILL_ORDER = ["screen", "score", "clock"]

_SKILL_TRIGGERS: dict[str, list[str]] = {
    "screen":   ["找主线", "选股", "候选池", "筛选", "主线", "推荐票"],
    "score":    ["打分", "评分", "排名", "多维度", "量化"],
    "strategy": ["策略", "怎么操作", "建仓", "交易计划", "交易策略"],
    "clock":    ["时钟", "什么时候", "看盘", "节奏", "策略时钟"],
}


def detect_start_skill(query: str) -> str:
    """Return the first skill in pipeline order whose trigger keywords match."""
    for skill in _SKILL_ORDER:
        if any(kw in query for kw in _SKILL_TRIGGERS[skill]):
            return skill
    return "screen"  # default: start from the beginning


async def _save_session(skill: str, input_summary: str, response: str) -> str:
    cfg = load_settings()
    db_path = cfg.get("data", {}).get("db_path", "data/sessions/trading.db")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    session_id = str(uuid.uuid4())
    async with aiosqlite.connect(db_path) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                skill TEXT NOT NULL,
                input_summary TEXT,
                raw_response TEXT
            )
            """
        )
        await db.execute(
            "INSERT INTO sessions VALUES (?, ?, ?, ?, ?)",
            (
                session_id,
                datetime.now().isoformat(),
                skill,
                input_summary[:500],
                response,
            ),
        )
        await db.commit()
    return session_id


async def stream_pipeline(
    user_query: str,
    client: AsyncOpenAI | None = None,
) -> AsyncGenerator[str, None]:
    """Stream the full Skill 1 → 2 → 4 pipeline, yielding text chunks.

    Skill 3 (strategy) is excluded because it requires a single ticker
    confirmed by the user — run it separately with `cli strategy <ticker>`.
    """
    # Deferred imports to avoid circular references at module load time
    from skills import screener as screener_mod
    from skills import scorer as scorer_mod
    from skills import clock as clock_mod

    client = client or create_async_client()
    start_skill = detect_start_skill(user_query)
    start_idx = _SKILL_ORDER.index(start_skill)

    screener_output = ""

    for skill_name in _SKILL_ORDER[start_idx:]:
        if skill_name == "screen":
            yield "\n▶ [Skill 1] 候选池预筛选\n\n"
            chunks: list[str] = []
            async for chunk in screener_mod.run({"query": user_query}, client):
                chunks.append(chunk)
                yield chunk
            screener_output = "".join(chunks)
            await _save_session("screen", user_query, screener_output)

        elif skill_name == "score":
            if not screener_output:
                break
            yield "\n\n▶ [Skill 2] 多维度评分\n\n"
            chunks = []
            async for chunk in scorer_mod.run({"candidates": screener_output}, client):
                chunks.append(chunk)
                yield chunk
            await _save_session("score", "from screener output", "".join(chunks))

        elif skill_name == "clock":
            yield "\n\n▶ [Skill 4] 策略时钟\n\n"
            chunks = []
            async for chunk in clock_mod.run({"context": user_query}, client):
                chunks.append(chunk)
                yield chunk
            await _save_session("clock", user_query, "".join(chunks))

    yield "\n\n✅ 流水线执行完毕。如需生成单股交易策略，请运行：python -m cli strategy <股票代码>\n"


async def run_full_pipeline(
    user_query: str,
    client: AsyncOpenAI | None = None,
    on_chunk: Callable[[str], None] | None = None,
) -> PipelineResult:
    """Non-streaming pipeline that collects results and returns PipelineResult.

    Use stream_pipeline() for real-time streaming output.
    """
    result = PipelineResult()
    screener_raw = ""
    scorer_raw = ""
    clock_raw = ""

    async for chunk in stream_pipeline(user_query, client):
        if on_chunk:
            on_chunk(chunk)
        # Accumulate raw chunks for result assembly (simplified — no section parsing)
        if "▶ [Skill 1]" in chunk:
            screener_raw = ""
        elif "▶ [Skill 2]" in chunk:
            scorer_raw = ""
        elif "▶ [Skill 4]" in chunk:
            clock_raw = ""
        else:
            # Append to the last active buffer
            if clock_raw is not None:
                clock_raw += chunk
            elif scorer_raw is not None:
                scorer_raw += chunk
            else:
                screener_raw += chunk

    if screener_raw:
        result.screener = ScreenerResult(raw_response=screener_raw)
    if scorer_raw:
        result.scorer = ScorerResult(raw_response=scorer_raw)
    if clock_raw:
        result.clock = ClockResult(raw_response=clock_raw)

    return result
