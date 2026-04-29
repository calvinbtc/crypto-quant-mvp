from pathlib import Path

import pytest

from quant_mvp.models import (
    BacktestRequest,
    DataIngestRequest,
    ExperimentRequest,
    GenerateStrategyRequest,
    ModelProfile,
    SimulationStartRequest,
    StrategySpec,
)
from quant_mvp.services.container import create_services
from quant_mvp.settings import Settings


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'state' / 'app.db'}",
        market_data_dir=tmp_path / "market",
        strategy_dir=tmp_path / "strategies",
        freqtrade_config=tmp_path / "config.json",
        enable_live_llm=False,
        run_real_freqtrade=False,
    )


@pytest.mark.asyncio
async def test_generation_backtest_and_simulation_loop(settings: Settings):
    services = create_services(settings)
    artifact = await services.strategy_generator.generate(
        GenerateStrategyRequest(
            model_profile=ModelProfile(),
            strategy_spec=StrategySpec(name="Smoke Trend"),
            save=True,
        )
    )
    assert artifact.validation.passed
    assert (settings.strategy_dir / artifact.filename).exists()

    dataset = services.data_ingest.ingest(DataIngestRequest(limit=120))
    assert dataset.row_count == 120
    assert dataset.gap_status == "complete"

    report = services.backtester.run(
        BacktestRequest(
            strategy_id=artifact.id,
            dataset_id=dataset.id,
            risk_policy=artifact.spec.risk_policy,
        )
    )
    assert report.trade_count > 0
    assert services.storage.get("backtest", report.id)

    if report.passed:
        simulation = services.simulations.start(
            SimulationStartRequest(
                strategy_id=artifact.id,
                backtest_report_id=report.id,
            )
        )
        assert simulation.mode == "dry_run"


@pytest.mark.asyncio
async def test_experiment_creates_rankable_reports(settings: Settings):
    services = create_services(settings)
    result = await services.experiments.run(
        ExperimentRequest(
            model_profile=ModelProfile(),
            strategy_spec=StrategySpec(name="Experiment Trend"),
            candidates=2,
            auto_simulate=False,
        )
    )
    assert len(result.strategy_ids) == 2
    assert len(result.backtest_report_ids) == 2
    reports = services.storage.list("backtest")
    assert len(reports) == 2

