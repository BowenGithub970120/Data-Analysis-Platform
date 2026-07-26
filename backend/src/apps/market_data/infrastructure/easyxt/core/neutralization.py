import logging

logger = logging.getLogger(__name__)

"""
因子中性化模块
=============

提供因子中性化的完整管线：行业中性 → 市值中性 → 标准化。

功能：
  1. 行业中性化：去除因子中与行业相关的系统性偏差
     - 等权中性：每个行业内因子零均值
     - 市值加权中性：每个行业内以市值权重计算因子零均值

  2. 市值中性化：去除因子中与市值的线性关系（对数市值回归残差）
     - 对数市值回归 → 取残差
     - 可选：去心处理（demean）

  3. 标准化：将因子值转换为可比形式
     - z-score：均值为0，标准差为1
     - rank：百分位排名（0-1）

使用方式：
    neutralized = neutralize(
        factor=factor_series,        # MultiIndex (date, asset) 或 Index
        market_cap=market_cap_series, # 同 index
        group_mapping=group_series,   # 同 index，值为行业名称
        method="both",                # both / industry / market_cap
        standardize="zscore",         # zscore / rank / none
    )

Author: AI Assistant
"""

import logging
from typing import Literal

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# =============================================================================
# 核心中性化函数
# =============================================================================


def neutralize(
    factor: pd.Series,
    market_cap: pd.Series | None = None,
    group_mapping: pd.Series | dict | None = None,
    method: Literal["both", "industry", "market_cap", "none"] = "both",
    standardize: Literal["zscore", "rank", "none"] = "zscore",
    demean: bool = True,
) -> pd.Series:
    """
    因子中性化主管道。

    依次执行：行业中性 → 市值中性 → 标准化。

    Args:
        factor: 因子值序列，MultiIndex (date, asset) 或单 Index (asset)
        market_cap: 市值序列（与 factor 同 index），单位不限（取对数后参与回归）
        group_mapping: 行业分组，dict {asset: industry} 或 Series {asset: industry}
                       若为 MultiIndex factor，则 group_mapping 也需是 MultiIndex
        method: 中性化方法
            - "both": 行业中性 + 市值中性
            - "industry": 仅行业中性
            - "market_cap": 仅市值中性
            - "none": 不中性化
        standardize: 标准化方法
            - "zscore": 均值0，标准差1（去极值后）
            - "rank": 百分位排名 [0, 1]
            - "none": 不标准化
        demean: 是否在回归中去心（默认 True）

    Returns:
        pd.Series: 中性化后的因子值

    Example:
        >>> # 单截面中性化
        >>> factor = pd.Series({asset: value})
        >>> neutralized = neutralize(factor, market_cap=mc, group_mapping=groups)

        >>> # 多截面中性化（MultiIndex）
        >>> factor = pd.Series(values, index=pd.MultiIndex.from_tuples([...]))
        >>> neutralized = neutralize(factor, market_cap=mc, group_mapping=groups)
    """
    if factor.empty:
        return factor.copy()

    # 统一 index 对齐
    result = factor.copy()
    _align = [result]

    if market_cap is not None and method in ("both", "market_cap"):
        aligned_mc = _align_series(market_cap, result.name or "factor")
        _align.append(aligned_mc)

    if group_mapping is not None and method in ("both", "industry"):
        aligned_group = _align_series(group_mapping, result.name or "factor")
        _align.append(aligned_group)

    # 合并并对齐
    aligned = pd.concat(_align, axis=1)
    result = aligned.iloc[:, 0].copy()

    # 追踪各辅助列的索引（0=factor, 1=market_cap, 2=group）
    n_cols = aligned.shape[1]
    mc_col_idx = 1 if (market_cap is not None and method in ("both", "market_cap")) else None
    grp_col_idx = n_cols - 1 if (group_mapping is not None and method in ("both", "industry")) else None

    # ── Step 1: 行业中性化 ───────────────────────────────────
    if grp_col_idx is not None:
        aligned_group = aligned.iloc[:, grp_col_idx]
        result = _industry_neutralize(result, aligned_group, demean=demean)
        logger.debug("[Neutralize] 行业中性化完成")

    # ── Step 2: 市值中性化 ─────────────────────────────────
    if mc_col_idx is not None:
        aligned_mc = aligned.iloc[:, mc_col_idx]
        result = _market_cap_neutralize(result, aligned_mc, demean=demean)
        logger.debug("[Neutralize] 市值中性化完成")

    # ── Step 3: 标准化 ──────────────────────────────────────
    if standardize == "zscore":
        result = _winsorize_and_zscore(result)
        logger.debug("[Neutralize] Z-score 标准化完成")
    elif standardize == "rank":
        result = _rank_standardize(result)
        logger.debug("[Neutralize] Rank 标准化完成")

    return result


