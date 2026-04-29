from freqtrade.strategy import IStrategy
from pandas import DataFrame
import numpy as np
import pandas as pd


class HttpQuantdingerStrategy(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "5m"
    can_short = False
    process_only_new_candles = True
    startup_candle_count = 120
    use_exit_signal = True
    position_adjustment_enable = False

    minimal_roi = {"0": 0.03, "90": 0.012, "240": 0.0}
    stoploss = -0.1000

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        df = dataframe.copy()
        short_window = 5
        long_window = 20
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
        if "buy" not in df.columns:
            df["buy"] = False
        if "sell" not in df.columns:
            df["sell"] = False
        df["buy"] = df["buy"].fillna(False).astype(bool)
        df["sell"] = df["sell"].fillna(False).astype(bool)
        return df

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["buy"], "enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["sell"], "exit_long"] = 1
        return dataframe
