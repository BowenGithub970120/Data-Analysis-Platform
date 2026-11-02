"""backtrader_web 策略库 — 动态加载器。

每个子目录结构：
    library/<dir>/
        config.yaml          — 策略元数据（name/description/params）
        README.md            — 策略说明
        strategy_<name>.py   — 策略主文件（bt.Strategy 子类）
        run.py               — 独立运行入口（忽略）

本模块提供：
    - discover_library_strategies()  → 扫描并注册到 LIBRARY_REGISTRY
    - get_library_strategy()         → 按目录名取策略类
    - get_library_strategy_list()    → API 用列表（含分类/参数/说明）
    - get_library_strategy_code()    → 取完整策略源码文本
"""

from __future__ import annotations

import contextlib
import importlib.util
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any

import backtrader as bt

_LIB_DIR = Path(__file__).parent / "library"
logger = logging.getLogger(__name__)

# ─── CTP / Live 默认样板（从环境变量读取，避免硬编码凭证）────────────────────

_DEFAULT_CTP_CONFIG: dict[str, Any] = {
    "broker_id": os.environ.get("CTP_BROKER_ID", ""),
    "investor_id": os.environ.get("CTP_INVESTOR_ID", ""),
    "user_id": os.environ.get("CTP_USER_ID", ""),
    "password": os.environ.get("CTP_PASSWORD", ""),
    "app_id": os.environ.get("CTP_APP_ID", ""),
    "auth_code": os.environ.get("CTP_AUTH_CODE", ""),
    "user_product_info": os.environ.get("CTP_USER_PRODUCT_INFO", "wtpy"),
    "interface_product_info": os.environ.get("CTP_INTERFACE_PRODUCT_INFO", "wtpy"),
    "fronts": {
        "telecom": {
            "td_address": os.environ.get("CTP_TD_ADDRESS", ""),
            "md_address": os.environ.get("CTP_MD_ADDRESS", ""),
        },
    },
}

_DEFAULT_LIVE_CONFIG: dict[str, Any] = {
    "symbol": "rb2504",
    "network": "telecom",
    "bar_seconds": 60,
    "duration_seconds": 3600,
    "session_timeout": 3700,
    "min_price_tick": 1.0,
    "max_order_size": 1,
    "contract_metadata": {
        "rb2504": {
            "min_price_tick": 1.0,
            "max_order_size": 1,
        },
    },
}

_DEMO_STRATEGY_IDS = {
    "043_signals",
    "047_strategy_selection",
    "051_data_pandas",
    "052_data_resample",
    "056_sharpe_timereturn",
    "057_data_replay",
    "059_writer_test",
    "061_timers",
    "116_data_replay_bollinger",
    "117_data_replay_ema",
    "118_data_replay_macd",
}

_SPECIAL_DATA_STRATEGY_IDS = {
    "000_premium_rate",
    "001_multi_extend_data",
    "021_fear_greed",
    "022_put_call",
    "023_vix",
    "032_btc_sentiment",
    "083_arjun_bhatia_futures",
}

