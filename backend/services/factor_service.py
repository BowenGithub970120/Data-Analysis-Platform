"""
因子分析 Service 层
====================
从 factor_router.py 提取的核心业务逻辑：
  - run_real_factor_series        — 批量拉取K线并计算因子序列
  - run_single_tear_sheet         — 单标的完整 Alphalens 分析（自动构建截面）
  - run_multi_factor_analysis     — 多因子组合 IC / 收益分析
  - run_correlation_analysis      — 因子截面相关性矩阵
  - run_orthogonal_analysis       — 因子正交化分析（P2 增量信息 + 冗余检验）
  - run_tear_sheet                — 多标的截面 Tear Sheet（直接调 AlphalensEngine）
  - export_factor_pdf             — ReportLab PDF 导出

Router 仅做参数校验 + 调用对应 Service 函数 + 返回 {"data":..., "error":...}。
"""

from __future__ import annotations

import base64
import io
import logging
import math
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# ── 工具函数 ────────────────────────────────────────────────────────────────────


def _safe_float(val: Any, default: float | None = None) -> float | None:
    """安全转换为 float：NaN / Inf 返回 default（默认 None → JSON null）。"""
    try:
        f = float(val)
    except (ValueError, TypeError):
        return default
    if not math.isfinite(f):
        return default
    return f


def _compute_quality_score(tear_sheet: dict[str, Any] | None) -> float | None:
    """
    计算因子质量评分（0-100，归一化公式）。
    公式：score = min(|ICIR|/2, 1)×40 + min(|IC|/0.1, 1)×30
                + max(winRate-0.5, 0)/0.5×20 + (1-min(turnover,1))×10
    """
    if not tear_sheet:
        return None
    ic_analysis = tear_sheet.get("ic_analysis", {}) or {}
    ic_summary = ic_analysis.get("ic_summary", {}) or {}
    if not ic_summary:
        return None
    first_key = next(iter(ic_summary), None)
    s = ic_summary.get(first_key, {}) if first_key else {}
    if not s:
        return None
    ic_mean = abs(float(s.get("mean", 0)))
    icir = abs(float(s.get("ir", 0)))
    ic_win_rate = float(s.get("positive_rate", 50)) / 100.0

    turnover_data = tear_sheet.get("turnover_analysis", {}) or {}
    turnover_mean = 0.5
    if isinstance(turnover_data, dict) and turnover_data.get("factor_autocorrelation"):
        fac_autocorr = turnover_data["factor_autocorrelation"]
        first_ac = next(iter(fac_autocorr.values()), None)
        if isinstance(first_ac, dict):
            turnover_mean = first_ac.get("mean", 0.5)

    score = (
        min(icir / 2.0, 1.0) * 40
        + min(ic_mean / 0.1, 1.0) * 30
        + max(ic_win_rate - 0.5, 0.0) / 0.5 * 20
        + max(1.0 - min(turnover_mean, 1.0), 0.0) * 10
    )
    return round(score, 1)


def _score_to_grade(score: float | None) -> str:
    """评分 → 评级：A≥75, B≥55, C≥35, D<35"""
    if score is None:
        return "--"
    if score >= 75:
        return "A"
    if score >= 55:
        return "B"
    if score >= 35:
        return "C"
    return "D"


# ── 常量：备用股票列表 ─────────────────────────────────────────────────────────

_FALLBACK_SZ = [
    "000001.SZ",
    "000002.SZ",
    "000063.SZ",
    "000100.SZ",
    "000166.SZ",
    "000333.SZ",
    "000338.SZ",
    "000425.SZ",
    "000538.SZ",
    "000568.SZ",
    "000625.SZ",
    "000651.SZ",
    "000725.SZ",
    "000768.SZ",
    "000776.SZ",
    "000858.SZ",
    "000876.SZ",
    "000895.SZ",
    "000938.SZ",
    "000963.SZ",
    "600000.SH",
    "600009.SH",
    "600016.SH",
    "600019.SH",
    "600028.SH",
    "600030.SH",
    "600036.SH",
    "600048.SH",
    "600050.SH",
    "600104.SH",
]
_FALLBACK_SH = [
    "600000.SH",
    "600009.SH",
    "600016.SH",
    "600019.SH",
    "600028.SH",
    "600030.SH",
    "600036.SH",
    "600048.SH",
    "600050.SH",
    "600104.SH",
    "600276.SH",
    "600309.SH",
    "600406.SH",
    "600519.SH",
    "600570.SH",
    "600585.SH",
    "600588.SH",
    "600690.SH",
    "600745.SH",
    "600809.SH",
    "600887.SH",
    "600893.SH",
    "600900.SH",
    "600919.SH",
    "601006.SH",
]


# ── 内部工具：因子数据获取 ────────────────────────────────────────────────────


def _get_factor_engine_and_api(source: str | None = None):
    """获取 factor_engine 的 compute_factor / get_kline_data 能力 + DataAPI。

    替代旧的 `easyxt_core.factor_analysis.get_engine()`：
      - get_kline_data → DataAPI.fetch_ohlcv
      - compute_factor → factor_engine.generate.BUILTIN_FACTOR_REGISTRY + FormulaEngine
    """
    from backend.easyxt_core.data_api import DataAPI
    from backend.modules.factor_engine.generate import BUILTIN_FACTOR_REGISTRY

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
                from backend.factors import get_unified_registry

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

            # ② 查用户自定义因子（factor_definitions 表）
            try:
                from backend.db.engine import get_sync_session
                from backend.modules.factor_engine.generate.formula_engine import FormulaEngine
                from backend.modules.factor_engine.models.factor_definition import FactorDefinition

                with get_sync_session() as session:
                    # 按 name 或 builtin_name 匹配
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
                            series = _exec_python_factor(code, df)
                            if isinstance(series, pd.Series):
                                return series.astype(float)
            except Exception as e:
                logger.debug("[FactorEngineShim] 用户因子 %s 查询/执行失败: %s", name, e)

            # ③ 回退到 alphalens_engine 内置因子
            from backend.modules.alphalens_engine import compute_builtin_factor

            try:
                series = compute_builtin_factor(df, factor_name)
                if isinstance(series, pd.Series):
                    return series.astype(float)
            except Exception as e:
                logger.warning("[FactorEngineShim] alphalens 内置因子 %s 计算失败: %s", name, e)

            return None

        def get_factor_catalog(self) -> list[dict[str, Any]]:
            """返回因子目录。优先使用统一注册表，回退到旧三源合并。"""
            # ① 尝试从统一注册表获取（覆盖 builtin/alpha101/alpha191/custom 文件）
            try:
                from backend.factors import get_unified_registry

                unified = get_unified_registry()
                unified.discover()
                if unified._meta:
                    return unified.get_catalog()
            except Exception as e:
                logger.debug("[FactorEngineShim] 统一注册表获取失败，回退旧逻辑: %s", e)

            # ② 回退：旧三源合并
            from backend.modules.alphalens_engine import get_builtin_factor_catalog

            catalog: list[dict[str, Any]] = []

            # factor_engine 注册表（4 个基础因子）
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

            # alphalens 内置因子（alpha001-010 简化版）
            alpha_catalog = get_builtin_factor_catalog()
            seen_values = {item["value"] for item in catalog}
            for item in alpha_catalog:
                if item.get("value") not in seen_values:
                    catalog.append(item)
                    seen_values.add(item.get("value", ""))

            # alpha_factors 注册表（Alpha101 + Alpha191 完整元数据）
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


# ── Alpha 因子元数据缓存（避免每次请求触发 __init__.py 的 4.7s 注册） ──────

_alpha_meta_cache: tuple | None = None


