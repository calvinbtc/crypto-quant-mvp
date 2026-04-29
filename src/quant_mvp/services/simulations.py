from __future__ import annotations

from quant_mvp.models import SimulationRun, SimulationStartRequest, TaskStatus
from quant_mvp.services.storage import Storage


class SimulationService:
    def __init__(self, storage: Storage) -> None:
        self.storage = storage

    def start(self, request: SimulationStartRequest) -> SimulationRun:
        strategy_payload = self.storage.get("strategy", request.strategy_id)
        if strategy_payload is None:
            raise ValueError(f"Unknown strategy_id: {request.strategy_id}")

        if request.backtest_report_id:
            report = self.storage.get("backtest", request.backtest_report_id)
            if report is None:
                raise ValueError(f"Unknown backtest_report_id: {request.backtest_report_id}")
            if not report["passed"]:
                raise ValueError("Backtest report did not pass the configured risk policy.")

        simulation = SimulationRun(
            strategy_id=request.strategy_id,
            strategy_name=request.strategy_name or strategy_payload["name"],
            exchange=request.exchange,
            symbol=request.symbol,
            stake_amount=request.stake_amount,
            status=TaskStatus.running,
            last_snapshot={
                "real_orders_enabled": False,
                "message": "dry_run only; live trading is intentionally disabled in v1",
            },
        )
        self.storage.save("simulation", simulation.id, simulation.model_dump(mode="json"))
        return simulation

