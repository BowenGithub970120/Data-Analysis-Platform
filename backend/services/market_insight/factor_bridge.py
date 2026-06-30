"""
factor_bridge — 因子分析反哺预测（Batch 5）

对 exogenous 特征做 PCA 降维，将因子得分作为新特征列注入 monthly_df。

设计：
- 独立于 factor_service.py（后者是截面因子分析，这里是时间序列特征降维）
- 使用 sklearn.decomposition.PCA
- 因子得分列命名：factor_1, factor_2, ...
- 仅当解释方差 >= 85% 时保留因子（最多 5 个）
- 处理缺失值：用该列均值填充（PCA 不支持 NaN）
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def compute_factor_scores(
    monthly_df: pd.DataFrame,
    feature_cols: list[str] | None = None,
    n_components: int | None = None,
    variance_threshold: float = 0.85,
    max_components: int = 5,
    target_col: str | None = None,
    fit_end_idx: int | None = None,
) -> tuple[pd.DataFrame, list[str], dict[str, Any]]:
    """
    对 exogenous 特征做 PCA 降维，返回注入因子得分的 DataFrame。

    Args:
        monthly_df: 原始月度数据（含 target_col）
        feature_cols: 用于 PCA 的特征列名列表。
                     为 None 时自动选择数值列（排除 target_col 和日期列）
        n_components: 固定因子个数。为 None 时按 variance_threshold 自动选择
        variance_threshold: 累计解释方差阈值（默认 0.85）
        max_components: 最多保留因子数（防止过度降维）
        target_col: 目标列名，用于自动选特征时排除。为 None 时从 runtime_config 获取
        fit_end_idx: 数据泄露修复：指定 StandardScaler/PCA 仅在 [:fit_end_idx] 上拟合，
                     而后 transform 整个数据集。None 时使用全部数据（向后兼容）。

    Returns:
        (df_with_factors, factor_cols, pca_info)
        - df_with_factors: 新增 factor_1, factor_2, ... 列的 DataFrame
        - factor_cols: 因子列名列表
        - pca_info: PCA 诊断信息（explained_variance_ratio_, n_components 等）
    """
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    df = monthly_df.copy().sort_values("date").reset_index(drop=True)

    # ── 自动选择特征列 ─────────────────────────────────────────────
    if feature_cols is None:
        exclude = {
            "date",
            "year_month",
            "month_num",
            "quarter_num",
            "country_sum",
            "other_countries",
            "total_import",
            "beef_arrive",
        }
        if target_col and target_col in df.columns:
            exclude.add(target_col)
        feature_cols = [col for col in df.columns if col not in exclude and pd.api.types.is_numeric_dtype(df[col])]

    if len(feature_cols) < 2:
        # 特征太少，不做 PCA
        return df, [], {"skipped": True, "reason": "less_than_2_features"}

    # ── 准备数据：填充缺失值 + 标准化 ─────────────────────────────
    X = df[feature_cols].copy()
    # 用列均值填充 NaN（简单但有效）
    X_filled = X.fillna(X.mean())
    # 标准化（PCA 对尺度敏感）
    scaler = StandardScaler()
    # P2: 仅在训练集部分拟合 scaler，避免测试集信息泄露到标准化参数
    if fit_end_idx is not None and 1 <= fit_end_idx < len(X_filled):
        scaler.fit(X_filled.iloc[:fit_end_idx])
    else:
        scaler.fit(X_filled)
    X_scaled = scaler.transform(X_filled)

    # ── 确定因子个数 ─────────────────────────────────────────────
    if n_components is None:
        # 先拟合全量 PCA 看解释方差（仅在训练集上确定主成分数）
        pca_full = PCA(n_components=min(len(feature_cols), max_components))
        if fit_end_idx is not None and 1 <= fit_end_idx < len(X_scaled):
            pca_full.fit(X_scaled[:fit_end_idx])
        else:
            pca_full.fit(X_scaled)
        cumvar = np.cumsum(pca_full.explained_variance_ratio_)
        n_components = int(np.argmax(cumvar >= variance_threshold) + 1)
        n_components = max(1, min(n_components, max_components, len(feature_cols)))

    # ── 拟合 PCA 并计算因子得分 ─────────────────────────────────
    pca = PCA(n_components=n_components)
    # P2: 仅在训练集上拟合 PCA，transform 全部数据
    if fit_end_idx is not None and 1 <= fit_end_idx < len(X_scaled):
        pca.fit(X_scaled[:fit_end_idx])
    else:
        pca.fit(X_scaled)
    factor_scores = pca.transform(X_scaled)  # shape: (n_samples, n_components)

    # ── 注入 DataFrame ──────────────────────────────────────────
    factor_cols = [f"factor_{i + 1}" for i in range(n_components)]
    for i, col in enumerate(factor_cols):
        df[col] = factor_scores[:, i]

    pca_info = {
        "n_components": n_components,
        "explained_variance_ratio": pca.explained_variance_ratio_.tolist(),
        "cumulative_variance": float(np.cumsum(pca.explained_variance_ratio_)[-1]),
        "feature_cols_used": feature_cols,
        "variance_threshold": variance_threshold,
    }
    return df, factor_cols, pca_info


def should_use_factor_scores(
    monthly_df: pd.DataFrame,
    target_col: str,
    runtime_config: dict[str, Any],
) -> bool:
    """
    判断是否应该使用因子得分（基于配置开关和数据条件）。

    启用条件：
    1. runtime_config["use_factor_scores"] = True（前端开关）
    2. 特征列数 >= 2（否则 PCA 无意义）
    3. 样本量 >= 12（PCA 需要足够样本）
    """
    if not runtime_config.get("use_factor_scores", False):
        return False
    numeric_cols = [
        col for col in monthly_df.columns if col != target_col and pd.api.types.is_numeric_dtype(monthly_df[col])
    ]
    if len(numeric_cols) < 2:
        return False
    non_na = monthly_df[target_col].dropna()
    if len(non_na) < 12:
        return False
    return True
