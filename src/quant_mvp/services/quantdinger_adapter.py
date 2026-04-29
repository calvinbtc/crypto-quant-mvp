from __future__ import annotations

import ast
import re
from typing import Any

from quant_mvp.models import (
    QuantDingerAnalysisRequest,
    QuantDingerCompatibilityReport,
    QuantDingerImportRequest,
    QuantDingerImportResult,
    QuantDingerParameter,
    QuantDingerRiskHint,
    StrategyArtifact,
    StrategySpec,
)
from quant_mvp.services.storage import Storage
from quant_mvp.services.strategy_validator import StrategyValidator
from quant_mvp.settings import Settings


class QuantDingerAdapter:
    """Import QuantDinger-style signal scripts into the Freqtrade MVP flow."""

    allowed_import_roots = {"pandas", "numpy", "math", "statistics", "datetime", "typing"}
    forbidden_import_roots = StrategyValidator.forbidden_import_roots
    forbidden_calls = StrategyValidator.forbidden_calls | {"exit", "quit"}
    forbidden_attrs = StrategyValidator.forbidden_attrs | {
        "read_csv",
        "read_excel",
        "to_csv",
        "to_excel",
        "pickle",
        "to_pickle",
        "eval",
        "query",
    }
    required_signal_columns = {"buy", "sell"}

    def __init__(self, settings: Settings, storage: Storage, validator: StrategyValidator) -> None:
        self.settings = settings
        self.storage = storage
        self.validator = validator

    def analyze(self, request: QuantDingerAnalysisRequest) -> QuantDingerCompatibilityReport:
        code = request.code.strip()
        errors: list[str] = []
        warnings: list[str] = []
        parameters = self._parse_parameters(code)
        risk_hints = self._parse_risk_hints(code)
        signal_columns: set[str] = set()
        output_keys: list[str] = []
        has_output = False
        has_backward_shift = False
        has_fill = False
        has_dataframe_loop = False

        try:
            tree = ast.parse(code)
            compile(tree, "<quantdinger-script>", "exec")
        except SyntaxError as exc:
            return QuantDingerCompatibilityReport(
                passed=False,
                errors=[f"语法错误，第 {exc.lineno} 行：{exc.msg}"],
                parameters=parameters,
                risk_hints=risk_hints,
            )

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self._check_import(alias.name, errors)
            elif isinstance(node, ast.ImportFrom):
                self._check_import(node.module or "", errors)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    signal = self._signal_column_from_target(target)
                    if signal:
                        signal_columns.add(signal)
                    if isinstance(target, ast.Name) and target.id == "output":
                        has_output = True
                        output_keys = self._static_dict_keys(node.value)
            elif isinstance(node, ast.AnnAssign):
                signal = self._signal_column_from_target(node.target)
                if signal:
                    signal_columns.add(signal)
            elif isinstance(node, ast.AugAssign):
                signal = self._signal_column_from_target(node.target)
                if signal:
                    signal_columns.add(signal)
            elif isinstance(node, ast.For):
                if self._looks_like_dataframe_loop(node):
                    has_dataframe_loop = True
            elif isinstance(node, ast.Call):
                call_name = self._call_name(node.func)
                if call_name in self.forbidden_calls:
                    errors.append(f"禁止调用：{call_name}")
                if call_name == "shift" or call_name.endswith(".shift"):
                    shift_value = self._first_numeric_arg(node)
                    if shift_value is not None and shift_value < 0:
                        errors.append("禁止使用负向 shift；这会把未来数据泄漏到当前信号。")
                    elif shift_value is None or shift_value > 0:
                        has_backward_shift = True
                if call_name in {"fillna", "dropna", "ffill", "bfill"} or call_name.endswith(
                    (".fillna", ".dropna", ".ffill", ".bfill")
                ):
                    has_fill = True
            elif isinstance(node, ast.Attribute):
                if node.attr in self.forbidden_attrs or node.attr.startswith("__"):
                    errors.append(f"禁止访问属性：{node.attr}")

        missing_signals = sorted(self.required_signal_columns - signal_columns)
        if missing_signals:
            errors.append(f"缺少 QuantDinger 信号列：{', '.join(missing_signals)}")
        if not has_output:
            warnings.append("未发现 output 字典；可以导入回测，但前端可视化元数据会不足。")
        elif not {"name", "plots", "signals"}.issubset(set(output_keys)):
            warnings.append("output 字典建议包含 name、plots、signals 三类信息。")
        if not parameters:
            warnings.append("未发现 # @param 参数注解；后续自动调参空间会比较弱。")
        if not risk_hints:
            warnings.append("未发现 # @risk 风控注解；会沿用系统默认风控。")
        if not has_backward_shift:
            warnings.append("未发现 shift(1) 之类的边沿触发逻辑；请确认没有重复开平仓信号。")
        if not has_fill:
            warnings.append("未发现 fillna/dropna 处理；滚动指标前几根 K 线可能产生空值。")
        if has_dataframe_loop:
            warnings.append("发现遍历 DataFrame 的循环；建议改成 pandas 向量化表达式。")

        quality_score = self._score(errors, warnings, parameters, risk_hints, has_output)
        return QuantDingerCompatibilityReport(
            passed=not errors,
            errors=errors,
            warnings=warnings,
            signal_columns=sorted(signal_columns),
            output_keys=output_keys,
            parameters=parameters,
            risk_hints=risk_hints,
            quality_score=quality_score,
        )

    def import_script(self, request: QuantDingerImportRequest) -> QuantDingerImportResult:
        report = self.analyze(QuantDingerAnalysisRequest(code=request.code))
        if not report.passed:
            return QuantDingerImportResult(compatibility=report)

        name = request.name or request.strategy_spec.name or "QuantDinger Signal"
        class_name = self._class_name(name)
        code = self._to_freqtrade_strategy(class_name, request.code, request.strategy_spec, report)
        validation = self.validator.validate(code)
        if not validation.passed:
            report = report.model_copy(
                update={
                    "passed": False,
                    "errors": report.errors
                    + [f"Freqtrade 包装校验失败：{error}" for error in validation.errors],
                    "warnings": report.warnings + validation.warnings,
                    "quality_score": min(report.quality_score, 40.0),
                }
            )
            return QuantDingerImportResult(compatibility=report)

        artifact = StrategyArtifact(
            name=class_name,
            filename=f"{class_name}.py",
            code=code,
            spec=request.strategy_spec.model_copy(update={"name": class_name}),
            model_profile=request.model_profile,
            validation=validation,
        )
        if request.save:
            self.settings.strategy_dir.mkdir(parents=True, exist_ok=True)
            (self.settings.strategy_dir / artifact.filename).write_text(artifact.code, encoding="utf-8")
            self.storage.save("strategy", artifact.id, artifact.model_dump(mode="json"))
        return QuantDingerImportResult(compatibility=report, artifact=artifact)

    def _to_freqtrade_strategy(
        self,
        class_name: str,
        script_code: str,
        spec: StrategySpec,
        report: QuantDingerCompatibilityReport,
    ) -> str:
        stoploss = -min(max(spec.risk_policy.max_drawdown_pct / 100 / 2, 0.03), 0.15)
        parameter_lines = self._parameter_defaults(script_code, report.parameters)
        script_body = self._indent_lines("\n".join(parameter_lines + [script_code.strip()]), spaces=8)
        return f'''from freqtrade.strategy import IStrategy
from pandas import DataFrame
import numpy as np
import pandas as pd


class {class_name}(IStrategy):
    INTERFACE_VERSION = 3

    timeframe = "{spec.timeframe}"
    can_short = False
    process_only_new_candles = True
    startup_candle_count = 120
    use_exit_signal = True
    position_adjustment_enable = False

    minimal_roi = {{"0": 0.03, "90": 0.012, "240": 0.0}}
    stoploss = {stoploss:.4f}

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        df = dataframe.copy()
{script_body}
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
'''

    def _parse_parameters(self, code: str) -> list[QuantDingerParameter]:
        params: list[QuantDingerParameter] = []
        pattern = re.compile(
            r"^\s*#\s*@param\s+"
            r"(?P<name>[A-Za-z_]\w*)\s+"
            r"(?P<kind>[A-Za-z_]\w*)\s+"
            r"(?P<default>\S+)"
            r"(?:\s+(?P<min>\S+)\s+(?P<max>\S+))?"
            r"(?:\s+(?P<description>.*))?$"
        )
        for line in code.splitlines():
            match = pattern.match(line)
            if not match:
                continue
            params.append(
                QuantDingerParameter(
                    name=match.group("name"),
                    kind=match.group("kind"),
                    default=self._coerce(match.group("default"), match.group("kind")),
                    min_value=self._coerce(match.group("min"), match.group("kind")),
                    max_value=self._coerce(match.group("max"), match.group("kind")),
                    description=match.group("description") or "",
                    raw=line.strip(),
                )
            )
        return params

    def _parse_risk_hints(self, code: str) -> list[QuantDingerRiskHint]:
        hints: list[QuantDingerRiskHint] = []
        pattern = re.compile(r"^\s*#\s*@risk\s+(?P<name>[A-Za-z_]\w*)\s+(?P<value>\S+).*$")
        for line in code.splitlines():
            match = pattern.match(line)
            if match:
                hints.append(
                    QuantDingerRiskHint(
                        name=match.group("name"),
                        value=self._coerce(match.group("value"), "float"),
                        raw=line.strip(),
                    )
                )
        return hints

    def _parameter_defaults(
        self, script_code: str, parameters: list[QuantDingerParameter]
    ) -> list[str]:
        assigned = self._assigned_names(script_code)
        lines: list[str] = []
        for param in parameters:
            if param.name in assigned:
                continue
            lines.append(f"{param.name} = {self._literal(param.default)}")
        return lines

    def _assigned_names(self, code: str) -> set[str]:
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return set()
        names: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        names.add(target.id)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
        return names

    def _check_import(self, module: str, errors: list[str]) -> None:
        root = module.split(".")[0]
        if root in self.forbidden_import_roots:
            errors.append(f"禁止导入：{module}")
        elif root and root not in self.allowed_import_roots:
            errors.append(f"导入不在允许列表中：{module}")

    def _signal_column_from_target(self, target: ast.AST) -> str | None:
        if isinstance(target, ast.Subscript):
            if isinstance(target.value, ast.Name) and target.value.id == "df":
                return self._column_name(target.slice)
            if (
                isinstance(target.value, ast.Attribute)
                and target.value.attr == "loc"
                and isinstance(target.value.value, ast.Name)
                and target.value.value.id == "df"
                and isinstance(target.slice, ast.Tuple)
                and len(target.slice.elts) >= 2
            ):
                return self._column_name(target.slice.elts[1])
        return None

    def _column_name(self, node: ast.AST) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value if node.value in self.required_signal_columns else None
        return None

    def _static_dict_keys(self, node: ast.AST) -> list[str]:
        if not isinstance(node, ast.Dict):
            return []
        keys: list[str] = []
        for key in node.keys:
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                keys.append(key.value)
        return keys

    def _looks_like_dataframe_loop(self, node: ast.For) -> bool:
        if not isinstance(node.iter, ast.Call):
            return False
        call_name = self._call_name(node.iter.func)
        if call_name != "range":
            return False
        return any(
            isinstance(arg, ast.Call)
            and self._call_name(arg.func) == "len"
            and any(isinstance(item, ast.Name) and item.id == "df" for item in arg.args)
            for arg in node.iter.args
        )

    def _first_numeric_arg(self, node: ast.Call) -> float | None:
        if not node.args:
            return None
        first = node.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, (int, float)):
            return float(first.value)
        if isinstance(first, ast.UnaryOp) and isinstance(first.op, ast.USub):
            value = first.operand
            if isinstance(value, ast.Constant) and isinstance(value.value, (int, float)):
                return -float(value.value)
        return None

    def _call_name(self, node: ast.AST) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            value = self._call_name(node.value)
            return f"{value}.{node.attr}" if value else node.attr
        return ""

    def _coerce(self, token: str | None, kind: str) -> Any:
        if token is None:
            return None
        lowered = token.strip().strip("\"'").lower()
        if kind == "bool" or lowered in {"true", "false"}:
            return lowered == "true"
        if kind == "int":
            try:
                return int(float(token))
            except ValueError:
                return token.strip("\"'")
        if kind == "float":
            try:
                return float(token)
            except ValueError:
                return token.strip("\"'")
        return token.strip("\"'")

    def _literal(self, value: Any) -> str:
        if isinstance(value, bool):
            return "True" if value else "False"
        return repr(value)

    def _score(
        self,
        errors: list[str],
        warnings: list[str],
        parameters: list[QuantDingerParameter],
        risk_hints: list[QuantDingerRiskHint],
        has_output: bool,
    ) -> float:
        score = 100.0 - len(errors) * 35.0 - len(warnings) * 7.5
        if parameters:
            score += 5.0
        if risk_hints:
            score += 3.0
        if has_output:
            score += 5.0
        return round(max(0.0, min(100.0, score)), 2)

    def _class_name(self, name: str) -> str:
        tokens = re.findall(r"[A-Za-z0-9]+", name)
        if not tokens:
            tokens = ["QuantDinger", "Signal"]
        class_name = "".join(token.capitalize() for token in tokens[:5])
        if not class_name.endswith("Strategy"):
            class_name += "Strategy"
        if class_name[0].isdigit():
            class_name = f"Auto{class_name}"
        return class_name

    def _indent_lines(self, text: str, spaces: int) -> str:
        prefix = " " * spaces
        return "\n".join(prefix + line if line.strip() else "" for line in text.splitlines())