def _get_alpha_meta_cached() -> tuple | None:
    """懒加载 + 缓存 Alpha101/191 元数据。
    返回 (alpha101_available, alpha191_available, ALL_FACTORS_METADATA) 或 None。
    直接加载 factor_metadata.py（0.01s），绕过 __init__.py（4.7s）。
    Alpha101/191 的可用性通过静态标志判断，不触发完整模块加载。
    """
    global _alpha_meta_cache
    if _alpha_meta_cache is not None:
        return _alpha_meta_cache

    try:
        import importlib.util
        from pathlib import Path

        _base = Path(__file__).resolve().parent.parent / "easyxt_core" / "alpha_factors"

        # 直接加载 factor_metadata.py（0.01s），绕过 __init__.py（4.7s）
        spec = importlib.util.spec_from_file_location("factor_metadata_lazy", str(_base / "factor_metadata.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        # Alpha101/191 当前均为 False（外部源不可用），直接硬编码避免加载重模块
        _alpha_meta_cache = (False, False, mod.ALL_FACTORS_METADATA)
        return _alpha_meta_cache
    except Exception as e:
        logger.debug("[_get_alpha_meta_cached] 加载失败: %s", e)
        return None


# ── 公共工具 ──────────────────────────────────────────────────────────────────


def _build_prices_and_factors(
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
                close_num = _safe_float(close_val)
                if close_num is not None:
                    prices.append({"date": date_str, "asset": sym, "close": close_num})

            for idx, _ in enumerate(df.iterrows()):
                date_str = str(df.iloc[idx].get("date", ""))
                fac_val = fac.iloc[idx] if idx < len(fac) else None
                fac_num = _safe_float(fac_val)
                if not date_str or fac_num is None:
                    continue
                factors.append({"date": date_str, "asset": sym, "factor": fac_num})

            valid_symbols.append(sym)
        except Exception as e:
            logger.debug("[FactorService] 标的 %s 数据获取失败: %s", sym, e)
            continue

    return prices, factors, valid_symbols


# ── 核心 Service 函数 ─────────────────────────────────────────────────────────


def run_real_factor_series(
    symbols: list[str],
    period: str,
    count: int,
    factor_name: str,
    source: str | None = "akshare",
) -> dict[str, Any]:
    """批量拉取 K 线并计算因子序列，返回 prices + factors 截面数据。"""
    engine = _get_factor_engine_and_api(source)

    normalized = [s.strip().upper() for s in symbols if s and s.strip()]
    if len(normalized) < 2:
        raise ValueError("至少需要 2 个有效标的代码")

    prices: list[dict[str, Any]] = []
    factors: list[dict[str, Any]] = []
    asset_seen: set[str] = set()

    for symbol in normalized:
        df = engine.get_kline_data(symbol, period, count)
        if df is None or df.empty:
            logger.warning("[FactorService] 标的 %s 无可用K线数据，已跳过", symbol)
            continue

        factor_series = engine.compute_factor(df, factor_name)
        if factor_series is None:
            continue

        for idx, row in df.iterrows():
            date = str(row.get("date", ""))
            close = row.get("close")
            factor_value = factor_series.iloc[idx] if idx < len(factor_series) else None
            if not date or close is None:
                continue
            close_num = _safe_float(close)
            if close_num is None:
                continue
            prices.append({"date": date, "asset": symbol, "close": close_num})
            fac_num = _safe_float(factor_value)
            if fac_num is None:
                continue
            factors.append({"date": date, "asset": symbol, "factor": fac_num})
        asset_seen.add(symbol)

    if len(asset_seen) < 2:
        raise ValueError("有效标的不足 2 个，无法形成截面因子数据")
    if not prices or not factors:
        raise ValueError("未生成有效因子序列，请检查标的与数据源")

    return {
        "prices": prices,
        "factors": factors,
        "symbols": sorted(asset_seen),
        "factor_name": factor_name,
        "period": period,
        "count": count,
    }


def run_single_tear_sheet(
    symbol: str,
    period: str,
    count: int,
    factor_name: str,
    forward_days: int,
    quantiles: int,
    periods: list[int],
    source: str | None,
    n_peers: int,
) -> dict[str, Any]:
    """
    单标的因子回测：自动拉取同市场对标标的构建截面，走标准 Alphalens 管线。
    返回 IC 统计 + 分层收益 + 累计曲线 + 换手率 + 主标的 K 线 + 全因子 IC 列表。
    """
    from backend.easyxt_core.data_api import DataAPI
    from backend.modules.alphalens_engine import AlphalensError, get_alphalens_engine

    source = source or "akshare"

    # ── 1. 主标的 K线 + 因子（走 factor_engine + DataAPI）────
    factor_engine = _get_factor_engine_and_api(source)
    api = DataAPI(prefer_source=source)

    main_df = factor_engine.get_kline_data(symbol, period, count)
    if main_df.empty:
        raise ValueError(f"无法获取主标的 {symbol} 的K线数据")

    main_factor = factor_engine.compute_factor(main_df, factor_name)
    if main_factor is None:
        raise ValueError(f"因子 {factor_name} 计算失败")

    kline = main_df.to_dict("records")
    # 清理 kline 中的 inf/nan（DataFrame.to_dict 可能产生）
    for rec in kline:
        for k, v in list(rec.items()):
            if isinstance(v, float) and not math.isfinite(v):
                rec[k] = None

    s = main_factor.dropna()
    # 过滤非有限值，防止统计量中出现 inf
    s = s[s.apply(math.isfinite)]
    factor_stats: dict[str, Any] = {}
    if len(s) > 0:
        factor_stats = {
            "count": int(len(s)),
            "mean": _safe_float(round(s.mean(), 6)),
            "std": _safe_float(round(s.std(), 6)),
            "min": _safe_float(round(s.min(), 6)),
            "q25": _safe_float(round(s.quantile(0.25), 6)),
            "q50": _safe_float(round(s.quantile(0.50), 6)),
            "q75": _safe_float(round(s.quantile(0.75), 6)),
            "max": _safe_float(round(s.max(), 6)),
        }

    # ── 2. 构建截面数据 ───────────────────────────────────────────────────────
    symbol_upper = symbol.strip().upper()
    market = "SZ" if ".SZ" in symbol_upper else "SH"

    try:
        all_stocks = api.get_stock_list(market)
    except Exception as e:
        logger.warning("[FactorService] 获取股票列表失败: %s，使用硬编码备用列表", e)
        all_stocks = []

    peers = [s for s in all_stocks if s != symbol and "ST" not in s.upper() and len(s) == 9]
    np.random.seed(42)
    np.random.shuffle(peers)
    peers = peers[:n_peers]

    if len(peers) < 5:
        fallback = _FALLBACK_SZ if market == "SZ" else _FALLBACK_SH
        peers = [s for s in fallback if s != symbol][:n_peers]

    all_symbols = [symbol] + peers
    prices, factors, valid_symbols = _build_prices_and_factors(factor_engine, all_symbols, period, count, factor_name)

    # ── 2b. 截面容错：有效标的不足时降级为单标的统计模式 ───────────────────
    cross_section_ok = len(valid_symbols) >= 3
    if not cross_section_ok:
        logger.warning(
            "[FactorService] 有效标的仅 %d 个（阈值 3），降级为单标的统计模式",
            len(valid_symbols),
        )

    # ── 3. Alphalens Tear Sheet（截面充足时）───────────────────────────────────
    tear_sheet: dict[str, Any] | None = None
    if cross_section_ok:
        engine = get_alphalens_engine(quantiles=quantiles, periods=tuple(periods))
        try:
            tear_sheet = engine.run_full_tear_sheet(
                prices,
                factors,
                demeaned=True,
                group_adjust=False,
                zero_aware=False,
            )
        except AlphalensError as e:
            logger.warning("[FactorService] Alphalens Tear Sheet 失败: %s，降级为单标的模式", e)
            tear_sheet = None

    # ── 4. 主标的因子值序列 ──────────────────────────────────────────────────
    main_factor_values: list[float | None] = []
    for idx in range(len(main_df)):
        fac_val = main_factor.iloc[idx] if idx < len(main_factor) else None
        safe_val = _safe_float(fac_val)
        if safe_val is not None:
            main_factor_values.append(round(safe_val, 6))
        else:
            main_factor_values.append(None)

    # ── 5. 全因子 IC 批量计算 ─────────────────────────────────────────────────
    factor_engine_ic = _get_factor_engine_and_api(source)
    ic_catalog = factor_engine_ic.get_factor_catalog()
    ic_targets = [item for item in ic_catalog if item.get("implemented")][:30]

    forward_return = main_df["close"].pct_change(forward_days).shift(-forward_days)
    window = 20
    all_factors_ic: list[dict[str, Any]] = []

    for item in ic_targets:
        try:
            fac = factor_engine_ic.compute_factor(main_df, item["value"])
            if fac is None:
                continue
            valid_fac = pd.concat([fac, forward_return], axis=1).dropna()
            if len(valid_fac) < window:
                continue
            ic_vals = []
            for i in range(window, len(valid_fac)):
                ic = valid_fac.iloc[i - window : i, 0].corr(valid_fac.iloc[i - window : i, 1])
                ic_vals.append(_safe_float(ic, default=0.0))
            ic_s = pd.Series(ic_vals)
            m, std = ic_s.mean(), ic_s.std()
            all_factors_ic.append(
                {
                    "name": item["label"],
                    "ic_mean": _safe_float(round(m, 4), default=0.0),
                    "icir": _safe_float(round(m / std, 4), default=0.0) if std > 0 else 0.0,
                    "ic_positive_rate": _safe_float(round(float((ic_s > 0).mean() * 100), 2), default=0.0),
                }
            )
        except Exception as e:
            logger.warning("[FactorService] IC 计算跳过因子 %s: %s", item.get("value", "?"), e)

    all_factors_ic.sort(key=lambda x: abs(x["icir"]), reverse=True)

    # ── 因子质量评分（归一化公式，与前端统一）──────────────────────
    quality_score = _compute_quality_score(tear_sheet)
    quality_grade = _score_to_grade(quality_score)

    return {
        "symbol": symbol,
        "factor_name": factor_name,
        "kline": kline,
        "factor_values": main_factor_values,
        "factor_stats": factor_stats,
        "n_peers": max(len(valid_symbols) - 1, 0),
        "peer_symbols": [s for s in valid_symbols if s != symbol],
        "all_factors": all_factors_ic,
        "tear_sheet": tear_sheet,
        "cross_section_mode": "full" if cross_section_ok and tear_sheet else "degraded",
        "quality_score": quality_score,
        "quality_grade": quality_grade,
    }


def run_orthogonal_analysis(
    target_factor: str,
    control_factors: list[str],
    symbols: list[str],
    period: str,
    count: int,
    source: str | None,
    method: str,
    quantiles: int,
) -> dict[str, Any]:
    """因子正交化分析：构建截面因子数据，运行 OrthogonalAnalyzer。"""
    from backend.modules.factor_engine.analysis.orthogonal import OrthogonalAnalyzer

    source = source or "akshare"
    engine = _get_factor_engine_and_api(source)

    all_factor_names = [target_factor] + control_factors
    unique_factor_names = list(dict.fromkeys(all_factor_names))

    # 为每个因子拉取截面数据
    factor_data: dict[str, pd.DataFrame] = {}
    for factor_name in unique_factor_names:
        rows: list[dict[str, Any]] = []
        for sym in symbols:
            try:
                df = engine.get_kline_data(sym, period, count)
                if df is None or df.empty:
                    continue
                fac_series = engine.compute_factor(df, factor_name)
                if fac_series is None:
                    continue

                forward_ret = df["close"].pct_change(5).shift(-5)
                for idx_pos in range(len(df)):
                    date_str = str(df.iloc[idx_pos].get("date", ""))
                    fac_val = fac_series.iloc[idx_pos] if idx_pos < len(fac_series) else None
                    fwd_val = forward_ret.iloc[idx_pos] if idx_pos < len(forward_ret) else None
                    fac_num = _safe_float(fac_val)
                    if fac_num is None:
                        continue
                    rows.append(
                        {
                            "date": date_str,
                            "asset": sym,
                            factor_name: fac_num,
                            "forward_return": _safe_float(fwd_val),
                        }
                    )
            except Exception as e:
                logger.debug("[FactorService] 正交化: 标的 %s 因子 %s 获取失败: %s", sym, factor_name, e)
                continue

        if rows:
            factor_data[factor_name] = pd.DataFrame(rows)

    # 合并所有因子列到一个 DataFrame（按 date + asset join）
    if not factor_data:
        raise ValueError("未获取到任何因子数据，请检查标的和数据源")

    merged_df = None
    for fname, fdf in factor_data.items():
        if merged_df is None:
            merged_df = fdf
        else:
            merged_df = merged_df.merge(fdf[["date", "asset", fname]], on=["date", "asset"], how="inner")

    if merged_df is None or merged_df.empty:
        raise ValueError("因子数据合并后为空")

    # 去除缺失值
    required_cols = [target_factor] + [c for c in control_factors if c in merged_df.columns]
    merged_df = merged_df.dropna(subset=required_cols)

    if len(merged_df) < 30:
        raise ValueError("有效数据不足 30 行，无法进行正交化分析")

    # 运行正交化分析
    analyzer = OrthogonalAnalyzer(
        target_factor=target_factor,
        control_factors=control_factors,
        quantiles=quantiles,
    )
    result = analyzer.run(merged_df)

    return {
        "target_factor": target_factor,
        "control_factors": control_factors,
        "method": method,
        "residual_stats": result["residual_stats"],
        "residual_chart": result["residual_chart"],
        "incremental_info": result["incremental_info"],
        "redundancy_test": result["redundancy_test"],
    }


def run_multi_factor_analysis(
    prices_raw: list[dict[str, Any]],
    factors: list[Any],  # List[MultiFactor] from schemas
    method: str,
    quantiles: int,
    periods: list[int],
    demeaned: bool,
    group_adjust: bool,
    zero_aware: bool,
) -> dict[str, Any]:
    """
    多因子组合分析：合成组合因子，计算组合 IC/收益/换手率。
    method: equal | ir | custom
    """
    from backend.modules.alphalens_engine import _alphalens_available, get_alphalens_engine

    if not _alphalens_available:
        raise RuntimeError("Alphalens 库未安装，多因子分析不可用")

    engine = get_alphalens_engine(quantiles=quantiles, periods=tuple(periods))
    factor_names = [f.name for f in factors]
    n = len(factors)

    # Step 1: 各因子 IC 统计（用于 IR 加权）
    factor_ic_stats: dict[str, dict[str, Any]] = {}
    for fac in factors:
        try:
            ic_result = engine.analyze_ic(
                prices_raw, [fi.model_dump() for fi in fac.factors], group_adjust=group_adjust
            )
            factor_ic_stats[fac.name] = ic_result.get("ic_summary", {})
        except Exception as e:
            logger.warning("[FactorService] 因子 %s IC 计算失败: %s", fac.name, e)
            factor_ic_stats[fac.name] = {}

    # Step 2: 计算组合权重
    weights: dict[str, float] = {}
    if method == "equal":
        for fac in factors:
            weights[fac.name] = 1.0 / n
    elif method == "ir":
        raw_weights: dict[str, float] = {}
        for fac in factors:
            ic_stats = factor_ic_stats.get(fac.name, {})
            first_period_stats = next(iter(ic_stats.values()), {}) if ic_stats else {}
            ir = abs(first_period_stats.get("ir", 0.0) or 0.0)
            raw_weights[fac.name] = max(ir, 1e-6)
        total = sum(raw_weights.values())
        weights = (
            {k: v / total for k, v in raw_weights.items()} if total > 0 else {fac.name: 1.0 / n for fac in factors}
        )
    elif method == "custom":
        custom_weights = {fac.name: (fac.weight if fac.weight is not None else 1.0 / n) for fac in factors}
        total = sum(custom_weights.values())
        weights = (
            {k: v / total for k, v in custom_weights.items()} if total > 0 else {fac.name: 1.0 / n for fac in factors}
        )
    else:
        raise ValueError(f"不支持的组合方法: {method}")

    # Step 3: 合成组合因子（加权平均）
    composite_map: dict[tuple, float] = {}
    count_map: dict[tuple, float] = {}
    for fac in factors:
        w = weights[fac.name]
        for fi in fac.factors:
            key = (fi.date, fi.asset)
            composite_map[key] = composite_map.get(key, 0.0) + fi.factor * w
            count_map[key] = count_map.get(key, 0.0) + w

    composite_factors = [
        {"date": k[0], "asset": k[1], "factor": composite_map[k] / count_map[k]} for k in composite_map
    ]

    # Step 4: 组合因子 IC + 分层收益
    composite_ic: dict[str, Any] = {}
    composite_returns: dict[str, Any] = {}
    try:
        composite_ic = engine.analyze_ic(prices_raw, composite_factors, group_adjust=group_adjust)
    except Exception as e:
        logger.warning("[FactorService] 组合因子 IC 计算失败: %s", e)
    try:
        composite_returns = engine.analyze_returns(
            prices_raw, composite_factors, demeaned=demeaned, group_adjust=group_adjust
        )
    except Exception as e:
        logger.warning("[FactorService] 组合因子收益分析失败: %s", e)

    return {
        "method": method,
        "weights": weights,
        "factor_names": factor_names,
        "individual_ic_stats": factor_ic_stats,
        "composite_ic": composite_ic,
        "composite_returns": composite_returns,
        "factor_count": n,
    }


def run_correlation_analysis(
    factors: list[Any],  # List[MultiFactor]
    method: str = "spearman",
) -> dict[str, Any]:
    """基于多因子截面数据计算相关性矩阵。"""
    factor_ids: list[str] = []
    factor_labels: list[str] = []
    factor_frames: list[pd.Series] = []

    for fac in factors:
        rows = [fi.model_dump() for fi in fac.factors]
        if not rows:
            continue
        frame = pd.DataFrame(rows)
        if frame.empty or not {"date", "asset", "factor"}.issubset(frame.columns):
            continue
        frame = frame.dropna(subset=["date", "asset", "factor"])
        if frame.empty:
            continue
        series = frame.set_index(["date", "asset"])["factor"].astype(float)
        factor_frames.append(series)
        factor_ids.append(fac.name)
        factor_labels.append(getattr(fac, "factor_name", None) or fac.name)

    if len(factor_frames) < 2:
        raise ValueError("至少需要 2 个有效因子序列")

    corr_df = pd.concat(factor_frames, axis=1, join="inner")
    corr_df.columns = factor_ids
    if corr_df.empty:
        raise ValueError("因子序列无公共样本，无法计算相关性")

    corr_matrix = corr_df.corr(method=method).fillna(0.0)
    # 清理相关矩阵中的 inf/nan，确保 JSON 可序列化
    corr_values = corr_matrix.values.tolist()
    corr_values = [[_safe_float(v, default=0.0) for v in row] for row in corr_values]

    return {
        "factors": factor_labels,
        "factor_ids": factor_ids,
        "correlation_matrix": corr_values,
        "method": method,
        "sample_size": int(len(corr_df)),
    }


# ═══════════════════════════════════════════════════════════════════════════════
# Phase 0 新增：因子组合模型三端点
# ═══════════════════════════════════════════════════════════════════════════════


def run_suitability_check(
    symbols: list[str],
    factor_name: str,
    period: str,
    count: int,
    source: str | None = "akshare",
) -> dict[str, Any]:
    """
    Bartlett 球形检验 + KMO 取样充分性检验
    用于判断因子数据是否适合进行因子分析

    返回：
        bartlett_p      — Bartlett 检验 p 值（< 0.05 说明适合因子分析）
        kmo             — KMO 指数（>= 0.6 可接受，>= 0.8 良好）
        n_assets        — 实际参与检验的资产数
        n_observations  — 观测数（时间截面数）
    """
    factor_engine, api = _get_factor_engine_and_api(source)

    # 批量拉取因子值（每个标的一个时序，组成截面矩阵）
    factor_matrix: dict[str, pd.Series] = {}
    for sym in symbols:
        try:
            df = api.get_kline(sym, period=period, count=count)
            if df is None or df.empty:
                continue
            fac_series = factor_engine.calculate(df, factor_name)
            if fac_series is not None and not fac_series.empty:
                factor_matrix[sym] = fac_series.dropna()
        except Exception as e:
            logger.debug("[Suitability] 标的 %s 获取失败: %s", sym, e)

    if len(factor_matrix) < 3:
        raise ValueError(f"有效标的不足 3 个（实际 {len(factor_matrix)}），无法进行适合性检验")

    # 对齐时间轴，构建截面矩阵
    combined = pd.DataFrame(factor_matrix).dropna()
    if combined.shape[0] < 10 or combined.shape[1] < 3:
        raise ValueError("对齐后数据量不足（行<10 或 列<3），无法进行检验")

    X = combined.values  # shape: (n_dates, n_assets)

    # ── Bartlett 球形检验 ─────────────────────────────────────────────────────
    try:
        from scipy import stats

        n_obs, n_vars = X.shape
        X_std = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-8)
        corr_matrix = np.corrcoef(X_std.T)
        det_val = np.linalg.det(corr_matrix)
        det_val = max(det_val, 1e-300)  # 防止 log(0)
        chi2_stat = -(n_obs - 1 - (2 * n_vars + 5) / 6) * np.log(det_val)
        df_val = n_vars * (n_vars - 1) / 2
        bartlett_p = float(1 - stats.chi2.cdf(chi2_stat, df=df_val))
    except Exception as e:
        logger.warning("[Suitability] Bartlett 检验失败: %s", e)
        bartlett_p = None

    # ── KMO 检验 ─────────────────────────────────────────────────────────────
    try:
        X_std = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-8)
        corr_matrix = np.corrcoef(X_std.T)
        # 偏相关矩阵近似（KMO 简化计算）
        inv_corr = np.linalg.pinv(corr_matrix)
        diag_inv = np.sqrt(np.diag(inv_corr))
        partial_corr = -inv_corr / np.outer(diag_inv, diag_inv)
        np.fill_diagonal(partial_corr, 0)
        np.fill_diagonal(corr_matrix, 0)
        sum_corr_sq = float(np.sum(corr_matrix**2))
        sum_partial_sq = float(np.sum(partial_corr**2))
        kmo = sum_corr_sq / (sum_corr_sq + sum_partial_sq) if (sum_corr_sq + sum_partial_sq) > 0 else 0.0
    except Exception as e:
        logger.warning("[Suitability] KMO 检验失败: %s", e)
        kmo = None

    return {
        "bartlett_p": _safe_float(bartlett_p),
        "kmo": _safe_float(kmo),
        "n_assets": int(combined.shape[1]),
        "n_observations": int(combined.shape[0]),
        "suitable": (bartlett_p is not None and bartlett_p < 0.05) and (kmo is not None and kmo >= 0.6),
    }


def run_factor_loadings(
    symbols: list[str],
    factor_name: str,
    period: str,
    count: int,
    extract_method: str = "pca",
    rotation: str = "varimax",
    source: str | None = "akshare",
) -> dict[str, Any]:
    """
    计算因子载荷矩阵（PCA 或 EFA）

    返回：
        loadings            — 载荷矩阵 List[List[float]]（资产 × 公因子）
        explained_variance  — 各公因子方差贡献率
        cumulative_variance — 累计方差贡献率
        n_components        — 提取的公因子数
        components          — 主成分在各资产上的系数
        symbols             — 对应的资产列表（已排序）
    """
    factor_engine, api = _get_factor_engine_and_api(source)

    factor_matrix: dict[str, pd.Series] = {}
    for sym in symbols:
        try:
            df = api.get_kline(sym, period=period, count=count)
            if df is None or df.empty:
                continue
            fac_series = factor_engine.calculate(df, factor_name)
            if fac_series is not None and not fac_series.empty:
                factor_matrix[sym] = fac_series.dropna()
        except Exception as e:
            logger.debug("[Loadings] 标的 %s 获取失败: %s", sym, e)

    if len(factor_matrix) < 2:
        raise ValueError(f"有效标的不足 2 个（实际 {len(factor_matrix)}），无法计算载荷矩阵")

    combined = pd.DataFrame(factor_matrix).dropna()
    if combined.empty:
        raise ValueError("对齐后数据为空")

    X = combined.values
    valid_symbols = list(combined.columns)

    # 标准化
    from sklearn.preprocessing import StandardScaler

    X_scaled = StandardScaler().fit_transform(X)

    if extract_method == "pca":
        from sklearn.decomposition import PCA

        # Kaiser 准则：保留特征值 > 1 的主成分，最少 1 个，最多 min(n, p)-1
        n_max = min(X_scaled.shape[0], X_scaled.shape[1]) - 1
        pca_full = PCA(n_components=n_max)
        pca_full.fit(X_scaled)
        n_components = max(1, int(np.sum(pca_full.explained_variance_ > 1)))

        pca = PCA(n_components=n_components)
        components = pca.fit_transform(X_scaled)  # noqa: F841

        loadings = pca.components_.T.tolist()  # shape: n_assets × n_components
        ev = pca.explained_variance_ratio_.tolist()
        cum_ev = float(np.sum(pca.explained_variance_ratio_))

    else:
        # EFA 回退到 PCA（factor_analyzer 包非必须依赖，避免 import 报错）
        try:
            from factor_analyzer import FactorAnalyzer

            n_factors = max(1, min(len(valid_symbols) - 1, 5))
            fa = FactorAnalyzer(n_factors=n_factors, rotation=rotation if rotation != "none" else None)
            fa.fit(X_scaled)
            loadings = fa.loadings_.tolist()
            ev_raw, _ = fa.get_eigenvalues()
            n_components = len(loadings[0]) if loadings else 1
            ev_total = sum(abs(v) for v in ev_raw[:n_components]) or 1.0
            ev = [abs(v) / ev_total for v in ev_raw[:n_components]]
            cum_ev = float(sum(ev))
        except ImportError:
            logger.warning("[Loadings] factor_analyzer 未安装，降级为 PCA")
            from sklearn.decomposition import PCA

            n_components = max(1, min(len(valid_symbols) // 2, 5))
            pca = PCA(n_components=n_components)
            pca.fit(X_scaled)
            loadings = pca.components_.T.tolist()
            ev = pca.explained_variance_ratio_.tolist()
            cum_ev = float(np.sum(pca.explained_variance_ratio_))

    return {
        "symbols": valid_symbols,
        "loadings": [[_safe_float(v, 0.0) for v in row] for row in loadings],
        "explained_variance": [_safe_float(v, 0.0) for v in ev],
        "cumulative_variance": _safe_float(cum_ev, 0.0),
        "n_components": int(n_components),
        "extract_method": extract_method,
        "rotation": rotation,
    }


def run_factor_score(
    symbols: list[str],
    factor_name: str,
    period: str,
    count: int,
    score_method: str = "variance_weighted",
    loadings: list[list[float]] | None = None,
    explained_variance: list[float] | None = None,
    source: str | None = "akshare",
) -> dict[str, Any]:
    """
    计算因子综合评分排名

    score_method:
        variance_weighted   — 方差贡献加权（推荐）
        equal               — 等权
        ic_weighted         — IC 加权（需要前向收益数据，此版本降级为等权）

    返回：
        score_rank — List[{rank, symbol, score, components}]
        weights    — 各因子权重
        method     — 使用的评分方法
    """
    factor_engine, api = _get_factor_engine_and_api(source)

    # 获取最新一期因子截面值（取时序末尾）
    latest_factors: dict[str, float] = {}
    factor_matrix: dict[str, pd.Series] = {}

    for sym in symbols:
        try:
            df = api.get_kline(sym, period=period, count=count)
            if df is None or df.empty:
                continue
            fac_series = factor_engine.calculate(df, factor_name)
            if fac_series is not None and not fac_series.empty:
                fac_series = fac_series.dropna()
                factor_matrix[sym] = fac_series
                latest_factors[sym] = float(fac_series.iloc[-1])
        except Exception as e:
            logger.debug("[Score] 标的 %s 获取失败: %s", sym, e)

    if len(latest_factors) < 2:
        raise ValueError(f"有效标的不足 2 个（实际 {len(latest_factors)}）")

    valid_symbols = list(latest_factors.keys())

    # ── 计算综合评分 ─────────────────────────────────────────────────────────
    from sklearn.preprocessing import StandardScaler

    if loadings is not None and explained_variance is not None:
        # 使用已计算的载荷矩阵 × 方差贡献权重
        combined = pd.DataFrame(factor_matrix).dropna()
        if combined.empty:
            raise ValueError("因子矩阵对齐后为空")
        X = combined.values
        X_scaled = StandardScaler().fit_transform(X)
        loadings_arr = np.array(loadings)
        ev_arr = np.array(explained_variance)

        if score_method == "variance_weighted":
            weights = ev_arr / (ev_arr.sum() + 1e-8)
        else:
            weights = np.ones(len(ev_arr)) / max(len(ev_arr), 1)

        # 在每个资产上，载荷向量 × 因子值 → 得分
        # 取最后一期截面值
        x_last = X_scaled[-1]  # shape: n_assets
        component_scores = loadings_arr * x_last[:, np.newaxis]  # n_assets × n_components
        composite_scores = (component_scores * weights).sum(axis=1)  # n_assets
        score_symbols = list(combined.columns)
    else:
        # 简单标准化评分（无载荷矩阵时的后备方案）
        fac_vals = np.array([latest_factors[s] for s in valid_symbols])
        fac_std = (fac_vals - fac_vals.mean()) / (fac_vals.std() + 1e-8)
        composite_scores = fac_std
        score_symbols = valid_symbols
        weights = np.array([1.0])

    # 排序
    sorted_pairs = sorted(
        zip(score_symbols, composite_scores.tolist(), strict=False),
        key=lambda x: x[1],
        reverse=True,
    )

    score_rank = [
        {
            "rank": i + 1,
            "symbol": sym,
            "score": _safe_float(score, 0.0),
        }
        for i, (sym, score) in enumerate(sorted_pairs)
    ]

    return {
        "score_rank": score_rank,
        "weights": [_safe_float(w, 0.0) for w in weights.tolist()],
        "method": score_method,
        "n_assets": len(score_rank),
    }


def export_factor_pdf(
    factor_name: str,
    symbol: str,
    period: str,
    ic_stats: dict[str, Any] | None = None,
    factor_stats: list[dict[str, Any]] | None = None,
    ic_series: list[float] | None = None,
) -> dict[str, Any]:
    """生成因子分析 PDF 报告，返回 base64 编码内容 + 文件名。"""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"因子分析报告：{factor_name}", styles["Title"]),
        Spacer(1, 12),
        Paragraph(f"标的：{symbol}　周期：{period}", styles["Normal"]),
        Spacer(1, 12),
    ]

    if ic_stats:
        story.append(Paragraph("IC 统计摘要", styles["Heading2"]))
        ic_data = [["指标", "值"]]
        for key, value in ic_stats.items():
            display = f"{value:.4f}" if isinstance(value, int | float) else str(value)
            ic_data.append([str(key), display])
        ic_table = Table(ic_data, colWidths=[150, 220])
        ic_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ]
            )
        )
        story.extend([ic_table, Spacer(1, 16)])

    if factor_stats:
        story.append(Paragraph("因子描述统计", styles["Heading2"]))
        stat_data = [["统计项", "值"]]
        for item in factor_stats:
            stat_data.append([str(item.get("name", "--")), str(item.get("value", "--"))])
        stat_table = Table(stat_data, colWidths=[150, 220])
        stat_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ]
            )
        )
        story.extend([stat_table, Spacer(1, 16)])

    if ic_series:
        story.append(Paragraph("IC 时序摘要", styles["Heading2"]))
        story.append(
            Paragraph(
                f"样本点数：{len(ic_series)}；首尾 5 个值：{', '.join(f'{v:.4f}' for v in ic_series[:5])}",
                styles["Normal"],
            )
        )

    doc.build(story)
    buffer.seek(0)
    encoded = base64.b64encode(buffer.read()).decode("utf-8")
    filename = f"factor_report_{factor_name}_{symbol}_{period}.pdf"
    return {"pdf_base64": encoded, "filename": filename}


