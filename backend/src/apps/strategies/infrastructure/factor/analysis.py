"""
因子服务 — 核心分析函数
======================
从 factor_service.py 提取的 run_real_factor_series / run_single_tear_sheet /
run_orthogonal_analysis / run_multi_factor_analysis / run_correlation_analysis。
"""

from __future__ import annotations

import logging
import math
from typing import Any

import numpy as np
import pandas as pd

from backend.src.apps.strategies.infrastructure.factor.engine_adapter import (
    build_prices_and_factors,
    get_factor_engine_and_api,
)
from backend.src.apps.strategies.infrastructure.factor.utils import (
    FALLBACK_SH,
    FALLBACK_SZ,
    compute_quality_score,
    safe_float,
    score_to_grade,
)

logger = logging.getLogger(__name__)


def run_real_factor_series(
    symbols: list[str],
    period: str,
    count: int,
    factor_name: str,
    source: str | None = "akshare",
) -> dict[str, Any]:
    """批量拉取 K 线并计算因子序列，返回 prices + factors 截面数据。"""
    engine = get_factor_engine_and_api(source)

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
            close_num = safe_float(close)
            if close_num is None:
                continue
            prices.append({"date": date, "asset": symbol, "close": close_num})
            fac_num = safe_float(factor_value)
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
    """
    from backend.src.apps.backtest.infrastructure.alphalens_engine import AlphalensError, get_alphalens_engine
    from backend.src.apps.market_data.infrastructure.easyxt.core.data_api import DataAPI

    source = source or "akshare"

    factor_engine = get_factor_engine_and_api(source)
    api = DataAPI(prefer_source=source)

    main_df = factor_engine.get_kline_data(symbol, period, count)
    if main_df.empty:
        raise ValueError(f"无法获取主标的 {symbol} 的K线数据")

    main_factor = factor_engine.compute_factor(main_df, factor_name)
    if main_factor is None:
        raise ValueError(f"因子 {factor_name} 计算失败")

    kline = main_df.to_dict("records")
    for rec in kline:
        for k, v in list(rec.items()):
            if isinstance(v, float) and not math.isfinite(v):
                rec[k] = None

    s = main_factor.dropna()
    s = s[s.apply(math.isfinite)]
    factor_stats: dict[str, Any] = {}
    if len(s) > 0:
        factor_stats = {
            "count": int(len(s)),
            "mean": safe_float(round(s.mean(), 6)),
            "std": safe_float(round(s.std(), 6)),
            "min": safe_float(round(s.min(), 6)),
            "q25": safe_float(round(s.quantile(0.25), 6)),
            "q50": safe_float(round(s.quantile(0.50), 6)),
            "q75": safe_float(round(s.quantile(0.75), 6)),
            "max": safe_float(round(s.max(), 6)),
        }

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
        fallback = FALLBACK_SZ if market == "SZ" else FALLBACK_SH
        peers = [s for s in fallback if s != symbol][:n_peers]

    all_symbols = [symbol] + peers
    prices, factors, valid_symbols = build_prices_and_factors(factor_engine, all_symbols, period, count, factor_name)

    cross_section_ok = len(valid_symbols) >= 3
    if not cross_section_ok:
        logger.warning("[FactorService] 有效标的仅 %d 个（阈值 3），降级为单标的统计模式", len(valid_symbols))

    tear_sheet: dict[str, Any] | None = None
    if cross_section_ok:
        engine = get_alphalens_engine(quantiles=quantiles, periods=tuple(periods))
        try:
            tear_sheet = engine.run_full_tear_sheet(
                prices, factors, demeaned=True, group_adjust=False, zero_aware=False
            )
        except AlphalensError as e:
            logger.warning("[FactorService] Alphalens Tear Sheet 失败: %s，降级为单标的模式", e)
            tear_sheet = None

    main_factor_values: list[float | None] = []
    for idx in range(len(main_df)):
        fac_val = main_factor.iloc[idx] if idx < len(main_factor) else None
        safe_val = safe_float(fac_val)
        if safe_val is not None:
            main_factor_values.append(round(safe_val, 6))
        else:
            main_factor_values.append(None)

    # 全因子 IC 批量计算
    factor_engine_ic = get_factor_engine_and_api(source)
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
                ic_vals.append(safe_float(ic, default=0.0))
            ic_s = pd.Series(ic_vals)
            m, std = ic_s.mean(), ic_s.std()
            all_factors_ic.append(
                {
                    "name": item["label"],
                    "ic_mean": safe_float(round(m, 4), default=0.0),
                    "icir": safe_float(round(m / std, 4), default=0.0) if std > 0 else 0.0,
                    "ic_positive_rate": safe_float(round(float((ic_s > 0).mean() * 100), 2), default=0.0),
                }
            )
        except Exception as e:
            logger.warning("[FactorService] IC 计算跳过因子 %s: %s", item.get("value", "?"), e)

    all_factors_ic.sort(key=lambda x: abs(x["icir"]), reverse=True)

    quality_score = compute_quality_score(tear_sheet)
    quality_grade = score_to_grade(quality_score)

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
    """因子正交化分析。"""
    from backend.src.apps.strategies.infrastructure.factor_engine.analysis.orthogonal import OrthogonalAnalyzer

    source = source or "akshare"
    engine = get_factor_engine_and_api(source)

    all_factor_names = [target_factor] + control_factors
    unique_factor_names = list(dict.fromkeys(all_factor_names))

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
                    fac_num = safe_float(fac_val)
                    if fac_num is None:
                        continue
                    rows.append(
                        {
                            "date": date_str,
                            "asset": sym,
                            factor_name: fac_num,
                            "forward_return": safe_float(fwd_val),
                        }
                    )
            except Exception as e:
                logger.debug("[FactorService] 正交化: 标的 %s 因子 %s 获取失败: %s", sym, factor_name, e)
                continue
        if rows:
            factor_data[factor_name] = pd.DataFrame(rows)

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

    required_cols = [target_factor] + [c for c in control_factors if c in merged_df.columns]
    merged_df = merged_df.dropna(subset=required_cols)

    if len(merged_df) < 30:
        raise ValueError("有效数据不足 30 行，无法进行正交化分析")

    analyzer = OrthogonalAnalyzer(target_factor=target_factor, control_factors=control_factors, quantiles=quantiles)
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
    factors: list[Any],
    method: str,
    quantiles: int,
    periods: list[int],
    demeaned: bool,
    group_adjust: bool,
    zero_aware: bool,
) -> dict[str, Any]:
    """多因子组合分析。"""
    from backend.src.apps.backtest.infrastructure.alphalens_engine import _alphalens_available, get_alphalens_engine

    if not _alphalens_available:
        raise RuntimeError("Alphalens 库未安装，多因子分析不可用")

    engine = get_alphalens_engine(quantiles=quantiles, periods=tuple(periods))
    factor_names = [f.name for f in factors]
    n = len(factors)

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
    factors: list[Any],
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
    corr_values = corr_matrix.values.tolist()
    corr_values = [[safe_float(v, default=0.0) for v in row] for row in corr_values]

    return {
        "factors": factor_labels,
        "factor_ids": factor_ids,
        "correlation_matrix": corr_values,
        "method": method,
        "sample_size": int(len(corr_df)),
    }