_STRATEGY_OVERRIDES: dict[str, dict[str, Any]] = {
    "000_premium_rate": {
        "description": "依赖可转债溢价率扩展字段的债券策略，普通股票 OHLCV 数据无法体现其核心信号。",
        "category": "特殊数据",
        "asset_scope": "bond",
        "requires_special_data": True,
        "data_profile": "bond_premium",
        "required_columns": [
            "open",
            "high",
            "low",
            "close",
            "volume",
            "pure_bond_value",
            "convert_value",
            "pure_bond_premium_rate",
            "convert_premium_rate",
        ],
    },
    "001_multi_extend_data": {
        "description": "多标的扩展列选债策略，运行前提是数据集中包含价格、溢价率等双低因子字段。",
        "category": "特殊数据",
        "asset_scope": "bond",
        "requires_special_data": True,
        "data_profile": "bond_premium",
        "required_columns": [
            "open",
            "high",
            "low",
            "close",
            "volume",
            "pure_bond_value",
            "convert_value",
            "pure_bond_premium_rate",
            "convert_premium_rate",
        ],
    },
    "021_fear_greed": {
        "description": "依赖 fear_greed / put_call / vix 扩展列的情绪策略，普通 OHLCV 数据下仅能依靠扩展列适配运行。",
        "category": "特殊数据",
        "requires_special_data": True,
        "data_profile": "fear_greed_sentiment",
        "required_columns": ["open", "high", "low", "close", "volume", "fear_greed", "put_call", "vix"],
    },
    "022_put_call": {
        "description": "依赖 put_call 情绪列的逆向策略，缺少扩展列时无法反映真实逻辑。",
        "category": "特殊数据",
        "requires_special_data": True,
        "data_profile": "put_call_sentiment",
        "required_columns": ["open", "high", "low", "close", "volume", "put_call", "fear_greed", "vix"],
    },
    "023_vix": {
        "description": "依赖 VIX 扩展列的波动率逆向策略，普通 OHLCV 回测仅能验证执行通路。",
        "category": "特殊数据",
        "requires_special_data": True,
        "data_profile": "vix_sentiment",
        "required_columns": ["open", "high", "low", "close", "volume", "vix", "fear_greed", "put_call"],
    },
    "043_signals": {
        "description": "使用 SignalStrategy 适配层运行的指标信号示例策略，主要用于演示 add_signal 能力。",
        "category": "示例",
        "runtime_type": "signal_adapter",
    },
    "047_strategy_selection": {
        "description": "策略选择示例；平台当前默认执行文件中的第一个策略类 StrategyA，而非运行完整的双策略比较流程。",
        "category": "示例",
        "runtime_type": "demo_strategy",
    },
    "051_data_pandas": {
        "category": "示例",
        "runtime_type": "demo_strategy",
    },
    "052_data_resample": {
        "category": "示例",
        "runtime_type": "demo_strategy",
    },
    "056_sharpe_timereturn": {
        "category": "示例",
        "runtime_type": "demo_strategy",
    },
    "057_data_replay": {
        "category": "示例",
        "runtime_type": "demo_strategy",
    },
    "059_writer_test": {
        "category": "示例",
        "runtime_type": "demo_strategy",
    },
    "061_timers": {
        "category": "示例",
        "runtime_type": "demo_strategy",
    },
    "083_arjun_bhatia_futures": {
        "description": "期货语义策略；当前统一回测入口可运行，但结果更适用于期货/高波动资产场景，不宜按普通股票策略解读。",
        "category": "特殊数据",
        "asset_scope": "futures",
        "data_profile": "ohlcv",
        "required_columns": ["open", "high", "low", "close", "volume"],
    },
    "032_btc_sentiment": {
        "description": "依赖 BTC 价格与情绪序列的加密资产策略；若缺少真实情绪数据，当前回测结果仅表示框架兼容运行。",
        "category": "特殊数据",
        "asset_scope": "crypto",
        "requires_special_data": True,
        "data_profile": "crypto_sentiment",
        "required_columns": ["open", "high", "low", "close", "volume", "sentiment"],
    },
    "111_rsi_mtf": {
        "description": "使用同一数据源上的长短 RSI 周期组合信号，并非严格的多时间框架多 feed 策略。",
        "runtime_type": "single_feed_multi_period",
    },
    "119_rumi_zero_cross": {
        "description": "基于 RUMI 零轴穿越决定多空方向，并通过 ATR 风险预算、追踪止损和最长持仓期管理头寸。",
        "category": "动量",
        "asset_scope": "futures",
        "data_profile": "ohlcv",
        "required_columns": ["open", "high", "low", "close", "volume"],
    },
    "120_market_sentiment_stability": {
        "description": "基于 MSS 情绪稳定性指标与早/午盘趋势方向进行日内开仓，支持单次或双时段开仓。",
        "category": "日内择时",
        "asset_scope": "futures",
        "data_profile": "intraday",
        "required_columns": ["open", "high", "low", "close", "volume"],
    },
    "121_atr_intraday_breakout": {
        "description": "以 ATR 构建动态上下轨，突破即入场，价格回归中轴时离场。",
        "category": "突破",
        "asset_scope": "futures",
        "data_profile": "intraday",
        "required_columns": ["open", "high", "low", "close", "volume"],
    },
    "122_sma_hold": {
        "description": "价格站上均线后满仓买入，持有固定 bar 数后平仓，适合作为基础样板策略。",
        "category": "趋势",
        "asset_scope": "stock",
        "data_profile": "ohlcv",
        "required_columns": ["open", "high", "low", "close", "volume"],
    },
    "123_atr_breakout": {
        "description": "利用 ATR 波动率指标设置动态止损的突破策略。",
        "category": "趋势",
        "asset_scope": "futures",
        "data_profile": "ohlcv",
        "required_columns": ["open", "high", "low", "close", "volume"],
    },
}

