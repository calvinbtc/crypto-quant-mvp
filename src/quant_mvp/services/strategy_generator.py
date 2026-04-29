from __future__ import annotations

import re
from textwrap import dedent

from pydantic import ValidationError

from quant_mvp.models import GenerateStrategyRequest, StrategyArtifact
from quant_mvp.services.storage import Storage
from quant_mvp.services.strategy_validator import StrategyValidator
from quant_mvp.settings import Settings


class StrategyGenerator:
    def __init__(self, settings: Settings, storage: Storage, validator: StrategyValidator) -> None:
        self.settings = settings
        self.storage = storage
        self.validator = validator

    async def generate(self, request: GenerateStrategyRequest) -> StrategyArtifact:
        class_name = self._class_name(request.strategy_spec.name or request.strategy_spec.objective)
        if self.settings.enable_live_llm and request.model_profile.provider != "template":
            code = await self._generate_with_litellm(request, class_name)
        else:
            code = self._template_strategy(request, class_name)

        validation = self.validator.validate(code)
        artifact = StrategyArtifact(
            name=class_name,
            filename=f"{class_name}.py",
            code=code,
            spec=request.strategy_spec,
            model_profile=request.model_profile,
            validation=validation,
        )
        if request.save:
            self._write_strategy_file(artifact)
            self.storage.save("strategy", artifact.id, artifact.model_dump(mode="json"))
        return artifact

    async def _generate_with_litellm(self, request: GenerateStrategyRequest, class_name: str) -> str:
        try:
            from litellm import acompletion
        except ImportError as exc:
            raise RuntimeError("litellm is not installed. Install with `.[all]`.") from exc

        prompt = self._prompt(request, class_name)
        response = await acompletion(
            model=f"{request.model_profile.provider}/{request.model_profile.model}",
            messages=[
                {
                    "role": "system",
                    "content": "You generate secure Freqtrade IStrategy Python code only.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=request.model_profile.temperature,
        )
        content = response.choices[0].message.content
        return self._extract_python(content)

    def _prompt(self, request: GenerateStrategyRequest, class_name: str) -> str:
        spec = request.strategy_spec
        return dedent(
            f"""
            Generate a single Python Freqtrade IStrategy class named {class_name}.
            Market: {spec.exchange.value} {spec.market_type.value} {spec.symbol} {spec.timeframe}.
            Objective: {spec.objective}.
            Indicators: {", ".join(spec.indicators)}.
            Risk: max drawdown {spec.risk_policy.max_drawdown_pct}%, leverage <= {spec.risk_policy.max_leverage}.
            Do not import os, sys, subprocess, requests, ccxt, pathlib, socket, or access files/network.
            Return only Python code.
            Extra context: {spec.prompt_context}
            """
        ).strip()

    def _template_strategy(self, request: GenerateStrategyRequest, class_name: str) -> str:
        spec = request.strategy_spec
        can_short = "True" if spec.market_type.value == "futures" else "False"
        stoploss = -min(max(spec.risk_policy.max_drawdown_pct / 100 / 2, 0.03), 0.15)
        return dedent(
            f'''
            from freqtrade.strategy import IStrategy
            from pandas import DataFrame
            import talib.abstract as ta


            class {class_name}(IStrategy):
                INTERFACE_VERSION = 3

                timeframe = "{spec.timeframe}"
                can_short = {can_short}
                process_only_new_candles = True
                startup_candle_count = 120
                use_exit_signal = True
                position_adjustment_enable = False

                minimal_roi = {{"0": 0.035, "60": 0.018, "180": 0.0}}
                stoploss = {stoploss:.4f}

                def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
                    dataframe["ema_fast"] = ta.EMA(dataframe, timeperiod=12)
                    dataframe["ema_slow"] = ta.EMA(dataframe, timeperiod=48)
                    dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
                    dataframe["atr"] = ta.ATR(dataframe, timeperiod=14)
                    dataframe["volume_mean"] = dataframe["volume"].rolling(30).mean()
                    dataframe["trend_strength"] = (
                        dataframe["ema_fast"] - dataframe["ema_slow"]
                    ) / dataframe["close"]
                    return dataframe

                def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
                    long_condition = (
                        (dataframe["ema_fast"] > dataframe["ema_slow"])
                        & (dataframe["rsi"] > 52)
                        & (dataframe["rsi"] < 72)
                        & (dataframe["volume"] > dataframe["volume_mean"])
                    )
                    dataframe.loc[long_condition, "enter_long"] = 1

                    if self.can_short:
                        short_condition = (
                            (dataframe["ema_fast"] < dataframe["ema_slow"])
                            & (dataframe["rsi"] < 48)
                            & (dataframe["rsi"] > 28)
                            & (dataframe["volume"] > dataframe["volume_mean"])
                        )
                        dataframe.loc[short_condition, "enter_short"] = 1
                    return dataframe

                def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
                    exit_long = (
                        (dataframe["ema_fast"] < dataframe["ema_slow"])
                        | (dataframe["rsi"] > 78)
                    )
                    dataframe.loc[exit_long, "exit_long"] = 1

                    if self.can_short:
                        exit_short = (
                            (dataframe["ema_fast"] > dataframe["ema_slow"])
                            | (dataframe["rsi"] < 22)
                        )
                        dataframe.loc[exit_short, "exit_short"] = 1
                    return dataframe
            '''
        ).strip() + "\n"

    def _write_strategy_file(self, artifact: StrategyArtifact) -> None:
        self.settings.strategy_dir.mkdir(parents=True, exist_ok=True)
        path = self.settings.strategy_dir / artifact.filename
        path.write_text(artifact.code, encoding="utf-8")

    def _extract_python(self, content: str) -> str:
        match = re.search(r"```(?:python)?\s*(.*?)```", content, flags=re.DOTALL | re.IGNORECASE)
        return match.group(1).strip() + "\n" if match else content.strip() + "\n"

    def _class_name(self, name: str) -> str:
        tokens = re.findall(r"[A-Za-z0-9]+", name)
        if not tokens:
            tokens = ["Auto", "Quant", "Strategy"]
        class_name = "".join(token.capitalize() for token in tokens[:5])
        if not class_name.endswith("Strategy"):
            class_name += "Strategy"
        if class_name[0].isdigit():
            class_name = f"Auto{class_name}"
        try:
            return StrategyArtifact.model_fields["name"].annotation(class_name)
        except (TypeError, ValidationError):
            return class_name