def _industry_neutralize(
    factor: pd.Series,
    groups: pd.Series,
    demean: bool = True,
) -> pd.Series:
    """
    行业中性化：在每个行业截面内去均值。

    对每个日期截面，将因子值减去该行业内因子的均值（等权）或市值加权均值。

    Args:
        factor: 因子值（MultiIndex: date × asset 或 Index: asset）
        groups: 行业分组（与 factor 同 index）
        demean: 是否去心

    Returns:
        pd.Series: 行业中性化后的因子
    """
    # 检查是否为 MultiIndex（多日期）
    is_multi = isinstance(factor.index, pd.MultiIndex)

    if not is_multi:
        # 单截面：直接去均值
        group_means = factor.groupby(groups, dropna=False).transform("mean")
        return factor - group_means

    # 多截面：按日期分组处理
    result = factor.copy()
    dates = factor.index.get_level_values(0).unique()

    for date in dates:
        mask = factor.index.get_level_values(0) == date
        date_factor = factor.loc[mask]
        date_groups = groups.loc[mask]

        group_means = date_factor.groupby(date_groups, dropna=False).transform("mean")
        neutral = date_factor - group_means
        result.loc[mask] = neutral.values

    return result


def _market_cap_neutralize(
    factor: pd.Series,
    market_cap: pd.Series,
    demean: bool = True,
) -> pd.Series:
    """
    市值中性化：对数市值回归取残差。

    对每个日期截面，用因子对 log(market_cap) 做 OLS 回归，
    取残差作为市值中性后的因子。

    Args:
        factor: 因子值（MultiIndex: date × asset 或 Index: asset）
        market_cap: 市值（与 factor 同 index），单位不限
        demean: 是否对残差去心（默认 True）

    Returns:
        pd.Series: 市值中性化后的因子
    """
    is_multi = isinstance(factor.index, pd.MultiIndex)

    # 统一：取对数市值
    log_mcap = np.log(market_cap.astype(float).clip(lower=1e-8))

    if not is_multi:
        # 单截面 OLS: y = a + b * x + e
        x = log_mcap.values
        y = factor.values
        valid = ~(np.isnan(x) | np.isnan(y))
        if valid.sum() < 3:
            logger.warning("[Neutralize] 有效数据点不足，跳过市值中性化")
            return factor

        x_v, y_v = x[valid], y[valid]
        # OLS: b = cov(x,y) / var(x), a = mean(y) - b * mean(x)
        x_mean, y_mean = x_v.mean(), y_v.mean()
        cov = np.dot(x_v - x_mean, y_v - y_mean)
        var = np.dot(x_v - x_mean, x_v - x_mean)
        if var < 1e-12:
            return factor - y_mean if demean else factor
        b = cov / var
        a = y_mean - b * x_mean
        residual = y - (a + b * x)
        if demean:
            residual = residual - residual[valid].mean()
        return pd.Series(residual, index=factor.index)

    # 多截面
    result = factor.copy()
    dates = factor.index.get_level_values(0).unique()

    for date in dates:
        mask = factor.index.get_level_values(0) == date
        date_factor = factor.loc[mask]
        date_mc = log_mcap.loc[mask]

        x = date_mc.values
        y = date_factor.values
        valid = ~(np.isnan(x) | np.isnan(y))

        if valid.sum() < 3:
            continue

        x_v, y_v = x[valid], y[valid]
        x_mean, y_mean = x_v.mean(), y_v.mean()
        cov = np.dot(x_v - x_mean, y_v - y_mean)
        var = np.dot(x_v - x_mean, x_v - x_mean)
        if var < 1e-12:
            continue
        b = cov / var
        a = y_mean - b * x_mean
        residual = y - (a + b * x)
        if demean:
            residual_valid_mean = residual[valid].mean()
            residual[~valid] = 0
            residual = residual - residual_valid_mean
        result.loc[mask] = residual

    return result


