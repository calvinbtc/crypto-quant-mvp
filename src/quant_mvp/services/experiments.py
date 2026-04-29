from __future__ import annotations

from quant_mvp.models import (
    BacktestRequest,
    ExperimentRequest,
    ExperimentResult,
    GenerateStrategyRequest,
    SimulationStartRequest,
    StrategySpec,
)
from quant_mvp.services.backtester import BacktestService
from quant_mvp.services.simulations import SimulationService
from quant_mvp.services.storage import Storage
from quant_mvp.services.strategy_generator import StrategyGenerator


class ExperimentService:
    def __init__(
        self,
        storage: Storage,
        generator: StrategyGenerator,
        backtester: BacktestService,
        simulations: SimulationService,
    ) -> None:
        self.storage = storage
        self.generator = generator
        self.backtester = backtester
        self.simulations = simulations

    async def run(self, request: ExperimentRequest) -> ExperimentResult:
        strategy_ids: list[str] = []
        report_ids: list[str] = []
        promoted: list[str] = []

        for index in range(request.candidates):
            spec = self._variant_spec(request.strategy_spec, index)
            artifact = await self.generator.generate(
                GenerateStrategyRequest(
                    model_profile=request.model_profile,
                    strategy_spec=spec,
                    save=True,
                )
            )
            strategy_ids.append(artifact.id)
            report = self.backtester.run(
                BacktestRequest(
                    strategy_id=artifact.id,
                    dataset=None,
                    risk_policy=spec.risk_policy,
                )
            )
            report_ids.append(report.id)
            if report.passed and artifact.validation.passed:
                promoted.append(artifact.id)
                if request.auto_simulate:
                    self.simulations.start(
                        SimulationStartRequest(
                            strategy_id=artifact.id,
                            strategy_name=artifact.name,
                            backtest_report_id=report.id,
                            exchange=spec.exchange,
                            symbol=spec.symbol,
                            risk_policy=spec.risk_policy,
                        )
                    )

        result = ExperimentResult(
            strategy_ids=strategy_ids,
            backtest_report_ids=report_ids,
            promoted_strategy_ids=promoted,
        )
        self.storage.save("experiment", result.id, result.model_dump(mode="json"))
        return result

    def _variant_spec(self, spec: StrategySpec, index: int) -> StrategySpec:
        data = spec.model_dump()
        data["name"] = f"{spec.name or 'Auto'} Candidate {index + 1}"
        data["objective"] = (
            f"{spec.objective}; candidate={index + 1}; "
            "prefer robust, low turnover signals with explicit exits"
        )
        data["parameter_space"] = {
            **spec.parameter_space,
            "candidate_index": index + 1,
            "ema_fast": [8, 12, 21][index % 3],
            "ema_slow": [34, 48, 89][index % 3],
        }
        return StrategySpec.model_validate(data)

