from pathlib import Path

from fastapi.testclient import TestClient

from quant_mvp.main import create_app
from quant_mvp.settings import Settings


def test_api_end_to_end(tmp_path: Path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'state' / 'app.db'}",
        market_data_dir=tmp_path / "market",
        strategy_dir=tmp_path / "strategies",
        freqtrade_config=tmp_path / "config.json",
        enable_live_llm=False,
        run_real_freqtrade=False,
    )
    app = create_app(settings)
    client = TestClient(app)

    generated = client.post(
        "/strategies/generate",
        json={
            "model_profile": {"provider": "template", "model": "offline-template"},
            "strategy_spec": {"name": "Api Trend"},
            "save": True,
        },
    )
    assert generated.status_code == 200
    strategy = generated.json()
    assert strategy["validation"]["passed"]

    dataset = client.post("/data/ingest", json={"limit": 100})
    assert dataset.status_code == 200

    backtest = client.post(
        "/backtests/run",
        json={"strategy_id": strategy["id"], "dataset_id": dataset.json()["id"]},
    )
    assert backtest.status_code == 200

    leaderboard = client.get("/leaderboard")
    assert leaderboard.status_code == 200
    assert len(leaderboard.json()) == 1