# ─── 全局注册表 ────────────────────────────────────────────────────────────────

LIBRARY_REGISTRY: dict[str, dict[str, Any]] = {}

# ─── YAML 最简解析（仅支持 key: value 和一层嵌套，不需要 pyyaml 依赖）─────────

_SIMPLE_YAML_CACHE: dict[str, dict[str, Any]] = {}


def _parse_simple_yaml(path: Path) -> dict[str, Any]:
    """Parse config.yaml with automatic CTP/Live default merging."""
    key = str(path)
    if key in _SIMPLE_YAML_CACHE:
        return _SIMPLE_YAML_CACHE[key]

    if not path.exists():
        return {}

    result: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(0, result)]
    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        # 去掉行尾注释（# 后面的部分），但保留字符串内容
        line_stripped = raw_line.split("#")[0].rstrip()
        if not line_stripped or ":" not in line_stripped:
            continue
        indent = len(line_stripped) - len(line_stripped.lstrip(" "))
        key_part, _, value_part = line_stripped.strip().partition(":")
        key_part = key_part.strip()
        value_part = value_part.strip().strip("\"'")
        # 弹出不再适用的层级
        while len(stack) > 1 and indent < stack[-1][0]:
            stack.pop()
        current = stack[-1][1]
        if not value_part:
            new_obj: dict[str, Any] = {}
            current[key_part] = new_obj
            stack.append((indent + 2, new_obj))
            continue
        # 类型转换
        normalized: Any = value_part
        if normalized.lower() in {"true", "false"}:
            normalized = normalized.lower() == "true"
        else:
            try:
                normalized = int(normalized)
            except ValueError:
                with contextlib.suppress(ValueError):
                    normalized = float(normalized)
        current[key_part] = normalized

    # 自动补充 ctp/live 默认配置（已从 config.yaml 中移除）
    if "ctp" not in result:
        result["ctp"] = dict(_DEFAULT_CTP_CONFIG)
    if "live" not in result:
        result["live"] = dict(_DEFAULT_LIVE_CONFIG)

    _SIMPLE_YAML_CACHE[key] = result
    return result


# ─── 参数类型映射 ───────────────────────────────────────────────────────────────

_TYPE_MAP: dict[type, str] = {bool: "boolean", int: "integer", float: "number"}


def _normalize_param(name: str, default: Any) -> dict[str, Any]:
    return {
        "name": name,
        "label": name.replace("_", " ").title(),
        "default": default,
        "type": _TYPE_MAP.get(type(default), "text"),
    }


# ─── 从策略 .py 文件中提取 params ─────────────────────────────────────────────

_PARAMS_BLOCK_RE = re.compile(r"params\s*=\s*\((.*?)\)", re.DOTALL)
_PARAM_TUPLE_RE = re.compile(r"\(\s*['\"]([A-Za-z_]\w*)['\"],\s*([^\n\r)]*?)\s*\)\s*,?")
_PYTHON_LITERAL_SUBS = {"True": "true", "False": "false", "None": "null"}


def _parse_python_literal(raw: str) -> Any:
    val = raw.strip()
    if not val:
        return ""
    low = val.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in {"none", "null"}:
        return None
    try:
        return int(val)
    except ValueError:
        pass
    try:
        return float(val)
    except ValueError:
        pass
    return val.strip("'\"")


def _extract_params_from_code(code: str) -> list[dict[str, Any]]:
    m = _PARAMS_BLOCK_RE.search(code)
    if not m:
        return []
    return [
        _normalize_param(name, _parse_python_literal(raw_val)) for name, raw_val in _PARAM_TUPLE_RE.findall(m.group(1))
    ]


# ─── 分类推断（按目录编号区间）──────────────────────────────────────────────────

_CATEGORY_MAP = [
    (3, "套利"),
    (9, "突破"),
    (15, "趋势"),
    (25, "组合"),
    (50, "执行"),
    (60, "振荡"),
    (80, "趋势"),
    (100, "组合"),
]


def _infer_category(dir_name: str) -> str:
    override = _STRATEGY_OVERRIDES.get(dir_name, {})
    if override.get("category"):
        return str(override["category"])
    if dir_name in _DEMO_STRATEGY_IDS:
        return "示例"
    if dir_name in _SPECIAL_DATA_STRATEGY_IDS:
        return "特殊数据"
    try:
        num = int(dir_name.split("_")[0])
    except (ValueError, IndexError):
        return "其他"
    for threshold, label in _CATEGORY_MAP:
        if num <= threshold:
            return label
    return "其他"


