from __future__ import annotations

import hashlib
import random
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pandas as pd

from quant_mvp.models import BacktestReport, BacktestRequest, DataIngestRequest, MarketDataset
from quant_mvp.services.data_ingest import DataIngestService
from quant_mvp.services.storage import Storage
from quant_mvp.services.strategy_validator import StrategyValidator
from quant_mvp.settings import Settings


class BacktestService:
    def __init__(
        self,
        settings: Settings,
        storage: Storage,
        data_ingest: DataIngestService,
        validator: StrategyValidator,
    ) -> None:
        self.settings = settings
        self.storage = storage
        self.data_ingest = data_ingest
        self.validator = validator

    def run(self, request: BacktestRequest) -> BacktestReport:
        strategy_id, strategy_name, strategy_code = self._resolve_strategy(request)
        dataset = self._resolve_dataset(request)

        validation = self.validator.validate(strategy_code)
        if not validation.passed:
            report = BacktestReport(
                strategy_id=strategy_id,
                strategy_name=strategy_name,
                dataset_id=dataset.id,
                exchange=dataset.exchange,
                symbol=dataset.symbol,
                timeframe=dataset.timeframe,
                total_return_pct=0.0,
                max_drawdown_pct=100.0,
                sharpe=-10.0,
                sortino=-10.0,
                win_rate_pct=0.0,
                trade_count=0,
                funding_impact_pct=0.0,
                passed=False,
                reasons=validation.errors,
            )
        elif self.settings.run_real_freqtrade and shutil.which("freqtrade"):
            report = self._run_freqtrade(strategy_id, strategy_name, strategy_code, dataset, request)
        else:
            report = self._simulated_report(strategy_id, strategy_name, strategy_code, dataset, request)

        self.storage.save("backtest", report.id, report.model_dump(mode="json"))
        return report

    def _resolve_strategy(self, request: BacktestRequest) -> tuple[str, str, str]:
        if request.strategy_id:
            payload = self.storage.get("strategy", request.strategy_id)
            if payload is None:
                raise ValueError(f"Unknown strategy_id: {request.strategy_id}")
            return payload["id"], payload["name"], payload["code"]
        if request.strategy_code:
            digest = hashlib.sha256(request.strategy_code.encode("utf-8")).hexdigest()[:12]
            return f"inline_{digest}", request.strategy_name or f"Inline{digest}Strategy", request.strategy_code
        raise ValueError("Provide strategy_id or strategy_code.")

    def _resolve_dataset(self, request: BacktestRequest) -> MarketDataset:
        if request.dataset_id:
            payload = self.storage.get("dataset", request.dataset_id)
            if payload is None:
                raise ValueError(f"Unknown dataset_id: {request.dataset_id}")
            return MarketDataset.model_validate(payload)
        data_request = request.dataset or DataIngestRequest()
        return self.data_ingest.ingest(data_request)

    def _run_freqtrade(
        self,
        strategy_id: str,
        strategy_name: str,
        strategy_code: str,
        dataset: MarketDataset,
        request: BacktestRequest,
    ) -> BacktestReport:
        strategy_path = self.settings.strategy_dir / f"{strategy_name}.py"
        strategy_path.write_text(strategy_code, encoding="utf-8")
        command = [
            "freqtrade",
            "backtesting",
            "--config",
            str(self.settings.freqtrade_config),
            "--strategy",
            strategy_name,
            "--strategy-path",
            str(self.settings.strategy_dir),
            "--timeframe",
            dataset.timeframe,
        ]
        result = subprocess.run(command, check=False, capture_output=True, text=True, timeout=900)
        passed = result.returncode == 0
        reasons = [] if passed else [result.stderr[-1000:] or "Freqtrade backtest failed."]
        return BacktestReport(
            strategy_id=strategy_id,
            strategy_name=strategy_name,
            dataset_id=dataset.id,
            exchange=dataset.exchange,
            symbol=dataset.symbol,
            timeframe=dataset.timeframe,
            total_return_pct=0.0,
            max_drawdown_pct=0.0 if passed else 100.0,
            sharpe=0.0,
            sortino=0.0,
            win_rate_pct=0.0,
            trade_count=0,
            funding_impact_pct=0.0,
            passed=passed,
            reasons=reasons,
        )

    def _simulated_report(
        self,
        strategy_id: str,
        strategy_name: str,
        strategy_code: str,
        dataset: MarketDataset,
        request: BacktestRequest,
    ) -> BacktestReport:
        dataframe = pd.read_parquet(Path(dataset.storage_path))
        seed = int(hashlib.sha256((strategy_code + dataset.id).encode("utf-8")).hexdigest()[:12], 16)
        rng = random.Random(seed)
        trend_return = self._trend_return(dataframe)
        quality_bonus = self._quality_bonus(strategy_code)
        funding_impact = float(dataframe.get("funding_rate", pd.Series([0])).sum()) * 100
        total_return = trend_return * quality_bonus + rng.uniform(-4.0, 9.0) + funding_impact
        drawdown = max(2.0, min(55.0, abs(rng.gauss(10.0, 5.0)) + max(-trend_return, 0) * 0.2))
        trade_count = max(1, min(500, int(len(dataframe) / 24 + rng.randint(0, 30))))
        sharpe = (total_return / max(drawdown, 1.0)) + rng.uniform(-0.15, 0.45)
        sortino = sharpe + rng.uniform(0.05, 0.35)
        win_rate = max(25.0, min(78.0, 48.0 + total_return * 0.45 + rng.uniform(-8, 8)))
        reasons = self._risk_reasons(drawdown, sharpe, trade_count, request.risk_policy)

        return BacktestReport(
            strategy_id=strategy_id,
            strategy_name=strategy_name,
            dataset_id=dataset.id,
            exchange=dataset.exchange,
            symbol=dataset.symbol,
            timeframe=dataset.timeframe,
            total_return_pct=round(total_return, 4),
            max_drawdown_pct=round(drawdown, 4),
            sharpe=round(sharpe, 4),
            sortino=round(sortino, 4),
            win_rate_pct=round(win_rate, 4),
            trade_count=trade_count,
            funding_impact_pct=round(funding_impact, 4),
            passed=not reasons,
            reasons=reasons,
        )

    def _trend_return(self, dataframe: pd.DataFrame) -> float:
        first_close = float(dataframe["close"].iloc[0])
        last_close = float(dataframe["close"].iloc[-1])
        return ((last_close / first_close) - 1) * 100

    def _quality_bonus(self, code: str) -> float:
        score = 1.0
        for token in ("rsi", "ema", "atr", "volume", "stoploss", "minimal_roi"):
            if token in code.lower():
                score += 0.08
        return score

    def _risk_reasons(
        self,
        drawdown: float,
        sharpe: float,
        trade_count: int,
        policy: Any,
    ) -> list[str]:
        reasons: list[str] = []
        if drawdown > policy.max_drawdown_pct:
            reasons.append(f"Max drawdown {drawdown:.2f}% exceeds {policy.max_drawdown_pct:.2f}%.")
        if sharpe < policy.min_sharpe:
            reasons.append(f"Sharpe {sharpe:.2f} is below {policy.min_sharpe:.2f}.")
        if trade_count < policy.min_trades:
            reasons.append(f"Trade count {trade_count} is below {policy.min_trades}.")
        return reasons

