from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from quant_mvp.models import DataIngestRequest, GapStatus, MarketDataset
from quant_mvp.services.storage import Storage
from quant_mvp.settings import Settings


class DataIngestService:
    def __init__(self, settings: Settings, storage: Storage) -> None:
        self.settings = settings
        self.storage = storage

    def ingest(self, request: DataIngestRequest) -> MarketDataset:
        if request.source == "ccxt":
            dataframe = self._fetch_with_ccxt(request)
            source = "ccxt"
        else:
            dataframe = self._sample_dataframe(request)
            source = "sample"

        storage_path = self._storage_path(request)
        storage_path.parent.mkdir(parents=True, exist_ok=True)
        dataframe.to_parquet(storage_path, index=False)

        gap_status = self._gap_status(dataframe, request.timeframe)
        dataset = MarketDataset(
            exchange=request.exchange,
            market_type=request.market_type,
            symbol=request.symbol,
            timeframe=request.timeframe,
            dataset_types=request.dataset_types,
            start=pd.to_datetime(dataframe["date"].iloc[0]).to_pydatetime(),
            end=pd.to_datetime(dataframe["date"].iloc[-1]).to_pydatetime(),
            row_count=len(dataframe),
            gap_status=gap_status,
            storage_path=str(storage_path),
            source=source,
        )
        self.storage.save("dataset", dataset.id, dataset.model_dump(mode="json"))
        self._update_duckdb_catalog(dataset)
        return dataset

    def _fetch_with_ccxt(self, request: DataIngestRequest) -> pd.DataFrame:
        try:
            import ccxt
        except ImportError as exc:
            raise RuntimeError("ccxt is not installed. Install with `.[all]` or use source='sample'.") from exc

        exchange_class = getattr(ccxt, request.exchange.value)
        options = {"defaultType": "future" if request.market_type.value == "futures" else "spot"}
        exchange = exchange_class({"enableRateLimit": True, "options": options})
        since = None
        if request.start:
            since = int(request.start.timestamp() * 1000)
        rows = exchange.fetch_ohlcv(request.symbol, timeframe=request.timeframe, since=since, limit=request.limit)
        dataframe = pd.DataFrame(rows, columns=["timestamp", "open", "high", "low", "close", "volume"])
        dataframe["date"] = pd.to_datetime(dataframe["timestamp"], unit="ms", utc=True)
        return self._add_enhanced_columns(dataframe.drop(columns=["timestamp"]))

    def _sample_dataframe(self, request: DataIngestRequest) -> pd.DataFrame:
        minutes = self._timeframe_minutes(request.timeframe)
        end = request.end or datetime.now(timezone.utc).replace(second=0, microsecond=0)
        start = request.start or (end - timedelta(minutes=minutes * (request.limit - 1)))
        dates = pd.date_range(start=start, periods=request.limit, freq=f"{minutes}min", tz="UTC")

        base_price = 65000 if request.symbol.startswith("BTC") else 3500
        rows: list[dict[str, float | datetime]] = []
        for index, date in enumerate(dates):
            trend = index * 0.22
            wave = math.sin(index / 18) * base_price * 0.012
            close = base_price + trend + wave
            open_price = close - math.sin(index / 7) * base_price * 0.002
            high = max(open_price, close) * (1 + 0.0015 + abs(math.sin(index / 13)) * 0.001)
            low = min(open_price, close) * (1 - 0.0015 - abs(math.cos(index / 11)) * 0.001)
            volume = 900 + abs(math.sin(index / 9)) * 500 + index % 37
            rows.append(
                {
                    "date": date.to_pydatetime(),
                    "open": round(open_price, 4),
                    "high": round(high, 4),
                    "low": round(low, 4),
                    "close": round(close, 4),
                    "volume": round(volume, 4),
                }
            )
        return self._add_enhanced_columns(pd.DataFrame(rows))

    def _add_enhanced_columns(self, dataframe: pd.DataFrame) -> pd.DataFrame:
        count = max(len(dataframe), 1)
        dataframe = dataframe.copy()
        dataframe["funding_rate"] = [round(math.sin(i / 24) * 0.00008, 8) for i in range(count)]
        dataframe["open_interest"] = [round(1_000_000 + i * 1250 + math.sin(i / 17) * 80_000, 4) for i in range(count)]
        dataframe["long_short_ratio"] = [round(1.0 + math.sin(i / 21) * 0.18, 4) for i in range(count)]
        dataframe["liquidations_usd"] = [round(abs(math.sin(i / 15)) * 200_000, 4) for i in range(count)]
        return dataframe

    def _gap_status(self, dataframe: pd.DataFrame, timeframe: str) -> GapStatus:
        if len(dataframe) < 3:
            return GapStatus.unknown
        minutes = self._timeframe_minutes(timeframe)
        expected = pd.Timedelta(minutes=minutes)
        dates = pd.to_datetime(dataframe["date"], utc=True)
        gaps = dates.diff().dropna()
        return GapStatus.complete if (gaps == expected).all() else GapStatus.partial

    def _storage_path(self, request: DataIngestRequest) -> Path:
        symbol = request.symbol.replace("/", "_").replace(":", "_")
        name = f"{request.timeframe}_{request.market_type.value}_{request.source}.parquet"
        return self.settings.market_data_dir / request.exchange.value / symbol / name

    def _timeframe_minutes(self, timeframe: str) -> int:
        suffix = timeframe[-1]
        value = int(timeframe[:-1])
        if suffix == "m":
            return value
        if suffix == "h":
            return value * 60
        if suffix == "d":
            return value * 24 * 60
        raise ValueError(f"Unsupported timeframe: {timeframe}")

    def _update_duckdb_catalog(self, dataset: MarketDataset) -> None:
        try:
            import duckdb
        except ImportError:
            return
        catalog_path = self.settings.market_data_dir / "catalog.duckdb"
        with duckdb.connect(str(catalog_path)) as conn:
            conn.execute(
                """
                create table if not exists datasets (
                    id varchar primary key,
                    exchange varchar,
                    symbol varchar,
                    timeframe varchar,
                    storage_path varchar,
                    row_count integer,
                    gap_status varchar,
                    created_at timestamp
                )
                """
            )
            conn.execute("delete from datasets where id = ?", [dataset.id])
            conn.execute(
                """
                insert into datasets
                values (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    dataset.id,
                    dataset.exchange.value,
                    dataset.symbol,
                    dataset.timeframe,
                    dataset.storage_path,
                    dataset.row_count,
                    dataset.gap_status.value,
                    dataset.created_at.replace(tzinfo=None),
                ],
            )

