from __future__ import annotations

import ast

from quant_mvp.models import StrategyValidationResult


class StrategyValidator:
    allowed_import_roots = {
        "freqtrade",
        "pandas",
        "numpy",
        "talib",
        "technical",
        "datetime",
        "typing",
    }
    forbidden_import_roots = {
        "os",
        "sys",
        "subprocess",
        "socket",
        "requests",
        "httpx",
        "urllib",
        "pathlib",
        "shutil",
        "ccxt",
        "dotenv",
        "importlib",
    }
    forbidden_calls = {
        "open",
        "exec",
        "eval",
        "compile",
        "__import__",
        "input",
        "globals",
        "locals",
        "vars",
        "dir",
        "getattr",
        "setattr",
        "delattr",
    }
    forbidden_attrs = {
        "environ",
        "system",
        "popen",
        "remove",
        "unlink",
        "rmdir",
        "rename",
        "replace",
        "connect",
        "request",
        "post",
        "put",
        "delete",
    }
    required_methods = {"populate_indicators", "populate_entry_trend", "populate_exit_trend"}

    def validate(self, code: str) -> StrategyValidationResult:
        errors: list[str] = []
        warnings: list[str] = []
        try:
            tree = ast.parse(code)
            compile(tree, "<strategy>", "exec")
        except SyntaxError as exc:
            return StrategyValidationResult(
                passed=False,
                errors=[f"Syntax error at line {exc.lineno}: {exc.msg}"],
            )

        class_names: list[str] = []
        strategy_subclass_found = False
        method_names: set[str] = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self._check_import(alias.name, errors)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                self._check_import(module, errors)
            elif isinstance(node, ast.Call):
                call_name = self._call_name(node.func)
                if call_name in self.forbidden_calls:
                    errors.append(f"Forbidden call: {call_name}")
            elif isinstance(node, ast.Attribute):
                if node.attr in self.forbidden_attrs or node.attr.startswith("__"):
                    errors.append(f"Forbidden attribute access: {node.attr}")
            elif isinstance(node, ast.ClassDef):
                class_names.append(node.name)
                bases = {self._call_name(base) for base in node.bases}
                if "IStrategy" in bases or "freqtrade.strategy.IStrategy" in bases:
                    strategy_subclass_found = True
                    method_names.update(
                        item.name for item in node.body if isinstance(item, ast.FunctionDef)
                    )

        if not strategy_subclass_found:
            errors.append("Strategy must define a class inheriting from IStrategy.")
        missing = sorted(self.required_methods - method_names)
        if missing:
            errors.append(f"Strategy is missing required methods: {', '.join(missing)}")
        if len(class_names) > 2:
            warnings.append("Strategy file contains multiple classes; keep generated code focused.")
        if "requests" in code or "ccxt" in code:
            errors.append("Strategy code must not call network or exchange clients directly.")

        return StrategyValidationResult(passed=not errors, errors=errors, warnings=warnings)

    def _check_import(self, module: str, errors: list[str]) -> None:
        root = module.split(".")[0]
        if root in self.forbidden_import_roots:
            errors.append(f"Forbidden import: {module}")
        elif root and root not in self.allowed_import_roots:
            errors.append(f"Import is not on the allow-list: {module}")

    def _call_name(self, node: ast.AST) -> str:
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            value = self._call_name(node.value)
            return f"{value}.{node.attr}" if value else node.attr
        return ""