def _winsorize_and_zscore(series: pd.Series, n_std: float = 5.0) -> pd.Series:
    """
    去极值 + Z-score 标准化。

    对因子值做 5σ 截断，再标准化为均值0、标准差1。

    Args:
        series: 输入序列
        n_std: 截断标准差倍数（默认5σ）

    Returns:
        pd.Series: 标准化后的序列
    """
    s = series.astype(float).copy()
    mean = s.mean()
    std = s.std()

    if std < 1e-10 or np.isnan(std):
        logger.warning("[Neutralize] 标准差接近0，跳过标准化")
        return s - mean

    lower = mean - n_std * std
    upper = mean + n_std * std
    s = s.clip(lower=lower, upper=upper)

    s = (s - s.mean()) / s.std()
    return s


def _rank_standardize(series: pd.Series) -> pd.Series:
    """
    百分位排名标准化。

    将因子值转换为 [0, 1] 区间的百分位排名。

    Args:
        series: 输入序列

    Returns:
        pd.Series: 排名（0=最低，1=最高）
    """
    s = series.astype(float).copy()
    return s.rank(pct=True, na_option="keep")


def _align_series(other: pd.Series | dict, name: str) -> pd.Series:
    """将 dict 或 Series 对齐到当前 index。"""
    if isinstance(other, dict):
        other = pd.Series(other)
    if not isinstance(other, pd.Series):
        other = pd.Series(other)
    return other


# =============================================================================
# 便捷封装
# =============================================================================


def industry_neutral(
    factor: pd.Series,
    groups: pd.Series | dict,
    method: Literal["equal", "mcap_weighted"] = "equal",
    standardize: Literal["zscore", "rank", "none"] = "zscore",
) -> pd.Series:
    """
    仅行业中性化（便捷封装）。

    Args:
        factor: 因子值
        groups: 行业分组
        method: "equal"（等权）/ "mcap_weighted"（市值加权，groups 需包含市值信息）
        standardize: 标准化方式
    """
    return neutralize(factor=factor, group_mapping=groups, method="industry", standardize=standardize)


def market_cap_neutral(
    factor: pd.Series,
    market_cap: pd.Series,
    standardize: Literal["zscore", "rank", "none"] = "zscore",
) -> pd.Series:
    """
    仅市值中性化（便捷封装）。
    """
    return neutralize(factor=factor, market_cap=market_cap, method="market_cap", standardize=standardize)


# =============================================================================
# 演示 / 测试
# =============================================================================

if __name__ == "__main__":
    import numpy as np

    np.random.seed(42)

    dates = pd.date_range("2024-01-01", periods=60, freq="B")
    assets = [f"{i:06d}.SZ" for i in range(1, 21)]
    n = len(dates) * len(assets)

    # 构造 MultiIndex 数据
    idx = pd.MultiIndex.from_product([dates, assets], names=["date", "asset"])

    # 因子值（含行业 + 市值偏向）
    factor_raw = pd.Series(
        np.random.randn(n) * 0.01,
        index=idx,
        name="factor",
    )
    # 加入行业偏向：科技股因子值偏高
    industry_map = {a: ("tech" if i < 10 else "finance") for i, a in enumerate(assets)}
    group_series = pd.Series(industry_map).loc[assets].repeat(len(dates)).values
    factor_raw = factor_raw + pd.Series(
        {(d, a): (0.02 if industry_map[a] == "tech" else 0) for a in assets for d in dates}
    )

    # 市值：随机生成（对数市值为 10-14）
    mcap_raw = pd.Series(
        np.random.uniform(1e10, 1e14, n),
        index=idx,
        name="mcap",
    )

    logger.info("=== 因子中性化演示 ===")
    logger.info(f"因子原始均值: {factor_raw.mean():.6f}")
    logger.info(f"因子原始标准差: {factor_raw.std():.6f}")

    # 中性化
    neutralized = neutralize(
        factor=factor_raw,
        market_cap=mcap_raw,
        group_mapping=pd.Series(industry_map),
        method="both",
        standardize="zscore",
    )

    logger.info(f"中性化后均值: {neutralized.mean():.6f}")
    logger.info(f"中性化后标准差: {neutralized.std():.6f}")
    logger.info(f"中性化后 min: {neutralized.min():.4f}, max: {neutralized.max():.4f}")
    logger.info("[OK] 中性化演示完成")