# ── 因子执行辅助函数 ─────────────────────────────────────────────────────────


def _exec_python_factor(code: str, df: pd.DataFrame) -> pd.Series:
    """安全执行 Python 模式因子代码，返回 pd.Series"""
    import statistics

    from backend.modules.factor_engine.generate import FactorBase, check_class_code

    # 1. AST 安全校验
    check_class_code(code)

    # 2. 构建受限 namespace
    _FORBIDDEN_BUILTINS = {"exec", "eval", "open", "globals", "locals", "compile", "breakpoint", "input"}
    # Python exec() 运行 class 定义必需的 dunder builtins
    _REQUIRED_DUNDER_BUILTINS = {"__build_class__", "__name__", "__import__"}
    safe_builtins = {
        k: __builtins__[k] if isinstance(__builtins__, dict) else getattr(__builtins__, k)
        for k in (set(dir(__builtins__)) if not isinstance(__builtins__, dict) else set(__builtins__.keys()))
        if k not in _FORBIDDEN_BUILTINS and (not k.startswith("_") or k in _REQUIRED_DUNDER_BUILTINS)
    }

    # 注入受限的 __import__：仅允许白名单模块
    _original_import = __builtins__["__import__"] if isinstance(__builtins__, dict) else __builtins__.__import__
    from backend.modules.factor_engine.generate.ast_sandbox import _ALLOWED_PYTHON_IMPORTS

    def _safe_import(name: str, *args, **kwargs):
        allowed = any(name == m or name.startswith(m + ".") for m in _ALLOWED_PYTHON_IMPORTS)
        if not allowed:
            raise ImportError(f"禁止导入模块: {name}，允许的模块: {', '.join(sorted(_ALLOWED_PYTHON_IMPORTS))}")
        return _original_import(name, *args, **kwargs)

    safe_builtins["__import__"] = _safe_import

    safe_namespace = {
        "__builtins__": safe_builtins,
        "FactorBase": FactorBase,
        "pd": pd,
        "numpy": np,
        "np": np,
        "math": __import__("math"),
        "statistics": statistics,
    }

    # 3. 执行类定义
    try:
        exec(code, safe_namespace)  # noqa: S102
    except Exception as e:
        raise RuntimeError(f"因子类加载失败: {e}") from e

    # 4. 找到 FactorBase 子类
    factor_class = None
    for obj_name, obj in safe_namespace.items():
        if isinstance(obj, type) and issubclass(obj, FactorBase) and obj is not FactorBase:
            factor_class = obj
            break

    if factor_class is None:
        raise RuntimeError("未找到 FactorBase 子类定义")

    # 5. 实例化并执行 compute
    try:
        instance = factor_class()
        result = instance.compute(df)
    except Exception as e:
        raise RuntimeError(f"因子计算失败: {e}") from e

    # 6. 输出校验
    if not isinstance(result, pd.Series):
        raise TypeError(f"compute() 必须返回 pd.Series，实际返回 {type(result).__name__}")
    if len(result) != len(df):
        raise ValueError(f"结果长度不匹配: 期望 {len(df)}，实际 {len(result)}")

    return result.astype(float)


