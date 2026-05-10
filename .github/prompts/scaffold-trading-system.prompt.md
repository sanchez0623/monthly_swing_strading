---
name: scaffold-trading-system
description: >-
  搭建月度波段交易系统的完整项目骨架。Use when: 初始化项目结构/scaffold/创建项目骨架/
  生成目录结构/设置 LLM 客户端/创建 FastAPI 服务/创建 CLI。
---

# Scaffold Monthly Swing Trading System

Generate the complete project scaffold for the four-skill LLM trading assistant.

## Project Structure to Create

```
monthly_swing_strading/
├── config/
│   └── settings.yaml          # LLM provider + app config template
├── skills/
│   ├── __init__.py
│   ├── prompts/               # System prompt .md files (one per skill)
│   │   ├── screener.md        # Skill 1 system prompt
│   │   ├── scorer.md          # Skill 2 system prompt
│   │   ├── strategy.md        # Skill 3 system prompt
│   │   └── clock.md           # Skill 4 system prompt
│   ├── screener.py            # Skill 1: 候选池预筛选
│   ├── scorer.py              # Skill 2: 多维度评分
│   ├── strategy.py            # Skill 3: 交易策略生成
│   └── clock.py               # Skill 4: 策略时钟
├── core/
│   ├── __init__.py
│   ├── llm_client.py          # OpenAI-compatible client factory
│   ├── pipeline.py            # Auto-chain Skill 1→2→3→4
│   └── models.py              # Pydantic data models
├── api/
│   ├── __init__.py
│   └── main.py                # FastAPI app with SSE streaming
├── cli/
│   ├── __init__.py
│   └── main.py                # Typer CLI (daily use)
├── data/
│   └── sessions/              # SQLite session history
├── requirements.txt
├── .gitignore                 # Must include: *.env, config/settings.yaml
└── README.md
```

## Key Interfaces to Implement

### LLM Client (core/llm_client.py)
```python
def create_client(provider: str = "openai") -> OpenAI:
    # Loads base_url and api_key from settings
    # Supported: openai, deepseek, qwen, azure, local (ollama)
```

### Pipeline (core/pipeline.py)
```python
async def run_full_pipeline(user_query: str) -> PipelineResult:
    # Auto-detects which skill to start from
    # Chains skills with user confirmation between steps
    # Stores result in SQLite session history
```

### Four Skill Entry Points
Each skill in `skills/*.py` must implement:
```python
async def run(input: dict, client: OpenAI, stream: bool = True) -> AsyncIterator[str]:
    # Build messages with system prompt from skills/prompts/<skill>.md
    # Call client.chat.completions.create(stream=stream)
    # Yield content chunks
```

## Config Template (config/settings.yaml)
```yaml
llm:
  provider: deepseek          # openai | deepseek | qwen | azure | local
  base_url: https://api.deepseek.com/v1
  api_key: ${LLM_API_KEY}    # Load from env var
  model: deepseek-chat
  temperature: 0.3
  max_tokens: 4096

api:
  host: 0.0.0.0
  port: 8000
  cors_origins: ["http://localhost:3000"]

data:
  db_path: data/sessions/trading.db
```

## CLI Commands to Create
```
python -m cli screen              # Run Skill 1
python -m cli score               # Run Skill 2
python -m cli strategy <ticker>   # Run Skill 3
python -m cli clock               # Run Skill 4
python -m cli pipeline            # Run full chain
```

Now generate all files following the AGENTS.md conventions. Start with `core/` then `skills/` then `api/` and `cli/`.
