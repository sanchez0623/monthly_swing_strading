from __future__ import annotations

from pydantic import BaseModel, Field, computed_field

# ---------------------------------------------------------------------------
# M1 — 候选池预筛选
# ---------------------------------------------------------------------------


class StockCandidate(BaseModel):
    """JSON contract: {code, name, sector, reason} — extras are optional."""

    code: str
    name: str
    sector: str
    reason: str = Field(default="", description="入选核心理由")
    # Optional enrichment fields (may be absent in JSON output)
    gain_10d: float = Field(default=0.0, description="近10日涨幅 (%)")
    pullback_line: str = Field(default="", description="回踩均线, e.g. MA5")
    volume_ratio: float = Field(default=0.0, description="缩量比")


class ScreenerResult(BaseModel):
    """M1 output — matches {mainlines, candidates} JSON schema."""

    mainlines: list[str] = Field(default_factory=list, description="3个主线板块")
    candidates: list[StockCandidate] = Field(default_factory=list)
    date: str = ""
    raw_response: str = ""


# ---------------------------------------------------------------------------
# M2 — 多维度量化评分
# ---------------------------------------------------------------------------


class DimensionScore(BaseModel):
    """JSON contract: {technical, capital_flow, macro_industry, fundamental, sentiment}"""

    technical: float = Field(ge=0, le=35, description="技术面 (满分35)")
    capital_flow: float = Field(ge=0, le=20, description="资金面 (满分20)")
    macro_industry: float = Field(ge=0, le=20, description="宏观/产业 (满分20)")
    fundamental: float = Field(ge=0, le=15, description="基本面 (满分15)")
    sentiment: float = Field(ge=0, le=10, description="情绪/估值 (满分10)")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total(self) -> float:
        return round(
            self.technical + self.capital_flow + self.macro_industry
            + self.fundamental + self.sentiment,
            2,
        )


class StockScore(BaseModel):
    """JSON contract: {rank, name, code, scores:{...}}"""

    rank: int
    name: str
    code: str = ""
    scores: DimensionScore

    @computed_field  # type: ignore[prop-decorator]
    @property
    def qualified(self) -> bool:
        """总分 > 60 才可纳入当月建仓。"""
        return self.scores.total > 60


class ScorerResult(BaseModel):
    """M2 output — matches {rankings, top3} JSON schema."""

    rankings: list[StockScore] = Field(default_factory=list)
    top3: list[str] = Field(default_factory=list, description="前三名股票名称列表")
    date: str = ""
    raw_response: str = ""


# ---------------------------------------------------------------------------
# M3 — 交易策略生成
# ---------------------------------------------------------------------------


class PositionTier(BaseModel):
    """单档建仓配置 — JSON contract: {tier, trigger, pct, price, shares, amount}"""

    tier: int = Field(description="建仓档位 1~4")
    trigger: str = Field(default="", description="触发条件")
    pct: float = Field(description="仓位占比 (%)")
    price: float = Field(default=0.0, description="参考买入价")
    shares: int = Field(default=0, description="股数（按板块最低申报取整）")
    amount: float = Field(default=0.0, description="金额（元）")


class StrategyResult(BaseModel):
    """M3 output — matches {mode, signal, positions, stopLoss, takeProfits, matrix}"""

    ticker: str
    mode: str = Field(default="", description="A/B/C/D/E 之一")
    signal: str = Field(default="", description="🟢可建仓 / 🟡等条件 / 🔴空仓等待")
    positions: list[PositionTier] = Field(default_factory=list)
    stop_loss: float = Field(default=0.0, description="硬止损价格")
    take_profits: list[dict] = Field(
        default_factory=list,
        description="三阶止盈配置列表，每项含 level/trigger/action",
    )
    matrix: list[dict] = Field(
        default_factory=list,
        description="波段收益矩阵，每项含 scenario/price/value/pnl/pnl_pct",
    )
    date: str = ""
    raw_response: str = ""


# ---------------------------------------------------------------------------
# M4 — 策略时钟
# ---------------------------------------------------------------------------


class ClockTask(BaseModel):
    """JSON contract: {time, action, priority}"""

    time: str
    action: str
    priority: str = Field(default="normal", description="high / normal / low")


class ClockResult(BaseModel):
    """M4 output — matches {timeSlot, tasks, alerts, nextConsultation}"""

    time_slot: str = Field(default="", description="当前时段: 盘前/盘中/午间/盘后/休市")
    tasks: list[ClockTask] = Field(default_factory=list)
    alerts: list[str] = Field(default_factory=list, description="风险预警与禁止操作提醒")
    next_consultation: str = Field(default="", description="下次建议咨询时间")
    date: str = ""
    raw_response: str = ""


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------


class PipelineResult(BaseModel):
    screener: ScreenerResult | None = None
    scorer: ScorerResult | None = None
    strategy: StrategyResult | None = None
    clock: ClockResult | None = None


class SessionRecord(BaseModel):
    id: str
    created_at: str
    skill: str
    input_summary: str
    raw_response: str