# ─── 单模块动态加载 ─────────────────────────────────────────────────────────────


def _load_strategy_classes(py_path: Path) -> list[type]:
    """动态加载 .py 文件中所有 bt.Strategy 子类。"""
    module_name = f"strategies.library.{py_path.parent.name}.{py_path.stem}"
    # 若已加载则直接从 sys.modules 拿
    if module_name in sys.modules:
        mod = sys.modules[module_name]
    else:
        spec = importlib.util.spec_from_file_location(module_name, py_path)
        if spec is None or spec.loader is None:
            return []
        mod = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = mod
        try:
            spec.loader.exec_module(mod)  # type: ignore[union-attr]
        except Exception as _exc:
            logger.exception("Suppressed error in library_loader")
            del sys.modules[module_name]
            return []

    result = []
    for attr_name in dir(mod):
        attr = getattr(mod, attr_name)
        if (
            isinstance(attr, type)
            and issubclass(attr, bt.Strategy)
            and attr is not bt.Strategy
            and not attr.__name__.startswith("_")
        ):
            result.append(attr)
    if result:
        return result

    signal_indicator = getattr(mod, "SMACloseSignal", None)
    run_signals_strategy = getattr(mod, "run_signals_strategy", None)
    if isinstance(signal_indicator, type) and callable(run_signals_strategy):
        try:
            signal_params = getattr(signal_indicator, "params", ())
            default_period = 30
            if isinstance(signal_params, tuple):
                for item in signal_params:
                    if isinstance(item, tuple) and len(item) >= 2 and item[0] == "period":
                        default_period = item[1]
                        break

            class SignalsStrategyAdapter(bt.SignalStrategy):
                params = (("period", default_period),)

                def __init__(self):
                    signal_instance = signal_indicator(period=self.p.period)
                    self.signal_add(bt.SIGNAL_LONG, signal_instance)

            SignalsStrategyAdapter.__name__ = "SignalsStrategyAdapter"
            SignalsStrategyAdapter.__qualname__ = "SignalsStrategyAdapter"
            SignalsStrategyAdapter.__module__ = module_name
            setattr(mod, SignalsStrategyAdapter.__name__, SignalsStrategyAdapter)
            result.append(SignalsStrategyAdapter)
        except Exception as _exc:
            logger.exception("Failed to build SignalsStrategyAdapter for %s", module_name)
    return result


# ─── 主入口 ─────────────────────────────────────────────────────────────────────


def discover_library_strategies() -> dict[str, dict[str, Any]]:
    """扫描 library/ 并填充 LIBRARY_REGISTRY。每次调用重新扫描。"""
    global LIBRARY_REGISTRY
    LIBRARY_REGISTRY = {}

    if not _LIB_DIR.exists():
        return LIBRARY_REGISTRY

    for subdir in sorted(_LIB_DIR.iterdir()):
        if not subdir.is_dir():
            continue
        # 跳过内部工具目录（_shared 等）
        if subdir.name.startswith("_"):
            continue

        # 读 config.yaml（首选元数据来源）
        config = _parse_simple_yaml(subdir / "config.yaml")
        strategy_meta = config.get("strategy", {}) if isinstance(config.get("strategy"), dict) else {}
        data_meta = config.get("data", {}) if isinstance(config.get("data"), dict) else {}
        display_name: str = strategy_meta.get("name") or _key_to_display(subdir.name)  # type: ignore[assignment]
        description: str = strategy_meta.get("description", "")  # type: ignore[assignment]

        # 从 config.yaml params 提取参数（转为统一格式）
        config_params_raw = config.get("params", {})
        if isinstance(config_params_raw, dict):
            params_list: list[dict[str, Any]] = [_normalize_param(k, v) for k, v in config_params_raw.items()]
        else:
            params_list = []

        # 找策略文件
        py_files = sorted(subdir.glob("strategy_*.py"))
        py_path = py_files[0] if py_files else None
        strategy_class: type | None = None

        if py_path:
            classes = _load_strategy_classes(py_path)
            if classes:
                strategy_class = classes[0]
                # 若 config.yaml 没有 params，从代码中提取
                if not params_list:
                    params_list = _extract_params_from_code(py_path.read_text(encoding="utf-8", errors="ignore"))
                # 若 config.yaml 也没有 description，用 docstring 第一行
                if not description:
                    doc = (strategy_class.__doc__ or "").strip().splitlines()
                    description = doc[0].strip() if doc else ""

        # 读 README
        readme = ""
        readme_path = subdir / "README.md"
        if readme_path.exists():
            readme = readme_path.read_text(encoding="utf-8", errors="ignore")

        # 构建注册条目
        required_columns = (
            data_meta.get("required_columns") if isinstance(data_meta.get("required_columns"), list) else None
        )
        if not required_columns:
            required_columns = ["open", "high", "low", "close", "volume"]
        data_profile = str(data_meta.get("profile") or "ohlcv")
        requires_special_data = bool(data_meta.get("requires_special_data", False))

        entry: dict[str, Any] = {
            "class": strategy_class,
            "name": display_name,
            "display_name": display_name,
            "description": description,
            "params": params_list,
            "readme": readme,
            "source": str(py_path) if py_path else "",
            "category": _infer_category(subdir.name),
            "indicators": [],
            "data_profile": data_profile,
            "required_columns": required_columns,
            "requires_special_data": requires_special_data,
            # 作者署名（config.yaml 的 strategy.author）；缺失时留空，由调用方兜底。
            "author": str(strategy_meta.get("author") or ""),
        }
        entry.update(_STRATEGY_OVERRIDES.get(subdir.name, {}))
        if not entry.get("description"):
            entry["description"] = description
        LIBRARY_REGISTRY[subdir.name] = entry

    return LIBRARY_REGISTRY