def _sync_factor_to_file(name: str, code: str, code_type: str, category: str, description: str) -> str:
    """将因子定义同步为 .py 文件到统一因子目录 backend/factors/custom/

    返回写入的文件路径。
    """
    from pathlib import Path

    factors_dir = Path(__file__).parent.parent / "factors" / "custom"
    factors_dir.mkdir(parents=True, exist_ok=True)

    # 文件名安全处理
    safe_name = "".join(c if c.isalnum() or c == "_" else "_" for c in name)
    file_path = factors_dir / f"{safe_name}.py"

    if code_type == "Python":
        # Python 模式：带元数据头注释 + 类代码
        file_content = (
            f"# name: {name}\n"
            f"# label: {name}\n"
            f"# category: {category}\n"
            f"# description: {description}\n"
            f"# code_type: Python\n"
            f"# implemented: true\n"
            f'\n"""\n自定义因子: {name}\n分类: {category}\n描述: {description}\n"""\n\n{code}\n'
        )
    else:
        # 公式模式：带元数据头注释 + FactorBase 包装
        file_content = (
            f"# name: {name}\n"
            f"# label: {name}\n"
            f"# category: {category}\n"
            f"# description: {description}\n"
            f"# formula: {code}\n"
            f"# code_type: 公式\n"
            f"# implemented: true\n"
            f'\n"""\n自定义因子: {name}\n分类: {category}\n描述: {description}\n"""\n'
            f"from backend.modules.factor_engine.generate import FactorBase\n"
            f"import pandas as pd\n\n\n"
            f"class {safe_name.title().replace('_', '')}(FactorBase):\n"
            f'    """{description}"""\n'
            f'    name = "{name}"\n'
            f'    description = "{description}"\n'
            f'    category = "{category}"\n\n'
            f"    def compute(self, df: pd.DataFrame) -> pd.Series:\n"
            f"        from backend.modules.factor_engine.generate.formula_engine import FormulaEngine\n"
            f"        engine = FormulaEngine()\n"
            f'        return engine.eval(df, """{code}""")\n'
        )
    file_path.write_text(file_content, encoding="utf-8")
    logger.info("[FactorService] 因子文件已同步到统一目录: %s", file_path)

    # 同步注册到统一注册表
    try:
        from backend.factors import get_unified_registry

        get_unified_registry().register_custom(
            name=name,
            label=name,
            description=description,
            category=category,
            formula=code if code_type != "Python" else "",
            code_type=code_type,
            file_path=str(file_path),
        )
    except Exception as e:
        logger.debug("[FactorService] 统一注册表同步失败: %s", e)

    return str(file_path)


