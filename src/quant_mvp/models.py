from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, computed_field


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class Exchange(StrEnum):
    binance = "binance"
    okx = "okx"
    bybit = "bybit"


class MarketType(StrEnum):
    spot = "spot"
    futures = "futures"


class DatasetType(StrEnum):
    ohlcv = "ohlcv"
    funding = "funding"
    open_interest = "open_interest"
    liquidations = "liquidations"
    long_short_ratio = "long_short_ratio"


class GapStatus(StrEnum):
    complete = "complete"
    partial = "partial"
    unknown = "unknown"


class TaskStatus(StrEnum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"


class ModelProfile(BaseModel):
    provider: str = Field(default="template", examples=["template", "openai", "anthropic"])
    model: str = Field(default="offline-template", examples=["gpt-4.1", "deepseek-chat"])
    max_context_tokens: int = 16000
    input_price_per_1m: float = 0.0
    output_price_per_1m: float = 0.0
    use_cases: list[str] = Field(default_factory=lambda: ["strategy_generation"])
    temperature: float = Field(default=0.2, ge=0, le=2)


class RiskPolicy(BaseModel):
    max_drawdown_pct: float = Field(default=20.0, ge=0.0, le=100.0)
    max_position_pct: float = Field(default=20.0, ge=0.0, le=100.0)
    max_leverage: float = Field(default=1.0, ge=1.0, le=20.0)
    daily_loss_limit_pct: float = Field(default=5.0, ge=0.0, le=100.0)
    min_trades: int = Field(default=10, ge=0)
    min_sharpe: float = Field(default=0.0)


class StrategySpec(BaseModel):
    name: str | None = None
    exchange: Exchange = Exchange.binance
    market_type: MarketType = MarketType.futures
    symbol: str = "BTC/USDT:USDT"
    timeframe: str = "5m"
    objective: str = "趋势跟随，控制回撤，避免过度交易"
    indicators: list[str] = Field(default_factory=lambda: ["EMA", "RSI", "ATR", "volume"])
    risk_policy: RiskPolicy = Field(default_factory=RiskPolicy)
    parameter_space: dict[str, Any] = Field(default_factory=dict)
    prompt_context: str = ""


class StrategyValidationResult(BaseModel):
    passed: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class QuantDingerParameter(BaseModel):
    name: str
    kind: str = "float"
    default: Any | None = None
    min_value: Any | None = None
    max_value: Any | None = None
    description: str = ""
    raw: str = ""


class QuantDingerRiskHint(BaseModel):
    name: str
    value: Any | None = None
    raw: str = ""


class QuantDingerCompatibilityReport(BaseModel):
    passed: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    signal_columns: list[str] = Field(default_factory=list)
    output_keys: list[str] = Field(default_factory=list)
    parameters: list[QuantDingerParameter] = Field(default_factory=list)
    risk_hints: list[QuantDingerRiskHint] = Field(default_factory=list)
    quality_score: float = Field(default=0.0, ge=0.0, le=100.0)


class StrategyArtifact(BaseModel):
    id: str = Field(default_factory=lambda: new_id("strat"))
    name: str
    filename: str
    code: str
    spec: StrategySpec
    model_profile: ModelProfile
    validation: StrategyValidationResult
    created_at: datetime = Field(default_factory=now_utc)


class MarketDataset(BaseModel):
    id: str = Field(default_factory=lambda: new_id("data"))
    exchange: Exchange
    market_type: MarketType = MarketType.futures
    symbol: str
    timeframe: str
    dataset_types: list[DatasetType] = Field(default_factory=lambda: [DatasetType.ohlcv])
    start: datetime
    end: datetime
    row_count: int
    gap_status: GapStatus = GapStatus.unknown
    storage_path: str
    source: str = "sample"
    created_at: datetime = Field(default_factory=now_utc)


class BacktestReport(BaseModel):
    id: str = Field(default_factory=lambda: new_id("bt"))
    strategy_id: str
    strategy_name: str
    dataset_id: str
    exchange: Exchange
    symbol: str
    timeframe: str
    total_return_pct: float
    max_drawdown_pct: float
    sharpe: float
    sortino: float
    win_rate_pct: float
    trade_count: int
    fee_pct: float = 0.1
    slippage_pct: float = 0.03
    funding_impact_pct: float = 0.0
    passed: bool
    reasons: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=now_utc)

    @computed_field
    @property
    def score(self) -> float:
        return round(
            self.total_return_pct
            - self.max_drawdown_pct * 0.6
            + self.sharpe * 8
            + min(self.trade_count, 200) * 0.02,
            4,
        )


