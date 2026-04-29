from __future__ import annotations

from fastapi import APIRouter, HTTPException

from quant_mvp.models import (
    BacktestRequest,
    DataIngestRequest,
    ExperimentRequest,
    GenerateStrategyRequest,
    QuantDingerAnalysisRequest,
    QuantDingerImportRequest,
    SimulationStartRequest,
)
from quant_mvp.services.container import AppServices


def create_api_router(services: AppServices) -> APIRouter:
    router = APIRouter()

    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @router.post("/strategies/generate")
    async def generate_strategy(request: GenerateStrategyRequest):
        try:
            return await services.strategy_generator.generate(request)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/strategies")
    def list_strategies():
        return services.storage.list("strategy", limit=100)

    @router.post("/strategies/quantdinger/analyze")
    def analyze_quantdinger_script(request: QuantDingerAnalysisRequest):
        try:
            return services.quantdinger_adapter.analyze(request)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/strategies/quantdinger/import")
    def import_quantdinger_script(request: QuantDingerImportRequest):
        try:
            return services.quantdinger_adapter.import_script(request)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/data/ingest")
    def ingest_data(request: DataIngestRequest):
        try:
            return services.data_ingest.ingest(request)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/data/datasets")
    def list_datasets():
        return services.storage.list("dataset", limit=100)

    @router.post("/backtests/run")
    def run_backtest(request: BacktestRequest):
        try:
            return services.backtester.run(request)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/backtests")
    def list_backtests():
        return services.storage.list("backtest", limit=100)

    @router.post("/experiments/run")
    async def run_experiment(request: ExperimentRequest):
        try:
            return await services.experiments.run(request)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/simulations/start")
    def start_simulation(request: SimulationStartRequest):
        try:
            return services.simulations.start(request)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/simulations")
    def list_simulations():
        return services.storage.list("simulation", limit=100)

    @router.get("/leaderboard")
    def leaderboard():
        reports = services.storage.list("backtest", limit=250)
        reports.sort(
            key=lambda item: (
                item.get("passed", False),
                item.get("score", -999),
                -item.get("max_drawdown_pct", 100),
                item.get("trade_count", 0),
            ),
            reverse=True,
        )
        return reports[:50]

    return router
