from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator, Callable

import aiosqlite
from openai import AsyncOpenAI

from .llm_client import create_async_client, load_settings
from .models import ClockResult, PipelineResult, ScreenerResult, ScorerResult

# Ordered pipeline stages (strategy is single-stock interactive — excluded from auto-chain)
_SKILL_ORDER = ["screen", "score", "clock"]

_SKILL_TRIGGERS: dict[str, list[str]] = {
    "screen":   ["找主线", "选股", "候选池", "筛选", "主线", "推荐票"],
    "score":    ["打分", "评分", "排名", "多维度", "量化"],
    "strategy": ["策略", "怎么操作", "建仓", "交易计划", "交易策略"],
    "clock":    ["时钟", "什么时候", "看盘", "节奏", "策略时钟"],
}


def detect_start_skill(query: str) -> str:
    """Return the first pipeline skill whose trigger keywords match the query."""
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

    Each module is called via run_structured() so that M1's parsed candidates
    are injected into M2 as a typed JSON list — not raw LLM text.  The human-
    readable portion (raw_response) is still yielded for display.

    Skill 3 (strategy) is excluded: it requires a single user-confirmed ticker.
    Run it separately with ``cli strategy <ticker>``.
    """
    from skills import clock as clock_mod
    from skills import scorer as scorer_mod
    from skills import screener as screener_mod

    client = client or create_async_client()
    start_skill = detect_start_skill(user_query)
    start_idx = _SKILL_ORDER.index(start_skill)

    screener_result: ScreenerResult | None = None

    for skill_name in _SKILL_ORDER[start_idx:]:

        # ── M1: 候选池预筛选 ──────────────────────────────────────────────────
        if skill_name == "screen":
            yield "▶ [Skill 1] 候选池预筛选\n\n"
            screener_result = await screener_mod.run_structured(
                {"query": user_query}, client
            )
            yield screener_result.raw_response
            await _save_session("screen", user_query, screener_result.raw_response)
            n = len(screener_result.candidates)
            sectors = "、".join(screener_result.mainlines) or "—"
            yield f"\n\n✓ 主线：{sectors}  |  候选股：{n} 只\n"

        # ── M2: 多维度评分（JSON 串联 M1 输出）─────────────────────────────────
        elif skill_name == "score":
            if not screener_result or not screener_result.candidates:
                yield "\n⚠️  M1 未返回候选股，跳过评分步骤。\n"
                break

            yield "\n\n▶ [Skill 2] 多维度评分\n\n"

            # Pass typed candidates as a JSON string — clean contract, not raw text
            candidates_json = json.dumps(
                [c.model_dump(exclude={"gain_10d", "pullback_line", "volume_ratio"})
                 for c in screener_result.candidates],
                ensure_ascii=False,
                indent=2,
            )
            scorer_input = {
                "candidates": candidates_json,
                "mainlines": screener_result.mainlines,
            }
            scorer_result = await scorer_mod.run_structured(scorer_input, client)
            yield scorer_result.raw_response
            await _save_session(
                "score", candidates_json[:300], scorer_result.raw_response
            )
            if scorer_result.top3:
                yield f"\n\n✓ 首选标的：{'、'.join(scorer_result.top3)}\n"
            disqualified = [r for r in scorer_result.rankings if not r.qualified]
            if disqualified:
                names = "、".join(r.name for r in disqualified)
                yield f"⚠️  以下标的总分 ≤ 60，不纳入建仓：{names}\n"

        # ── M4: 策略时钟 ──────────────────────────────────────────────────────
        elif skill_name == "clock":
            yield "\n\n▶ [Skill 4] 策略时钟\n\n"
            clock_result = await clock_mod.run_structured(
                {"context": user_query}, client
            )
            yield clock_result.raw_response
            await _save_session("clock", user_query, clock_result.raw_response)
            if clock_result.next_consultation:
                yield f"\n\n⏰ 下次建议咨询：{clock_result.next_consultation}\n"

    yield (
        "\n\n✅ 流水线执行完毕。"
        "如需为单只股票生成完整交易策略，请运行：python -m cli strategy <股票代码>\n"
    )


async def run_full_pipeline(
    user_query: str,
    client: AsyncOpenAI | None = None,
    on_chunk: Callable[[str], None] | None = None,
) -> PipelineResult:
    """Non-streaming wrapper: collect pipeline output into a PipelineResult.

    Prefer stream_pipeline() for real-time output. Use this when you need
    the fully parsed result objects (e.g. from the FastAPI /api/pipeline endpoint).
    """
    from skills import clock as clock_mod
    from skills import scorer as scorer_mod
    from skills import screener as screener_mod

    client = client or create_async_client()
    start_skill = detect_start_skill(user_query)
    start_idx = _SKILL_ORDER.index(start_skill)

    result = PipelineResult()
    screener_result: ScreenerResult | None = None

    for skill_name in _SKILL_ORDER[start_idx:]:
        if skill_name == "screen":
            screener_result = await screener_mod.run_structured(
                {"query": user_query}, client
            )
            result.screener = screener_result
            if on_chunk:
                on_chunk(screener_result.raw_response)

        elif skill_name == "score":
            if not screener_result or not screener_result.candidates:
                break
            candidates_json = json.dumps(
                [c.model_dump(exclude={"gain_10d", "pullback_line", "volume_ratio"})
                 for c in screener_result.candidates],
                ensure_ascii=False,
            )
            scorer_result = await scorer_mod.run_structured(
                {"candidates": candidates_json, "mainlines": screener_result.mainlines},
                client,
            )
            result.scorer = scorer_result
            if on_chunk:
                on_chunk(scorer_result.raw_response)

        elif skill_name == "clock":
            clock_result = await clock_mod.run_structured(
                {"context": user_query}, client
            )
            result.clock = clock_result
            if on_chunk:
                on_chunk(clock_result.raw_response)

    return result
