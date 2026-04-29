from quant_mvp.services.strategy_validator import StrategyValidator


SAFE_STRATEGY = """
from freqtrade.strategy import IStrategy
from pandas import DataFrame
import talib.abstract as ta

class SafeStrategy(IStrategy):
    timeframe = "5m"
    stoploss = -0.05
    minimal_roi = {"0": 0.02}

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["rsi"] > 50, "enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["rsi"] < 40, "exit_long"] = 1
        return dataframe
"""


def test_validator_accepts_freqtrade_strategy():
    result = StrategyValidator().validate(SAFE_STRATEGY)
    assert result.passed, result.errors


def test_validator_blocks_file_and_network_access():
    unsafe = SAFE_STRATEGY + "\nimport os\nopen('/tmp/key').read()\nos.environ.get('SECRET')\n"
    result = StrategyValidator().validate(unsafe)
    assert not result.passed
    assert any("Forbidden import" in error for error in result.errors)
    assert any("Forbidden call" in error for error in result.errors)

