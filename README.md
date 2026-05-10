# Monthly Swing Trading System

Python-based LLM-powered A-share monthly swing trading assistant, driven by four sequential skills.

## Pipeline

```
Skill 1: 候选池预筛选 → Skill 2: 多维度评分 → Skill 3: 交易策略生成 → Skill 4: 策略时钟
```

> Skill 3 is single-stock only and must be run separately after you confirm the target from Skill 2.

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure LLM provider
```bash
cp config/settings.yaml.example config/settings.yaml
# Edit config/settings.yaml to select your provider and model
export LLM_API_KEY=sk-your-api-key-here   # Windows: set LLM_API_KEY=...
```

Supported providers (set `provider` in settings.yaml):

| Provider | `base_url` |
|----------|-----------|
| `openai` | https://api.openai.com/v1 |
| `deepseek` | https://api.deepseek.com/v1 |
| `qwen` | https://dashscope.aliyuncs.com/compatible-mode/v1 |
| `azure` | Set `base_url` explicitly in settings.yaml |
| `local` | http://localhost:11434/v1 (Ollama) |

### 3. Run

**CLI (recommended for daily use):**
```bash
python -m cli screen                                    # Skill 1: 找主线候选池
python -m cli score "太辰光, 胜宏科技, 通富微电"         # Skill 2: 多维度评分
python -m cli strategy 300570 --capital 500000          # Skill 3: 生成交易策略
python -m cli clock                                     # Skill 4: 策略时钟
python -m cli pipeline "帮我找本月可以做的票"             # 完整流水线 (Skill 1→2→4)
```

**REST API (with SSE streaming):**
```bash
uvicorn api.main:app --reload --port 8000
# Docs: http://localhost:8000/docs
```

API endpoints:

| Method | Path | Skill |
|--------|------|-------|
| POST | `/api/screen` | Skill 1 |
| POST | `/api/score` | Skill 2 |
| POST | `/api/strategy` | Skill 3 |
| POST | `/api/clock` | Skill 4 |
| POST | `/api/pipeline` | Full chain |

## Project Structure

```
├── config/settings.yaml.example   # Config template (copy → settings.yaml, gitignored)
├── core/
│   ├── llm_client.py              # OpenAI-compatible client factory
│   ├── models.py                  # Pydantic v2 data models
│   └── pipeline.py                # Auto-chain orchestrator + SQLite session history
├── skills/
│   ├── prompts/                   # LLM system prompts (one .md per skill)
│   ├── screener.py                # Skill 1
│   ├── scorer.py                  # Skill 2
│   ├── strategy.py                # Skill 3
│   └── clock.py                   # Skill 4
├── api/main.py                    # FastAPI app with SSE streaming
├── cli/main.py                    # Typer CLI
├── data/sessions/                 # SQLite session history (gitignored)
└── trading-skills.txt             # Full skill definitions (source of truth)
```

## Key Constraints

- Stocks scoring ≤ 60 pts are excluded from portfolio
- Skill 3 is single-stock only — never batch
- No new positions after 14:55; rule changes only after 15:30
- Data sources: official only (巨潮资讯网, Level-2). UGC platforms (股吧, 财富号) are **forbidden**

See [trading-skills.txt](./trading-skills.txt) for complete skill definitions and scoring rules.