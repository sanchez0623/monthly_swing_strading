# Monthly Swing Trading System — Agent Instructions

## Project Overview

A four-skill sequential trading pipeline for A-share monthly swing trading. The four skills form a strict execution order:

```
Skill 1: 候选池预筛选 → Skill 2: 多维度评分 → Skill 3: 交易策略生成 → Skill 4: 策略时钟
```

Full skill definitions are in [trading-skills.txt](./trading-skills.txt).

## Four Core Skills (Sequential Pipeline)

| # | Skill Name | Trigger | Output |
|---|-----------|---------|--------|
| 1 | `monthly-swing-candidate-screener` | 找主线/选股/候选池 | 3 sectors + ≤9 candidate stocks |
| 2 | `multi-dimension-stock-scoring` | 打分/评分/排名 | Scored ranking table (5 dimensions, 100pt total) |
| 3 | `tiered-position-trading-strategy` | 生成策略/怎么操作 | Full entry/exit plan for a single stock |
| 4 | `swing-trading-strategy-clock` | 什么时候看盘/时钟 | Daily/monthly task schedule |

## Scoring Weight System (Skill 2 — fixed, never change)

| Dimension | Weight | Max Score |
|-----------|--------|-----------|
| 技术面 | 35% | 35 pts |
| 资金面 | 20% | 20 pts |
| 宏观/产业 | 20% | 20 pts |
| 基本面 | 15% | 15 pts |
| 情绪/估值 | 10% | 10 pts |

## Key Constraints for AI Agents

- **Data sources**: Only official sources (巨潮资讯网 PDF, Level-2 data). UGC platforms (股吧, 财富号) are strictly forbidden.
- **Score threshold**: Stocks with total score ≤ 60 pts must NOT be added to portfolio.
- **Skill 3 is single-stock only**: Never generate batch strategies for multiple stocks simultaneously.
- **Time rules**: No new positions after 14:55; all rule changes must happen post-market (after 15:30).
- **Trading board rules**: 沪市主板 minimum 100 shares; 科创板 minimum 200 shares with 1-share increments.

## Planned System Architecture

This project is being developed into a **Python-based LLM-powered trading assistant** with:

- OpenAI-compatible LLM client (supports DeepSeek, Qwen, Azure OpenAI, etc. via `base_url`)
- Four skill modules as structured system-prompt + output parsers
- Pipeline orchestrator that auto-chains skills
- FastAPI REST API with streaming (SSE)
- CLI for daily use
- SQLite session history

See [README.md](./README.md) for setup instructions once implemented.

## Development Conventions (once code exists)

- Python 3.11+, use `uv` or `pip` with `requirements.txt`
- Pydantic v2 for all data models
- `openai` SDK for all LLM calls (configurable `base_url` for provider switching)
- Skill system prompts live in `skills/prompts/` as `.md` files
- Config in `config/settings.yaml`, never hardcode API keys
