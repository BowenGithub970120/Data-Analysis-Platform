"""
因子预处理 — 中性化

市值/行业/Barra 因子中性化，按截面 OLS 回归取残差。
"""

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def market_value_neutralization(
    df: pd.DataFrame,
    factor_list: list[str],
    market_cap_col: str = "total_mv",
) -> pd.DataFrame:
    """市值对数中性化 (按截面 OLS 回归取残差)

    每个截面: y = factor值, X = log(市值), 回归后取残差作为中性化后的因子值。

    Args:
        df: 含因子列和市值列的 DataFrame, 需有 date 列
        factor_list: 要中性化的因子列名列表
        market_cap_col: 市值列名, 默认 'total_mv'
    """
    try:
        import statsmodels.api as sm
    except ImportError:
        logger.warning("statsmodels 未安装, 市值中性化跳过。pip install statsmodels")
        return df

    group_key = "date" if "date" in df.columns else None
    if not group_key or market_cap_col not in df.columns:
        logger.warning(f"缺少 date 列或 {market_cap_col} 列, 市值中性化跳过")
        return df

    def process_group(group):
        X = group[market_cap_col].apply(np.log)
        X = sm.add_constant(X)
        for f in factor_list:
            if f not in group.columns:
                continue
            y = group[f]
            try:
                model = sm.OLS(y, X, missing="drop").fit()
                group[f] = model.resid.reindex(group.index)
            except Exception as e:
                logger.warning(f"市值中性化失败 (factor={f}): {e}")
        return group

    return df.groupby(group_key, group_keys=False).apply(process_group)


def industry_neutralization(
    df: pd.DataFrame,
    factor_list: list[str],
    industry_col: str = "industry",
) -> pd.DataFrame:
    """行业中性化 (按截面虚拟变量 OLS 回归取残差)

    Args:
        df: 含因子列和行业列的 DataFrame
        factor_list: 要中性化的因子列名列表
        industry_col: 行业列名, 默认 'industry'
    """
    try:
        import statsmodels.api as sm
    except ImportError:
        logger.warning("statsmodels 未安装, 行业中性化跳过。pip install statsmodels")
        return df

    group_key = "date" if "date" in df.columns else None
    if not group_key or industry_col not in df.columns:
        logger.warning(f"缺少 date 列或 {industry_col} 列, 行业中性化跳过")
        return df

    industry_dummies = pd.get_dummies(df[industry_col], prefix="industry")

    def process_group(group):
        X_data = industry_dummies.loc[group.index]
        X = sm.add_constant(X_data)
        for factor in factor_list:
            if factor not in group.columns:
                continue
            y = group[factor].values
            try:
                model = sm.OLS(y, X, missing="drop").fit()
                group[factor] = model.resid
            except Exception as e:
                logger.warning(f"行业中性化失败 (factor={factor}): {e}")
        return group

    return df.groupby(group_key, group_keys=False).apply(process_group)


def barra_neutralization(
    df: pd.DataFrame,
    factor_list: list[str],
    barra_factor_cols: list[str] | None = None,
) -> pd.DataFrame:
    """Barra 因子中性化 (按截面, 对每个 Barra 因子单独 OLS 回归取残差)

    Args:
        df: 含因子列和 Barra 因子列的 DataFrame
        factor_list: 要中性化的因子列名列表
        barra_factor_cols: Barra 因子列名列表（需已在 df 中，由调用方负责合并）
    """
    try:
        import statsmodels.api as sm
    except ImportError:
        logger.warning("statsmodels 未安装, Barra 中性化跳过。pip install statsmodels")
        return df

    if not barra_factor_cols:
        return df

    group_key = "date" if "date" in df.columns else None
    if not group_key:
        return df

    def process_group(group):
        for f in factor_list:
            if f not in group.columns:
                continue
            Y = group[f]
            for barra in barra_factor_cols:
                if barra not in group.columns:
                    continue
                X = sm.add_constant(group[barra])
                try:
                    group[f] = sm.OLS(Y, X, missing="drop").fit().resid
                    Y = group[f]  # 更新 Y 用于下一个 Barra 因子
                except Exception as e:
                    logger.warning(f"Barra 中性化失败 (factor={f}, barra={barra}): {e}")
        return group

    return df.groupby(group_key, group_keys=False).apply(process_group)