def _register_custom_factor(name: str, code: str, code_type: str) -> None:
    """动态注册用户因子到 BUILTIN_FACTOR_REGISTRY"""
    from backend.modules.factor_engine.generate import BUILTIN_FACTOR_REGISTRY, FactorBase

    key = name.strip().lower()

    if code_type == "Python":
        # Python 模式：从代码动态加载 FactorBase 子类
        try:
            from backend.modules.factor_engine.generate import check_class_code

            check_class_code(code)
            _exec_python_factor(code, pd.DataFrame({"close": [1.0]}))  # 快速验证
            # 如果没报错，说明代码可以执行，注册一个延迟加载包装类

            class _DynamicFactor(FactorBase):  # type: ignore[misc]
                _code = code
                name = key  # type: ignore[assignment]
                description = f"自定义Python因子: {name}"
                category = "custom"

                def compute(self, df: pd.DataFrame) -> pd.Series:
                    return _exec_python_factor(self._code, df)

            BUILTIN_FACTOR_REGISTRY[key] = _DynamicFactor
        except Exception as e:
            logger.warning("[FactorService] Python因子动态注册跳过: %s", e)
    else:
        # 公式模式：注册一个使用 FormulaEngine 的包装类

        class _FormulaFactor(FactorBase):  # type: ignore[misc]
            _formula = code
            name = key  # type: ignore[assignment]
            description = f"自定义公式因子: {name}"
            category = "custom"

            def compute(self, df: pd.DataFrame) -> pd.Series:
                from backend.modules.factor_engine.generate.formula_engine import FormulaEngine

                engine = FormulaEngine()
                return engine.eval(df, self._formula)

        BUILTIN_FACTOR_REGISTRY[key] = _FormulaFactor

    logger.info("[FactorService] 因子已动态注册: %s", key)


