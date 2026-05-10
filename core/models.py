from __future__ import annotations

from pydantic import BaseModel, Field, computed_field


class StockCandidate(BaseModel):
    name: str
    code: str
    sector: str
    gain_10d: float = Field(description="近10日涨幅 (%)")
    pullback_line: str = Field(default="", description="回踩均线, e.g. MA5")
    volume_ratio: float = Field(default=0.0, description="缩量比 (当日量/前3日均量)")
    key_thesis: str = Field(default="", description="核心看点")


class ScreenerResult(BaseModel):
    date: str = ""
    main_sectors: list[str] = Field(default_factory=list, description="3个主线板块")
    candidates: list[StockCandidate] = Field(default_factory=list)
    raw_response: str


class DimensionScore(BaseModel):
    technical: float = Field(ge=0, le=35, description="技术面得分 (满分35)")
    capital_flow: float = Field(ge=0, le=20, description="资金面得分 (满分20)")
    macro_industry: float = Field(ge=0, le=20, description="宏观/产业得分 (满分20)")
    fundamental: float = Field(ge=0, le=15, description="基本面得分 (满分15)")
    sentiment: float = Field(ge=0, le=10, description="情绪/估值得分 (满分10)")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total(self) -> float:
        return round(
            self.technical + self.capital_flow + self.macro_industry
            + self.fundamental + self.sentiment,
            2,
        )


class StockScore(BaseModel):
    name: str
    code: str = ""
    rank: int
    scores: DimensionScore

    @computed_field  # type: ignore[prop-decorator]
    @property
    def qualified(self) -> bool:
        """总分 > 60 才可纳入当月建仓。"""
        return self.scores.total > 60


class ScorerResult(BaseModel):
    date: str = ""
    rankings: list[StockScore] = Field(default_factory=list)
    top_picks: list[str] = Field(default_factory=list, description="首选股票代码列表")
    raw_response: str


class StrategyResult(BaseModel):
    date: str = ""
    ticker: str
    mode: str = Field(default="", description="A/B/C/D/E 五种加仓模式之一")
    signal: str = Field(default="", description="🟢可建仓 / 🟡等条件 / 🔴空仓等待")
    raw_response: str


class ClockResult(BaseModel):
    date: str = ""
    schedule: list[dict] = Field(default_factory=list)
    raw_response: str


class SessionRecord(BaseModel):
    id: str
    created_at: str
    skill: str
    input_summary: str
    raw_response: str


class PipelineResult(BaseModel):
    screener: ScreenerResult | None = None
    scorer: ScorerResult | None = None
    strategy: StrategyResult | None = None
    clock: ClockResult | None = None