class SimulationRun(BaseModel):
    id: str = Field(default_factory=lambda: new_id("sim"))
    strategy_id: str
    strategy_name: str
    exchange: Exchange
    symbol: str
    mode: Literal["dry_run"] = "dry_run"
    stake_amount: float = Field(default=1000.0, gt=0)
    status: TaskStatus = TaskStatus.running
    started_at: datetime = Field(default_factory=now_utc)
    last_snapshot: dict[str, Any] = Field(default_factory=dict)


class DataIngestRequest(BaseModel):
    exchange: Exchange = Exchange.binance
    market_type: MarketType = MarketType.futures
    symbol: str = "BTC/USDT:USDT"
    timeframe: str = "5m"
    dataset_types: list[DatasetType] = Field(
        default_factory=lambda: [
            DatasetType.ohlcv,
            DatasetType.funding,
            DatasetType.open_interest,
            DatasetType.long_short_ratio,
        ]
    )
    start: datetime | None = None
    end: datetime | None = None
    source: Literal["sample", "ccxt"] = "sample"
    limit: int = Field(default=500, ge=50, le=5000)


class GenerateStrategyRequest(BaseModel):
    model_profile: ModelProfile = Field(default_factory=ModelProfile)
    strategy_spec: StrategySpec = Field(default_factory=StrategySpec)
    save: bool = True


class QuantDingerAnalysisRequest(BaseModel):
    code: str


class QuantDingerImportRequest(BaseModel):
    code: str
    name: str | None = None
    strategy_spec: StrategySpec = Field(default_factory=StrategySpec)
    model_profile: ModelProfile = Field(
        default_factory=lambda: ModelProfile(
            provider="quantdinger",
            model="signal-script-adapter",
            use_cases=["script_import", "strategy_generation"],
        )
    )
    save: bool = True


class QuantDingerImportResult(BaseModel):
    compatibility: QuantDingerCompatibilityReport
    artifact: StrategyArtifact | None = None


class BacktestRequest(BaseModel):
    strategy_id: str | None = None
    strategy_code: str | None = None
    strategy_name: str | None = None
    dataset_id: str | None = None
    dataset: DataIngestRequest | None = None
    risk_policy: RiskPolicy = Field(default_factory=RiskPolicy)


class ExperimentRequest(BaseModel):
    model_profile: ModelProfile = Field(default_factory=ModelProfile)
    strategy_spec: StrategySpec = Field(default_factory=StrategySpec)
    candidates: int = Field(default=3, ge=1, le=10)
    auto_simulate: bool = True


class ExperimentResult(BaseModel):
    id: str = Field(default_factory=lambda: new_id("exp"))
    status: TaskStatus = TaskStatus.completed
    strategy_ids: list[str]
    backtest_report_ids: list[str]
    promoted_strategy_ids: list[str]
    created_at: datetime = Field(default_factory=now_utc)


class SimulationStartRequest(BaseModel):
    strategy_id: str
    strategy_name: str | None = None
    backtest_report_id: str | None = None
    exchange: Exchange = Exchange.binance
    symbol: str = "BTC/USDT:USDT"
    stake_amount: float = Field(default=1000.0, gt=0)
    risk_policy: RiskPolicy = Field(default_factory=RiskPolicy)
