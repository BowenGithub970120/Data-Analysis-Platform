"""动态编译用户自定义 Backtrader 策略。"""

from __future__ import annotations

import ast
import logging
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import backtrader as bt
import yaml

from backend.src.apps.backtrader_engine.strategies.base import BaseStrategy

logger = logging.getLogger(__name__)

ALLOWED_IMPORT_ROOTS = {
    "backtrader",
    "math",
    "statistics",
    "datetime",
    "collections",
    "itertools",
    "functools",
    "numpy",
    "pandas",
    "yaml",
}

FORBIDDEN_CALL_NAMES = {
    "exec",
    "eval",
    "compile",
    "__import__",
    "open",
    "input",
    "globals",
    "locals",
    "vars",
    "getattr",
    "delattr",
    "system",
    "popen",
    "read_csv",
    "read_parquet",
    "read_pickle",
    "read_excel",
    "read_feather",
    "load",
    "loadtxt",
}

FORBIDDEN_ATTRIBUTE_BASES = {
    "os",
    "sys",
    "subprocess",
    "pathlib",
    "shutil",
    "socket",
}


class UserStrategyValidationError(ValueError):
    """用户策略代码不符合执行要求。"""


class _StrategySafetyVisitor(ast.NodeVisitor):
    def visit_Import(self, node: ast.Import) -> Any:
        for alias in node.names:
            root = alias.name.split(".")[0]
            if root not in ALLOWED_IMPORT_ROOTS:
                raise UserStrategyValidationError(f"不允许导入模块: {alias.name}")
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> Any:
        module_name = node.module or ""
        root = module_name.split(".")[0]
        if node.level == 0 and root == "__future__":
            return
        if root not in ALLOWED_IMPORT_ROOTS:
            raise UserStrategyValidationError(f"不允许导入模块: {node.module or '<unknown>'}")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> Any:
        if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALL_NAMES:
            raise UserStrategyValidationError(f"不允许调用 {node.func.id}()")
        if isinstance(node.func, ast.Attribute):
            attr_base = self._resolve_root_name(node.func.value)
            if attr_base in FORBIDDEN_ATTRIBUTE_BASES:
                raise UserStrategyValidationError(f"不允许访问 {attr_base}.*")
        self.generic_visit(node)

    def visit_With(self, node: ast.With) -> Any:
        raise UserStrategyValidationError("不允许使用 with 语句")

    def visit_AsyncWith(self, node: ast.AsyncWith) -> Any:
        raise UserStrategyValidationError("不允许使用 async with 语句")

    def visit_Try(self, node: ast.Try) -> Any:
        self.generic_visit(node)

    def _resolve_root_name(self, node: ast.AST) -> str | None:
        current = node
        while isinstance(current, ast.Attribute):
            current = current.value
        if isinstance(current, ast.Name):
            return current.id
        return None


def _normalize_user_strategy_class(strategy_class: type) -> type:
    if issubclass(strategy_class, BaseStrategy):
        return strategy_class

    original_init = getattr(strategy_class, "__init__", None)
    original_next = getattr(strategy_class, "next", None)
    original_start = getattr(strategy_class, "start", None)
    original_notify_order = getattr(strategy_class, "notify_order", None)

    def __init__(self, *args, **kwargs):
        BaseStrategy._bootstrap_runtime_state(self)
        strategy_params = getattr(strategy_class, "params", ())
        accepted_param_names = set()

        if isinstance(strategy_params, type):
            for key in dir(strategy_params):
                if key.startswith("_"):
                    continue
                try:
                    value = getattr(strategy_params, key)
                except Exception as _exc:
                    logger.exception("Suppressed error in user_strategy_loader")
                    continue
                if callable(value):
                    continue
                accepted_param_names.add(key)
        else:
            accepted_param_names = {
                item[0]
                for item in strategy_params
                if isinstance(item, tuple) and len(item) >= 1 and isinstance(item[0], str)
            }

        filtered_kwargs = {key: value for key, value in kwargs.items() if key in accepted_param_names}
        if original_init is not None:
            original_init(self, *args, **filtered_kwargs)

    def start(self, *args, **kwargs):
        if self._initial_cash is None:
            self._initial_cash = self.broker.getvalue()
        if original_start is not None:
            return original_start(self, *args, **kwargs)
        return None

    def next(self, *args, **kwargs):
        BaseStrategy._record_kline(self)
        BaseStrategy._record_equity(self)
        if original_next is not None:
            return original_next(self, *args, **kwargs)
        return None

    def notify_order(self, order):
        BaseStrategy.notify_order(self, order)
        if original_notify_order is not None:
            return original_notify_order(self, order)
        return None

    strategy_class.__init__ = __init__
    strategy_class.start = start
    strategy_class.next = next
    strategy_class.notify_order = notify_order
    strategy_class.get_kline_data = BaseStrategy.get_kline_data
    strategy_class.get_indicators = BaseStrategy.get_indicators
    strategy_class.get_trades = BaseStrategy.get_trades
    strategy_class.get_equity_curve = BaseStrategy.get_equity_curve
    strategy_class.get_drawdown_curve = BaseStrategy.get_drawdown_curve
    strategy_class._record_kline = BaseStrategy._record_kline
    strategy_class._record_equity = BaseStrategy._record_equity
    strategy_class._create_trade_row = BaseStrategy._create_trade_row
    strategy_class._open_position_trade = BaseStrategy._open_position_trade
    strategy_class._close_position_trade = BaseStrategy._close_position_trade
    strategy_class.log = BaseStrategy.log
    return strategy_class


