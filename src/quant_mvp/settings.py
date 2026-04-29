from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Crypto Quant MVP"
    app_env: str = "local"
    database_url: str = "sqlite:///./data/state/app.db"
    redis_url: str = "redis://localhost:6379/0"
    market_data_dir: Path = Path("./data/market")
    strategy_dir: Path = Path("./freqtrade/user_data/strategies")
    freqtrade_config: Path = Path("./freqtrade/user_data/config.dryrun.json")
    enable_live_llm: bool = False
    run_real_freqtrade: bool = False
    default_exchange: str = "binance"
    default_timeframe: str = "5m"
    allowed_exchanges: tuple[str, ...] = Field(default=("binance", "okx", "bybit"))

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    def ensure_dirs(self) -> None:
        self.market_data_dir.mkdir(parents=True, exist_ok=True)
        self.strategy_dir.mkdir(parents=True, exist_ok=True)
        if self.database_url.startswith("sqlite:///"):
            db_path = Path(self.database_url.replace("sqlite:///", "", 1))
            db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings

