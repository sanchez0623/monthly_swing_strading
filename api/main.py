from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from core.llm_client import create_async_client, load_settings
from core.pipeline import stream_pipeline

_cfg = load_settings()
_api_cfg = _cfg.get("api", {})


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    yield  # Add startup / shutdown logic here if needed


app = FastAPI(
    title="Monthly Swing Trading System",
    description="四技能月度波段交易 LLM 助手 API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_api_cfg.get("cors_origins", ["*"]),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class QueryRequest(BaseModel):
    query: str = ""


class StrategyRequest(BaseModel):
    ticker: str
    capital: float = 500_000.0
    context: str = ""


# ---------------------------------------------------------------------------
# SSE helper
# ---------------------------------------------------------------------------


def _sse(gen: AsyncGenerator[str, None]) -> StreamingResponse:
    """Wrap an async text generator as a Server-Sent Events response."""

    async def event_stream() -> AsyncGenerator[bytes, None]:
        async for chunk in gen:
            # Each SSE event: one or more "data: …\n" lines followed by "\n"
            for line in chunk.splitlines(keepends=False):
                yield f"data: {line}\n".encode()
            yield b"\n"
        yield b"data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/api/screen")
async def screen(req: QueryRequest) -> StreamingResponse:
    """Skill 1 — 候选池预筛选 (SSE streaming)"""
    from skills import screener

    client = create_async_client()
    return _sse(screener.run(req.model_dump(), client))


@app.post("/api/score")
async def score(req: QueryRequest) -> StreamingResponse:
    """Skill 2 — 多维度评分 (SSE streaming)"""
    from skills import scorer

    client = create_async_client()
    return _sse(scorer.run({"candidates": req.query}, client))


@app.post("/api/strategy")
async def strategy(req: StrategyRequest) -> StreamingResponse:
    """Skill 3 — 交易策略生成 (单股, SSE streaming)"""
    from skills import strategy as strategy_skill

    client = create_async_client()
    return _sse(strategy_skill.run(req.model_dump(), client))


@app.post("/api/clock")
async def clock(req: QueryRequest) -> StreamingResponse:
    """Skill 4 — 策略时钟 (SSE streaming)"""
    from skills import clock as clock_skill

    client = create_async_client()
    return _sse(clock_skill.run({"context": req.query}, client))


@app.post("/api/pipeline")
async def pipeline(req: QueryRequest) -> StreamingResponse:
    """完整四技能流水线 Screen → Score → Clock (SSE streaming)"""
    client = create_async_client()
    return _sse(stream_pipeline(req.query, client))