def _build_user_strategy_module(module_name: str, trusted: bool = False) -> ModuleType:
    module = ModuleType(module_name)
    module.__file__ = "user_strategy.py"
    # 第一方策略（owner_scope='system'，含 builtin 与 library）的 DB code 可能是仓库内
    # 策略包的原文，例如 builtin 含 `from .base import BaseStrategy` 这类相对导入。
    # 提供真实的包上下文，使其能独立编译，从而让 quant_strategies 成为执行代码的
    # 单一真源（无需回退磁盘 .py）。用户策略永远 trusted=False，且 AST 沙箱已禁止
    # 相对导入，故不会进入此分支。
    if trusted:
        module.__package__ = "backend.src.apps.backtrader_engine.strategies"
        try:
            import backend.src.apps.backtrader_engine.strategies as _strat_pkg

            module.__path__ = list(_strat_pkg.__path__)
        except Exception:
            module.__package__ = ""
    else:
        module.__package__ = ""
    # Restricted builtins: strip dangerous functions that AST audit can't catch
    # if they're accessed via __builtins__ directly (e.g. __builtins__['open'])
    # NOTE: __import__ is kept — import statements need it, and AST audit
    # already blocks dangerous modules (os/sys/subprocess/socket/etc.)
    _safe_builtins = {
        k: v
        for k, v in __builtins__.items()
        if k
        not in {
            "exec",
            "eval",
            "compile",
            "open",
            "input",
            "globals",
            "locals",
            "vars",
            "getattr",
            "delattr",
            "breakpoint",
            "exit",
            "quit",
        }
    }
    module.__dict__.update(
        {
            # trusted=True 仅供仓库内第一方策略（owner_scope='system'）使用：跳过 AST
            # 沙箱并放开完整 builtins（它们需要 typing / pathlib / with 等）。
            # 用户提交的策略永远走 trusted=False 的受限路径。
            "__builtins__": __builtins__ if trusted else _safe_builtins,
            "__name__": module_name,
            "bt": bt,
            "yaml": yaml,
            "Path": Path,
            "BaseStrategy": BaseStrategy,
        }
    )
    sys.modules[module_name] = module
    return module


def compile_user_strategy(code: str, trusted: bool = False) -> tuple[type, str]:
    source = (code or "").strip()
    if not source:
        raise UserStrategyValidationError("策略代码为空")

    try:
        tree = ast.parse(source, filename="user_strategy.py", mode="exec")
    except SyntaxError as exc:
        raise UserStrategyValidationError(f"策略代码语法错误: {exc.msg} (line {exc.lineno})") from exc

    # trusted=True（第一方策略）跳过 AST 沙箱，其余一律先过安全审计
    if not trusted:
        _StrategySafetyVisitor().visit(tree)

    strategy_class_name = ""
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            base_names = []
            for base in node.bases:
                if isinstance(base, ast.Attribute):
                    base_names.append(ast.unparse(base))
                elif isinstance(base, ast.Name):
                    base_names.append(base.id)
            if any(
                name in {"bt.Strategy", "Strategy", "BaseStrategy"} or name.endswith(".Strategy") for name in base_names
            ):
                strategy_class_name = node.name
                break

    if not strategy_class_name:
        raise UserStrategyValidationError("未找到策略类，请定义 class Xxx(bt.Strategy):")

    module_name = "user_strategy"
    module = _build_user_strategy_module(module_name, trusted=trusted)

    compiled = compile(ast.fix_missing_locations(tree), filename="user_strategy.py", mode="exec")
    exec(compiled, module.__dict__, module.__dict__)

    strategy_class = module.__dict__.get(strategy_class_name)
    if not isinstance(strategy_class, type):
        raise UserStrategyValidationError("策略类加载失败")
    if not issubclass(strategy_class, bt.Strategy):
        raise UserStrategyValidationError("策略类必须继承 bt.Strategy")

    normalized_class = _normalize_user_strategy_class(strategy_class)
    sys.modules[normalized_class.__module__] = module
    return normalized_class, strategy_class_name
