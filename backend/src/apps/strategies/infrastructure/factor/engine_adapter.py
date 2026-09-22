"""
因子服务 — 因子引擎适配层
==========================
从 factor_service.py 提取的引擎获取、元数据缓存、数据构建逻辑。
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from backend.src.apps.strategies.infrastructure.factor.utils import safe_float

logger = logging.getLogger(__name__)


def get_factor_engine_and_api(source: str | None = None):
    """获取 factor_engine 的 compute_factor / get_kline_data 能力 + DataAPI。

    替代旧的 `easyxt_core.factor_analysis.get_engine()`：
      - get_kline_data → DataAPI.fetch_ohlcv
      - compute_factor → factor_engine.generate.BUILTIN_FACTOR_REGISTRY + FormulaEngine
    """
    from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI
    from backend.src.apps.strategies.infrastructure.factor_engine.generate import BUILTIN_FACTOR_REGISTRY

    api = DataAPI(prefer_source=source)

    class _FactorEngineShim:
        """兼容旧 FactorAnalysisEngine 接口的薄封装，底层走 factor_engine + DataAPI。"""

        def __init__(self, data_api: DataAPI) -> None:
            self._api = data_api

        def get_kline_data(self, symbol: str, period: str = "1d", count: int = 250) -> pd.DataFrame:
            return self._api.fetch_ohlcv(symbol, period=period, count=count, asset_type="stock")

        def compute_factor(self, df: pd.DataFrame, factor_name: str) -> pd.Series | None:
            if df is None or df.empty:
                return None
            name = (factor_name or "").strip().lower()

            # ① 优先从统一因子注册表查找
            try:
                from backend.src.apps.strategies.infrastructure.factors import get_unified_registry

                result = get_unified_registry().compute(factor_name, df)
                if isinstance(result, pd.Series):
                    return result.astype(float)
            except Exception as e:
                logger.debug("[FactorEngineShim] 统一注册表因子 %s 计算失败: %s", name, e)

            # ② 优先从 factor_engine 内置注册表查找
            if name in BUILTIN_FACTOR_REGISTRY:
                try:
                    factor_cls = BUILTIN_FACTOR_REGISTRY[name]
                    instance = factor_cls()
                    series = instance.compute(df)
                    if isinstance(series, pd.Series):
                        return series.astype(float)
                except Exception as e:
                    logger.warning("[FactorEngineShim] 内置因子 %s 计算失败: %s", name, e)

            # ③ 查用户自定义因子（factor_definitions 表）
            try:
                from backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine import (
                    FormulaEngine,
                )
                from backend.src.apps.strategies.infrastructure.factor_engine.models.factor_definition import (
                    FactorDefinition,
                )
                from backend.src.db.engine import get_sync_session

                with get_sync_session() as session:
                    row = session.query(FactorDefinition).filter(FactorDefinition.name == factor_name).first()
                    if row is None:
                        row = session.query(FactorDefinition).filter(FactorDefinition.name == name).first()
                    if row is not None:
                        code_type = row.code_type or "公式"
                        code = row.code or ""
                        if code_type == "公式" and code:
                            engine = FormulaEngine()
                            series = engine.eval(df, code, factor_name=name)
                            if isinstance(series, pd.Series):
                                return series.astype(float)
                        elif code_type == "Python" and code:
                            from backend.src.apps.strategies.infrastructure.factor.executor import exec_python_factor

                            series = exec_python_factor(code, df)
                            if isinstance(series, pd.Series):
                                return series.astype(float)
            except Exception as e:
                logger.debug("[FactorEngineShim] 用户因子 %s 查询/执行失败: %s", name, e)

            # ④ 回退到 alphalens_engine 内置因子
            from backend.src.apps.backtest.infrastructure.alphalens_engine import compute_builtin_factor

            try:
                series = compute_builtin_factor(df, factor_name)
                if isinstance(series, pd.Series):
                    return series.astype(float)
            except Exception as e:
                logger.warning("[FactorEngineShim] alphalens 内置因子 %s 计算失败: %s", name, e)

            return None

        def get_factor_catalog(self) -> list[dict[str, Any]]:
            """返回因子目录。优先使用统一注册表，回退到旧三源合并。"""
            # ① 尝试从统一注册表获取
            try:
                from backend.src.apps.strategies.infrastructure.factors import get_unified_registry

                unified = get_unified_registry()
                unified.discover()
                if unified._meta:
                    return unified.get_catalog()
            except Exception as e:
                logger.debug("[FactorEngineShim] 统一注册表获取失败，回退旧逻辑: %s", e)

            # ② 回退：旧三源合并
            from backend.src.apps.backtest.infrastructure.alphalens_engine import get_builtin_factor_catalog

            catalog: list[dict[str, Any]] = []

            for name, cls in BUILTIN_FACTOR_REGISTRY.items():
                catalog.append(
                    {
                        "value": name,
                        "label": getattr(cls, "description", name) or name,
                        "description": getattr(cls, "description", "") or "",
                        "category": getattr(cls, "category", "custom") or "custom",
                        "implemented": True,
                    }
                )

            alpha_catalog = get_builtin_factor_catalog()
            seen_values = {item["value"] for item in catalog}
            for item in alpha_catalog:
                if item.get("value") not in seen_values:
                    catalog.append(item)
                    seen_values.add(item.get("value", ""))

            # alpha_factors 注册表
            try:
                _alpha_meta = _get_alpha_meta_cached()
                if _alpha_meta is not None:
                    _alpha101_impl, _alpha191_impl, _all_meta = _alpha_meta
                    for key, meta in _all_meta.items():
                        if key not in seen_values:
                            num = int(key.replace("alpha", "")) if key.startswith("alpha") else 0
                            if 1 <= num <= 10:
                                impl = True
                            elif 11 <= num <= 101:
                                impl = _alpha101_impl
                            elif 102 <= num <= 191:
                                impl = _alpha191_impl
                            else:
                                impl = False
                            catalog.append(
                                {
                                    "value": key,
                                    "label": meta.get("name", key),
                                    "description": meta.get("description", meta.get("logic", "")),
                                    "category": meta.get("category", "mixed"),
                                    "formula": meta.get("formula", ""),
                                    "implemented": impl,
                                }
                            )
                            seen_values.add(key)
            except Exception as e:
                logger.debug("[FactorEngineShim] alpha_factors 元数据加载失败: %s", e)

            return catalog

    return _FactorEngineShim(api)


# ── Alpha 因子元数据缓存 ──

_alpha_meta_cache: tuple | None = None


def _get_alpha_meta_cached() -> tuple | None:
    """懒加载 + 缓存 Alpha101/191 元数据。"""
    global _alpha_meta_cache
    if _alpha_meta_cache is not None:
        return _alpha_meta_cache

    try:
        import importlib.util
        from pathlib import Path

        _base = Path(__file__).resolve().parent.parent.parent / "easyxt_core" / "alpha_factors"
        spec = importlib.util.spec_from_file_location("factor_metadata_lazy", str(_base / "factor_metadata.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _alpha_meta_cache = (False, False, mod.ALL_FACTORS_METADATA)
        return _alpha_meta_cache
    except Exception as e:
        logger.debug("[_get_alpha_meta_cached] 加载失败: %s", e)
        return None


def build_prices_and_factors(
    factor_engine: Any,
    symbols: list[str],
    period: str,
    count: int,
    factor_name: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """从一批 symbols 拉取 K 线并计算因子，返回 (prices, factors, valid_symbols)."""
    prices: list[dict[str, Any]] = []
    factors: list[dict[str, Any]] = []
    valid_symbols: list[str] = []

    for sym in symbols:
        try:
            df = factor_engine.get_kline_data(sym, period, count)
            if df is None or df.empty:
                continue
            fac = factor_engine.compute_factor(df, factor_name)
            if fac is None:
                continue

            for _, row in df.iterrows():
                date_str = str(row.get("date", ""))
                close_val = row.get("close")
                if not date_str or close_val is None:
                    continue
                close_num = safe_float(close_val)
                if close_num is not None:
                    prices.append({"date": date_str, "asset": sym, "close": close_num})

            for idx, _ in enumerate(df.iterrows()):
                date_str = str(df.iloc[idx].get("date", ""))
                fac_val = fac.iloc[idx] if idx < len(fac) else None
                fac_num = safe_float(fac_val)
                if not date_str or fac_num is None:
                    continue
                factors.append({"date": date_str, "asset": sym, "factor": fac_num})

            valid_symbols.append(sym)
        except Exception as e:
            logger.debug("[FactorService] 标的 %s 数据获取失败: %s", sym, e)
            continue

    return prices, factors, valid_symbols
