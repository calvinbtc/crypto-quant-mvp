from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from quant_mvp.main import create_app
from quant_mvp.models import QuantDingerAnalysisRequest, QuantDingerImportRequest, StrategySpec
from quant_mvp.services.container import create_services
from quant_mvp.settings import Settings


QUANTDINGER_SCRIPT = """
# @param short_window int 5 2 20 短均线
# @param long_window int 20 10 100 长均线
# @risk max_drawdown 0.15
df["short_ma"] = df["close"].rolling(short_window).mean()
df["long_ma"] = df["close"].rolling(long_window).mean()
df["cross"] = df["short_ma"] > df["long_ma"]
df["cross_prev"] = df["cross"].shift(1).fillna(False)
df["buy"] = df["cross"] & ~df["cross_prev"]
df["sell"] = ~df["cross"] & df["cross_prev"]
output = {
    "name": "均线交叉",
    "plots": {"short_ma": {"color": "blue"}, "long_ma": {"color": "orange"}},
    "signals": {"buy": "buy", "sell": "sell"},
}
"""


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


def test_quantdinger_script_can_be_imported_as_freqtrade_strategy(settings: Settings):
    services = create_services(settings)

    result = services.quantdinger_adapter.import_script(
        QuantDingerImportRequest(
            name="QuantDinger MA",
            code=QUANTDINGER_SCRIPT,
            strategy_spec=StrategySpec(name="QuantDinger MA"),
            save=True,
        )
    )

    assert result.compatibility.passed, result.compatibility.errors
    assert result.artifact is not None
    assert result.artifact.validation.passed
    assert "short_window = 5" in result.artifact.code
    assert "populate_entry_trend" in result.artifact.code
    assert (settings.strategy_dir / result.artifact.filename).exists()
    assert services.storage.get("strategy", result.artifact.id)


def test_quantdinger_adapter_blocks_future_shift(settings: Settings):
    services = create_services(settings)
    report = services.quantdinger_adapter.analyze(
        QuantDingerAnalysisRequest(
            code="""
df["buy"] = df["close"].shift(-1) > df["close"]
df["sell"] = df["close"].shift(1) < df["close"]
"""
        )
    )

    assert not report.passed
    assert any("负向 shift" in error for error in report.errors)


def test_quantdinger_import_api(settings: Settings):
    app = create_app(settings)
    client = TestClient(app)

    response = client.post(
        "/strategies/quantdinger/import",
        json={"name": "Api QuantDinger", "code": QUANTDINGER_SCRIPT, "save": True},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["compatibility"]["passed"]
    assert payload["artifact"]["validation"]["passed"]