def _key_to_display(dir_name: str) -> str:
    """目录名 → 显示名（fallback）：002_dual_ma → Dual Ma (002)"""
    parts = dir_name.split("_", 1)
    num = parts[0] if parts else ""
    text = parts[1].replace("_", " ").title() if len(parts) > 1 else dir_name
    return f"{text} ({num})" if num.isdigit() else text


def refresh_library_strategies() -> dict[str, dict[str, Any]]:
    """强制重新扫描策略库并返回最新注册表。"""
    _SIMPLE_YAML_CACHE.clear()
    return discover_library_strategies()


# ─── 公共查询函数 ─────────────────────────────────────────────────────────────


def get_library_strategy(key: str) -> type | None:
    """通过目录名获取策略类，如 ``get_library_strategy("002_dual_ma")``。"""
    if not LIBRARY_REGISTRY:
        discover_library_strategies()
    entry = LIBRARY_REGISTRY.get(key)
    return entry["class"] if entry else None


def get_library_strategy_list() -> list[dict[str, Any]]:
    """返回策略库列表（用于 API 响应，不含 class/source 字段）。"""
    if not LIBRARY_REGISTRY:
        discover_library_strategies()
    return [
        {
            "id": key,
            "name": info["name"],
            "description": info["description"],
            "params": info["params"],
            "category": info["category"],
            "indicators": info.get("indicators", []),
            "readme": info.get("readme", ""),
            "runtime_type": info.get("runtime_type", "standard"),
            "asset_scope": info.get("asset_scope", "general"),
            "requires_special_data": info.get("requires_special_data", False),
            "data_profile": info.get("data_profile", "ohlcv"),
            "required_columns": info.get("required_columns", ["open", "high", "low", "close", "volume"]),
            "source": "library",
        }
        for key, info in LIBRARY_REGISTRY.items()
        if info.get("class") is not None  # 只返回可运行的策略
    ]


def get_library_strategy_code(key: str) -> str | None:
    """返回策略完整源码文本，用于前端代码预览。"""
    if not LIBRARY_REGISTRY or key not in LIBRARY_REGISTRY:
        discover_library_strategies()
    entry = LIBRARY_REGISTRY.get(key)
    if not entry:
        logger.warning("library strategy not found when reading code: %s", key)
        return None

    source_path_raw = entry.get("source")
    if not source_path_raw:
        logger.warning("library strategy source path missing: %s", key)
        return None

    source_path = Path(source_path_raw)
    if not source_path.is_absolute():
        source_path = (_LIB_DIR / key / source_path).resolve()

    if not source_path.exists():
        logger.warning("library strategy source path missing on disk: %s -> %s", key, source_path)
        return None

    code = source_path.read_text(encoding="utf-8", errors="ignore")
    if not code.strip():
        logger.warning("library strategy source file empty: %s -> %s", key, source_path)
        return None
    return code


# 模块导入时自动扫描
discover_library_strategies()
