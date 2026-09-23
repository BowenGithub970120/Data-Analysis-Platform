"""策略类自动发现和注册"""

import importlib
import inspect
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class StrategyRegistry:
    """策略注册器 - 支持自动发现和手动注册"""

    def __init__(self, scan_paths: list[str] = None):
        self._strategies: dict[str, type] = {}
        self._scan_paths = scan_paths or [
            "backend.src.apps.backtrader_engine.strategies.library",
        ]

    def register(self, name: str, strategy_class: type) -> None:
        """手动注册策略"""
        self._strategies[name] = strategy_class
        logger.info(f"[StrategyRegistry] 手动注册策略: {name}")

    def auto_discover(self) -> None:
        """自动扫描文件系统发现策略类"""
        for base_path in self._scan_paths:
            try:
                module = importlib.import_module(base_path)
                if hasattr(module, "__file__") and module.__file__:
                    module_path = Path(module.__file__).parent
                    self._scan_strategy_dir(module_path, base_path)
            except ImportError as e:
                logger.warning(f"[StrategyRegistry] 无法导入模块 {base_path}: {e}")

    def _scan_strategy_dir(self, dir_path: Path, base_path: str) -> None:
        """扫描策略目录"""
        # 查找 strategy_*.py 文件
        for py_file in dir_path.iterdir():
            if py_file.is_file() and py_file.name.startswith("strategy_") and py_file.name.endswith(".py"):
                module_name = f"{base_path}.{py_file.stem}"
                try:
                    module = importlib.import_module(module_name)
                    self._extract_strategies_from_module(module, module_name)
                except ImportError as e:
                    logger.warning(f"[StrategyRegistry] 无法导入策略模块 {module_name}: {e}")

    def _extract_strategies_from_module(self, module, module_name: str) -> None:
        """从模块中提取策略类"""
        for name, obj in inspect.getmembers(module):
            if inspect.isclass(obj) and name.startswith("Strategy") and not name.startswith("_"):
                self._strategies[name] = obj
                logger.info(f"[StrategyRegistry] 发现策略类: {name} from {module_name}")

    def get_strategy_class(self, name: str) -> type | None:
        """获取策略类"""
        return self._strategies.get(name)

    def list_strategies(self) -> list[str]:
        """列出所有已注册的策略"""
        return list(self._strategies.keys())


# 全局策略注册器实例
_global_registry = None


def get_strategy_registry() -> StrategyRegistry:
    """获取全局策略注册器（单例）"""
    global _global_registry
    if _global_registry is None:
        _global_registry = StrategyRegistry()
        _global_registry.auto_discover()
    return _global_registry
