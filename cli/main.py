from __future__ import annotations

import asyncio
import sys
from typing import Annotated, AsyncGenerator

import typer
from rich.console import Console

app = typer.Typer(
    name="trading",
    help="月度波段交易系统 CLI — 四技能顺序执行",
    no_args_is_help=True,
)
console = Console()


def _stream(coro_gen: AsyncGenerator[str, None]) -> None:
    """Run an async generator to completion, printing each chunk immediately."""

    async def _inner() -> None:
        async for chunk in coro_gen:
            print(chunk, end="", flush=True)
        print()  # final newline

    asyncio.run(_inner())


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


@app.command()
def screen(
    query: Annotated[
        str,
        typer.Argument(help="选股需求描述"),
    ] = "请帮我筛选本月主线板块和候选股票池。",
) -> None:
    """Skill 1 — 候选池预筛选：找主线板块 + ≤9只候选股。"""
    from skills import screener
    from core.llm_client import create_async_client

    console.print("[bold blue]▶ Skill 1: 候选池预筛选[/bold blue]\n")
    _stream(screener.run({"query": query}, create_async_client()))


@app.command()
def score(
    candidates: Annotated[
        str,
        typer.Argument(help="候选股票列表描述（逗号分隔或自然语言描述均可）"),
    ],
) -> None:
    """Skill 2 — 多维度量化评分：五维度100分满分打分并排名。"""
    from skills import scorer
    from core.llm_client import create_async_client

    console.print("[bold blue]▶ Skill 2: 多维度评分[/bold blue]\n")
    _stream(scorer.run({"candidates": candidates}, create_async_client()))


@app.command(name="strategy")
def strategy_cmd(
    ticker: Annotated[str, typer.Argument(help="股票代码或名称（单只）")],
    capital: Annotated[
        float,
        typer.Option("--capital", "-c", help="独立资金池大小（元）"),
    ] = 500_000.0,
    context: Annotated[
        str,
        typer.Option("--context", help="额外背景信息：技术面/资金面数据、催化事件等"),
    ] = "",
) -> None:
    """Skill 3 — 交易策略生成（单股）：阶梯建仓 + 止盈止损 + 收益矩阵。"""
    from skills import strategy
    from core.llm_client import create_async_client

    console.print(f"[bold blue]▶ Skill 3: 交易策略生成 — {ticker}[/bold blue]\n")
    _stream(
        strategy.run(
            {"ticker": ticker, "capital": capital, "context": context},
            create_async_client(),
        )
    )


@app.command()
def clock(
    context: Annotated[
        str,
        typer.Argument(help="当前持仓状态描述（可选）"),
    ] = "",
) -> None:
    """Skill 4 — 策略时钟：盘前/盘中/盘后任务清单 + 月度节点提醒。"""
    from skills import clock as clock_skill
    from core.llm_client import create_async_client

    console.print("[bold blue]▶ Skill 4: 策略时钟[/bold blue]\n")
    _stream(
        clock_skill.run(
            {"context": context or "请给出今天的策略时钟安排。"},
            create_async_client(),
        )
    )


@app.command()
def pipeline(
    query: Annotated[
        str,
        typer.Argument(help="交易需求描述"),
    ] = "帮我找本月可以做的票",
) -> None:
    """完整流水线：Skill 1 → 2 → 4（Skill 3 需单独对单只股票运行）。"""
    from core.pipeline import stream_pipeline
    from core.llm_client import create_async_client

    console.print("[bold green]▶ 启动完整交易流水线[/bold green]\n")
    _stream(stream_pipeline(query, create_async_client()))


if __name__ == "__main__":
    app()