# ── FactorService 类（DI 单例） ──────────────────────────────────────────────


class FactorService:
    """Factor 业务逻辑层 — 封装因子分析核心逻辑，支持 FastAPI 依赖注入。"""

    def get_factor_catalog(self) -> dict[str, Any]:
        """获取后端当前支持的因子目录（统一注册表 + 用户自定义合并）"""
        # ① 从统一注册表获取（builtin + alpha101/191 文件 + 已注册的 custom）
        from backend.factors import get_unified_registry

        registry = get_unified_registry()
        catalog = registry.get_catalog()

        # ② 追加 DB 中的用户自定义因子（可能还没有文件同步）
        seen_values = {item["value"] for item in catalog}
        try:
            user_defs = self.list_factor_definitions()
            for item in user_defs.get("items", []):
                value = item.get("name", "").strip().lower()
                if value and value not in seen_values:
                    catalog.append(
                        {
                            "value": value,
                            "label": item.get("name", value),
                            "description": item.get("description", ""),
                            "category": item.get("category", "custom"),
                            "implemented": True,
                            "source": "custom",
                            "code_type": item.get("code_type", "公式"),
                        }
                    )
                    seen_values.add(value)
        except Exception as e:
            logger.debug("[FactorService] 获取用户因子列表失败（不影响内置目录）: %s", e)

        return {
            "data": {
                "items": catalog,
                "total": len(catalog),
                "implemented": sum(1 for item in catalog if item.get("implemented")),
                "target_total": len(catalog),
            },
            "error": None,
            "message": "因子目录获取成功",
        }

    def get_engine_status(self) -> dict[str, Any]:
        """检查 Alphalens 引擎是否可用"""
        from backend.modules.alphalens_engine import AlphalensEngine, _alphalens_available

        try:
            engine = AlphalensEngine()
            return {
                "data": {"available": engine.available, "alphalens_loaded": _alphalens_available},
                "error": None,
                "message": "OK" if engine.available else "Alphalens 库不可用",
            }
        except Exception as e:
            logger.error("[FactorService] 引擎状态检查失败: %s", e, exc_info=True)
            return {"data": {"available": False}, "error": "引擎初始化失败", "message": "引擎初始化失败"}

    def get_demo_data(self, n_assets: int = 20, n_dates: int = 250) -> dict[str, Any]:
        """生成演示用截面因子数据"""
        from backend.modules.alphalens_engine import get_alphalens_engine

        engine = get_alphalens_engine()
        if not engine.available:
            raise RuntimeError("Alphalens 库未安装")
        prices, factors = engine.generate_demo_data(n_assets=n_assets, n_dates=n_dates)
        return {
            "prices": prices,
            "factors": factors,
            "n_prices": len(prices),
            "n_factors": len(factors),
            "assets": list(set(p["asset"] for p in prices[: n_assets * max(1, len(prices) // n_assets)])),
        }

    def run_real_factor_series(
        self,
        symbols: list[str],
        period: str,
        count: int,
        factor_name: str,
        source: str | None = "akshare",
    ) -> dict[str, Any]:
        """批量拉取 K 线并计算因子序列"""
        return run_real_factor_series(symbols, period, count, factor_name, source)

    def run_tear_sheet(
        self,
        prices: list[dict[str, Any]],
        factors: list[dict[str, Any]],
        quantiles: int = 5,
        periods: tuple[int, ...] = (1, 5, 10),
        demeaned: bool = True,
        group_adjust: bool = False,
        zero_aware: bool = False,
    ) -> dict[str, Any]:
        """完整 Alphalens Tear Sheet 分析"""
        from backend.modules.alphalens_engine import get_alphalens_engine

        engine = get_alphalens_engine(quantiles=quantiles, periods=periods)
        return engine.run_full_tear_sheet(
            prices, factors, demeaned=demeaned, group_adjust=group_adjust, zero_aware=zero_aware
        )

    def run_single_tear_sheet(
        self,
        symbol: str,
        period: str,
        count: int,
        factor_name: str,
        forward_days: int,
        quantiles: int,
        periods: list[int],
        source: str | None,
        n_peers: int,
    ) -> dict[str, Any]:
        """单标的因子回测"""
        return run_single_tear_sheet(
            symbol, period, count, factor_name, forward_days, quantiles, periods, source, n_peers
        )

    def run_multi_factor_analysis(
        self,
        prices_raw: list[dict[str, Any]],
        factors: list[Any],
        method: str,
        quantiles: int,
        periods: list[int],
        demeaned: bool,
        group_adjust: bool,
        zero_aware: bool,
    ) -> dict[str, Any]:
        """多因子组合分析"""
        return run_multi_factor_analysis(
            prices_raw, factors, method, quantiles, periods, demeaned, group_adjust, zero_aware
        )

    def run_correlation_analysis(
        self,
        factors: list[Any],
        method: str = "spearman",
    ) -> dict[str, Any]:
        """因子相关性分析"""
        return run_correlation_analysis(factors, method)

    def run_orthogonal_analysis(
        self,
        target_factor: str,
        control_factors: list[str],
        symbols: list[str],
        period: str,
        count: int,
        source: str | None,
        method: str,
        quantiles: int,
    ) -> dict[str, Any]:
        """因子正交化分析"""
        return run_orthogonal_analysis(
            target_factor, control_factors, symbols, period, count, source, method, quantiles
        )

    def export_factor_pdf(
        self,
        factor_name: str,
        symbol: str,
        period: str,
        ic_stats: dict[str, Any] | None = None,
        factor_stats: list[dict[str, Any]] | None = None,
        ic_series: list[float] | None = None,
    ) -> dict[str, Any]:
        """生成因子分析 PDF 报告"""
        return export_factor_pdf(factor_name, symbol, period, ic_stats, factor_stats, ic_series)

    # ── 因子编辑器方法 ────────────────────────────────────────────────────────

    def get_operators(self, level: int | None = None) -> dict[str, Any]:
        """返回算子注册表元数据，供编辑器自动补全使用。"""
        from backend.modules.factor_engine.operators.registry import (
            LEVEL0_REGISTRY,
            LEVEL1_REGISTRY,
            LEVEL2_REGISTRY,
            list_operators,
        )

        ops_dict = list_operators(level)
        # 按层级归类
        level_labels = {0: "core", 1: "apply", 2: "indicator"}

        operators = []
        for name in sorted(ops_dict.keys()):
            if level == 0 or (level is None and name in LEVEL0_REGISTRY):
                op_level = 0
            elif level == 1 or (level is None and name in LEVEL1_REGISTRY):
                op_level = 1
            elif level == 2 or (level is None and name in LEVEL2_REGISTRY):
                op_level = 2
            else:
                op_level = 0

            if level is not None and op_level != level:
                continue

            operators.append(
                {
                    "name": name,
                    "level": op_level,
                    "category": level_labels.get(op_level, "core"),
                }
            )

        return {
            "operators": operators,
            "total": len(operators),
        }

    def test_formula(self, formula: str, asset_class: str = "stock", code_type: str = "公式") -> dict[str, Any]:
        """测试因子公式：AST 安全校验 + 演示数据评估 + IC 统计。"""
        from backend.modules.factor_engine.generate.ast_sandbox import ASTSandboxError, check_class_code, check_formula
        from backend.modules.factor_engine.operators.registry import FULL_REGISTRY

        # 1. AST 安全检查
        if code_type == "Python":
            try:
                check_class_code(formula)
            except (SyntaxError, ASTSandboxError) as e:
                return {
                    "valid": False,
                    "error": str(e),
                    "validation_errors": [
                        {"rule_id": "python_safety", "severity": "error", "message": str(e), "line": 1, "column": 0}
                    ],
                }
        else:
            operator_names = set(FULL_REGISTRY.keys())
            try:
                check_formula(formula, allowed_names=operator_names)
            except (SyntaxError, ASTSandboxError) as e:
                return {
                    "valid": False,
                    "error": str(e),
                    "validation_errors": [
                        {"rule_id": "formula_safety", "severity": "error", "message": str(e), "line": 1, "column": 0}
                    ],
                }

        # 2. 用演示数据评估
        try:
            demo = self.get_demo_data(n_assets=30, n_dates=250)
            prices_df = pd.DataFrame(demo["prices"])

            if "date" in prices_df.columns and "asset" in prices_df.columns:
                first_asset = prices_df["asset"].iloc[0] if len(prices_df) > 0 else None
                if first_asset is None:
                    return {"valid": False, "error": "演示数据为空"}

                asset_df = prices_df[prices_df["asset"] == first_asset].copy()
                asset_df = asset_df.sort_values("date").reset_index(drop=True)
                asset_df["close"] = asset_df["close"].astype(float)
                asset_df["open"] = asset_df["close"] * (1 + np.random.uniform(-0.01, 0.01, len(asset_df)))
                asset_df["high"] = asset_df["close"] * (1 + np.random.uniform(0, 0.02, len(asset_df)))
                asset_df["low"] = asset_df["close"] * (1 - np.random.uniform(0, 0.02, len(asset_df)))
                asset_df["volume"] = np.random.uniform(1e6, 1e8, len(asset_df))
                asset_df["amount"] = asset_df["volume"] * asset_df["close"]
                asset_df["vol"] = asset_df["volume"]
            else:
                return {"valid": False, "error": "演示数据格式异常"}

            # 根据 code_type 选择执行方式
            if code_type == "Python":
                factor_values = _exec_python_factor(formula, asset_df)
            else:
                from backend.modules.factor_engine.generate.formula_engine import FormulaEngine

                engine = FormulaEngine()
                factor_values = engine.eval(asset_df, formula)

            if factor_values is None or len(factor_values) == 0:
                return {"valid": False, "error": "公式返回空结果"}
            valid_values = factor_values.dropna()
            if len(valid_values) == 0:
                return {"valid": False, "error": "公式结果全为 NaN"}

            # 3. IC 统计
            forward_returns = asset_df["close"].pct_change(5).shift(-5)
            combined = pd.DataFrame({"factor": factor_values, "forward_return": forward_returns}).dropna()
            # 过滤非有限因子值
            combined = combined[np.isfinite(combined["factor"])]
            ic_mean = icir = ic_win_rate = 0.0
            if len(combined) >= 20:
                from scipy.stats import spearmanr

                ic_series = []
                window = 20
                for i in range(window, len(combined)):
                    corr, _ = spearmanr(combined.iloc[i - window : i, 0], combined.iloc[i - window : i, 1])
                    if not np.isnan(corr):
                        ic_series.append(corr)
                if ic_series:
                    ic_arr = np.array(ic_series)
                    ic_mean = _safe_float(np.mean(ic_arr), default=0.0)
                    ic_std = _safe_float(np.std(ic_arr), default=0.0)
                    icir = _safe_float(ic_mean / ic_std, default=0.0) if ic_std > 0 else 0.0
                    ic_win_rate = _safe_float(np.mean(ic_arr > 0), default=0.0)

            return {
                "valid": True,
                "ic_mean": _safe_float(round(ic_mean, 6), default=0.0),
                "icir": _safe_float(round(icir, 4), default=0.0),
                "ic_win_rate": _safe_float(round(ic_win_rate, 4), default=0.0),
                "sample_size": len(valid_values),
                "factor_stats": {
                    "mean": _safe_float(round(valid_values.mean(), 6), default=0.0),
                    "std": _safe_float(round(valid_values.std(), 6), default=0.0),
                    "min": _safe_float(round(valid_values.min(), 6), default=0.0),
                    "max": _safe_float(round(valid_values.max(), 6), default=0.0),
                },
            }
        except Exception as e:
            logger.warning("[FactorService] 公式测试执行失败: %s", e, exc_info=True)
            return {"valid": False, "error": str(e)}

    def save_factor_definition(self, data: dict[str, Any]) -> dict[str, Any]:
        """创建或更新因子定义，持久化到数据库。"""
        from datetime import datetime, timezone

        from backend.db.engine import get_sync_session
        from backend.modules.factor_engine.models.factor_definition import FactorDefinition

        name = data.get("name", "")
        user_id = data.get("user_id", "default")
        category = data.get("category", "custom")
        code_type = data.get("code_type", "公式")
        code = data.get("code", "")
        direction = data.get("direction", "正向")
        asset_class = data.get("asset_class", "stock")
        description = data.get("description", "")
        tags = data.get("tags", [])
        builtin_name = data.get("builtin_name")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        import json

        with get_sync_session() as session:
            # 查找同名定义（同用户 + 同名视为更新）
            existing = (
                session.query(FactorDefinition)
                .filter(FactorDefinition.user_id == user_id, FactorDefinition.name == name)
                .first()
            )

            if existing:
                existing.code = code
                existing.code_type = code_type
                existing.category = category
                existing.direction = direction
                existing.asset_class = asset_class
                existing.description = description
                existing.tags = json.dumps(tags, ensure_ascii=False)
                existing.builtin_name = builtin_name
                existing.version = (existing.version or 0) + 1
                existing.updated_at = now
                session.flush()

                # ── 同步生成 .py 文件 ──
                try:
                    _sync_factor_to_file(name, code, code_type, category, description)
                except Exception as e:
                    logger.warning("[FactorService] 因子文件同步失败: %s", e)

                # ── 动态注册到 BUILTIN_FACTOR_REGISTRY ──
                try:
                    _register_custom_factor(name, code, code_type)
                except Exception as e:
                    logger.warning("[FactorService] 因子动态注册失败: %s", e)

                return {
                    "id": existing.id,
                    "name": existing.name,
                    "version": existing.version,
                    "updated": True,
                }
            else:
                factor_id = f"fac_{name}_{int(datetime.now().timestamp())}"
                new_def = FactorDefinition(
                    id=factor_id,
                    user_id=user_id,
                    name=name,
                    description=description,
                    category=category,
                    code_type=code_type,
                    code=code,
                    direction=direction,
                    asset_class=asset_class,
                    tags=json.dumps(tags, ensure_ascii=False),
                    builtin_name=builtin_name,
                    created_at=now,
                    updated_at=now,
                )
                session.add(new_def)
                session.flush()

                # ── 同步生成 .py 文件 ──
                try:
                    _sync_factor_to_file(name, code, code_type, category, description)
                except Exception as e:
                    logger.warning("[FactorService] 因子文件同步失败: %s", e)

                # ── 动态注册到 BUILTIN_FACTOR_REGISTRY ──
                try:
                    _register_custom_factor(name, code, code_type)
                except Exception as e:
                    logger.warning("[FactorService] 因子动态注册失败: %s", e)

                return {
                    "id": new_def.id,
                    "name": new_def.name,
                    "version": 1,
                    "updated": False,
                }

    def list_factor_definitions(self, category: str | None = None) -> dict[str, Any]:
        """列出用户因子定义。"""
        from backend.db.engine import get_sync_session
        from backend.modules.factor_engine.models.factor_definition import FactorDefinition

        with get_sync_session() as session:
            query = session.query(FactorDefinition)
            if category:
                query = query.filter(FactorDefinition.category == category)
            query = query.order_by(FactorDefinition.updated_at.desc())

            import json as _json

            items = []
            for row in query.all():
                raw_tags = row.tags
                if isinstance(raw_tags, str):
                    try:
                        raw_tags = _json.loads(raw_tags)
                    except (ValueError, TypeError):
                        raw_tags = []
                elif raw_tags is None:
                    raw_tags = []
                items.append(
                    {
                        "id": row.id,
                        "name": row.name,
                        "description": row.description,
                        "category": row.category,
                        "code_type": row.code_type,
                        "code": row.code,
                        "direction": row.direction,
                        "asset_class": row.asset_class,
                        "tags": raw_tags,
                        "version": row.version,
                        "latest_ic_mean": row.latest_ic_mean,
                        "latest_icir": row.latest_icir,
                        "latest_grade": row.latest_grade,
                        "created_at": row.created_at,
                        "updated_at": row.updated_at,
                    }
                )

            return {"items": items, "total": len(items)}

    def get_factor_definition(self, factor_id: str) -> dict[str, Any] | None:
        """获取单个因子定义。"""
        from backend.db.engine import get_sync_session
        from backend.modules.factor_engine.models.factor_definition import FactorDefinition

        with get_sync_session() as session:
            row = session.query(FactorDefinition).filter(FactorDefinition.id == factor_id).first()
            if row is None:
                return None
            import json as _json

            raw_tags = row.tags
            if isinstance(raw_tags, str):
                try:
                    raw_tags = _json.loads(raw_tags)
                except (ValueError, TypeError):
                    raw_tags = []
            elif raw_tags is None:
                raw_tags = []
            return {
                "id": row.id,
                "name": row.name,
                "description": row.description,
                "category": row.category,
                "code_type": row.code_type,
                "code": row.code,
                "direction": row.direction,
                "asset_class": row.asset_class,
                "version": row.version,
                "tags": raw_tags,
                "builtin_name": row.builtin_name,
                "latest_ic_mean": row.latest_ic_mean,
                "latest_icir": row.latest_icir,
                "latest_grade": row.latest_grade,
                "created_at": row.created_at,
                "updated_at": row.updated_at,
            }

    def delete_factor_definition(self, factor_id: str) -> None:
        """删除因子定义。"""
        from backend.db.engine import get_sync_session
        from backend.modules.factor_engine.models.factor_definition import FactorDefinition

        with get_sync_session() as session:
            row = session.query(FactorDefinition).filter(FactorDefinition.id == factor_id).first()
            if row is not None:
                session.delete(row)
                session.flush()

    def exec_python_factor(self, code: str, df: pd.DataFrame) -> pd.Series:
        """执行 Python 模式因子代码，返回 pd.Series"""
        return _exec_python_factor(code, df)

    def get_editing_rules(self) -> dict[str, Any]:
        """从注册表自动生成编辑规则（单一事实来源）"""
        import inspect

        from backend.modules.factor_engine.operators.registry import (
            FULL_REGISTRY,
            LEVEL0_REGISTRY,
            LEVEL1_REGISTRY,
            LEVEL2_REGISTRY,
        )

        # ── 公式模式规则 ──
        level_labels = {0: "core", 1: "apply", 2: "indicator"}
        allowed_ops = []
        for op_name in sorted(FULL_REGISTRY.keys()):
            func = FULL_REGISTRY[op_name]
            if op_name in LEVEL0_REGISTRY:
                op_level = 0
            elif op_name in LEVEL1_REGISTRY:
                op_level = 1
            elif op_name in LEVEL2_REGISTRY:
                op_level = 2
            else:
                op_level = 0
            try:
                sig = inspect.signature(func)
                params = []
                for p_name, param in sig.parameters.items():
                    params.append(
                        {
                            "name": p_name,
                            "type": "Series"
                            if p_name.lower()
                            in ("s", "series", "close", "open", "high", "low", "volume", "vol", "amount")
                            else "int"
                            if "n" in p_name.lower() or "window" in p_name.lower() or "period" in p_name.lower()
                            else "float",
                            "required": param.default is inspect.Parameter.empty,
                            "default": str(param.default) if param.default is not inspect.Parameter.empty else None,
                            "description": "",
                        }
                    )
            except (ValueError, TypeError):
                params = []
            allowed_ops.append(
                {
                    "name": op_name,
                    "syntax": f"{op_name}({', '.join(p['name'] for p in params)})" if params else f"{op_name}(...)",
                    "parameters": params,
                    "return_type": "Series",
                    "category": level_labels.get(op_level, "core"),
                    "level": op_level,
                    "description": func.__doc__.strip().split("\n")[0] if func.__doc__ else op_name,
                    "example": "",
                }
            )

        formula_rules = {
            "allowed_operators": allowed_ops,
            "allowed_columns": [
                {"name": "CLOSE", "type": "Series[float]", "description": "收盘价"},
                {"name": "OPEN", "type": "Series[float]", "description": "开盘价"},
                {"name": "HIGH", "type": "Series[float]", "description": "最高价"},
                {"name": "LOW", "type": "Series[float]", "description": "最低价"},
                {"name": "VOLUME", "type": "Series[float]", "description": "成交量"},
                {"name": "AMOUNT", "type": "Series[float]", "description": "成交额"},
                {"name": "VOL", "type": "Series[float]", "description": "成交量（别名）"},
                {"name": "CAP", "type": "Series[float]", "description": "总市值"},
                {"name": "DATE", "type": "Series[str]", "description": "日期"},
                {"name": "CODE", "type": "Series[str]", "description": "证券代码"},
            ],
            "allowed_constants": [
                {"name": "nan", "type": "float", "value": "float('nan')"},
                {"name": "inf", "type": "float", "value": "float('inf')"},
                {"name": "True", "type": "bool", "value": "True"},
                {"name": "False", "type": "bool", "value": "False"},
                {"name": "None", "type": "NoneType", "value": "None"},
            ],
            "forbidden_patterns": [
                {"name": "no_import", "severity": "error", "message": "公式模式禁止 import 语句", "suggestion": None},
                {"name": "no_class_def", "severity": "error", "message": "公式模式禁止 class 定义", "suggestion": None},
                {
                    "name": "no_function_def",
                    "severity": "error",
                    "message": "公式模式禁止 def 定义",
                    "suggestion": "请使用内置算子组合",
                },
                {
                    "name": "no_unregistered_call",
                    "severity": "error",
                    "message": "使用了未注册的函数: {name}",
                    "suggestion": "查看可用算子列表",
                },
            ],
            "type_rules": [
                {"rule": "output_must_be_series", "message": "因子输出必须为数值序列", "check_method": "runtime"},
            ],
        }

        # ── Python 模式规则 ──
        python_rules = {
            "allowed_imports": ["pandas", "numpy", "math", "statistics"],
            "forbidden_imports": [
                {"name": "no_os", "severity": "error", "message": "禁止导入 os 模块", "suggestion": "无需文件系统操作"},
                {"name": "no_sys", "severity": "error", "message": "禁止导入 sys 模块", "suggestion": None},
                {"name": "no_subprocess", "severity": "error", "message": "禁止导入 subprocess", "suggestion": None},
                {
                    "name": "no_socket",
                    "severity": "error",
                    "message": "禁止导入 socket/http",
                    "suggestion": "无需网络访问",
                },
                {"name": "no_pickle", "severity": "error", "message": "禁止导入 pickle", "suggestion": "安全限制"},
            ],
            "required_class_structure": {
                "base_class": "FactorBase",
                "required_methods": ["compute"],
                "compute_signature": "compute(self, df: pd.DataFrame) -> pd.Series",
            },
            "allowed_base_methods": ["compute"],
            "forbidden_builtins": [
                {"name": "no_exec", "severity": "error", "message": "禁止调用 exec()", "suggestion": None},
                {"name": "no_eval", "severity": "error", "message": "禁止调用 eval()", "suggestion": None},
                {"name": "no_open", "severity": "error", "message": "禁止调用 open()", "suggestion": "禁止文件操作"},
                {
                    "name": "no_globals",
                    "severity": "error",
                    "message": "禁止访问 globals()/locals()",
                    "suggestion": None,
                },
                {
                    "name": "no_getattr",
                    "severity": "warning",
                    "message": "不建议使用 getattr()",
                    "suggestion": "请直接访问属性",
                },
            ],
            "output_type_rule": {
                "rule": "compute_must_return_series",
                "message": "compute() 必须返回 pd.Series，长度与输入 DataFrame 一致",
                "check_method": "runtime",
            },
        }

        return {"formula": formula_rules, "python": python_rules}


# ── 单例获取 ──────────────────────────────────────────────────────────────────


_factor_service_instance: FactorService | None = None


def get_factor_service() -> FactorService:
    """获取 FactorService 单例"""
    global _factor_service_instance
    if _factor_service_instance is None:
        _factor_service_instance = FactorService()
    return _factor_service_instance
