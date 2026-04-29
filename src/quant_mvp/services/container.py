from __future__ import annotations

from dataclasses import dataclass

from quant_mvp.services.backtester import BacktestService
from quant_mvp.services.data_ingest import DataIngestService
from quant_mvp.services.experiments import ExperimentService
from quant_mvp.services.quantdinger_adapter import QuantDingerAdapter
from quant_mvp.services.simulations import SimulationService
from quant_mvp.services.storage import Storage
from quant_mvp.services.strategy_generator import StrategyGenerator
from quant_mvp.services.strategy_validator import StrategyValidator
from quant_mvp.settings import Settings


@dataclass(slots=True)
class AppServices:
    storage: Storage
    validator: StrategyValidator
    data_ingest: DataIngestService
    strategy_generator: StrategyGenerator
    quantdinger_adapter: QuantDingerAdapter
    backtester: BacktestService
    simulations: SimulationService
    experiments: ExperimentService


def create_services(settings: Settings) -> AppServices:
    settings.ensure_dirs()
    storage = Storage(settings)
    validator = StrategyValidator()
    data_ingest = DataIngestService(settings, storage)
    strategy_generator = StrategyGenerator(settings, storage, validator)
    quantdinger_adapter = QuantDingerAdapter(settings, storage, validator)
    backtester = BacktestService(settings, storage, data_ingest, validator)
    simulations = SimulationService(storage)
    experiments = ExperimentService(storage, strategy_generator, backtester, simulations)
    return AppServices(
        storage=storage,
        validator=validator,
        data_ingest=data_ingest,
        strategy_generator=strategy_generator,
        quantdinger_adapter=quantdinger_adapter,
        backtester=backtester,
        simulations=simulations,
        experiments=experiments,
    )
