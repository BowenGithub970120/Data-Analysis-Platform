# ── factor_engine/analysis/attribution.py ────────────────────────────────────
# 因子归因分析（方差分解）
# Phase 1 新增：基于载荷矩阵和评分，计算各公因子对总评分的贡献度
# =============================================================================

import numpy as np


def run_factor_attribution(
    loadings: list[list[float]],
    explained_variance: list[float],
    score_rank: list[dict],
    factor_names: list[str] | None = None,
) -> dict:
    """
    基于载荷矩阵和方差贡献，计算各公因子对综合评分的贡献度。

    Parameters
    ----------
    loadings : list[list[float]]
        载荷矩阵，shape = (n_assets, n_components)
    explained_variance : list[float]
        各公因子方差贡献率
    score_rank : list[dict]
        评分排名，每项含 symbol / score / components
    factor_names : list[str] | None
        公因子名称。None 时自动命名 F1, F2, ...

    Returns
    -------
    dict
        {
            "factor_names": ["F1", "F2", ...],
            "contributions": [0.45, 0.32, ...],     # 各因子贡献度（绝对值）
            "contribution_pct": [0.35, 0.25, ...],   # 各因子贡献占比（归一化到 100%）
            "top_factor": "F1",                       # 最大贡献因子
            "top_contribution_pct": 0.35,
            "score_variance": 0.123                   # 综合评分方差
        }
    """
    arr = np.array(loadings, dtype=float)
    ev = np.array(explained_variance, dtype=float)
    n_comp = arr.shape[1] if arr.ndim == 2 else 0

    if n_comp == 0:
        return {
            "factor_names": [],
            "contributions": [],
            "contribution_pct": [],
            "top_factor": None,
            "top_contribution_pct": 0.0,
            "score_variance": 0.0,
        }

    # 因子名称
    if factor_names is None:
        factor_names = [f"F{i + 1}" for i in range(n_comp)]

    # 贡献度计算：explained_variance × 平均载荷绝对值
    # 归一化方差贡献
    total_ev = ev.sum() if ev.sum() > 0 else 1.0
    ev_normalized = ev / total_ev

    # 每个因子的平均载荷强度
    avg_loading = np.mean(np.abs(arr), axis=0)  # shape: (n_comp,)

    # 综合贡献度 = 方差权重 × 载荷强度
    contributions = ev_normalized * avg_loading

    # 归一化为百分比
    total_contrib = contributions.sum() if contributions.sum() > 0 else 1.0
    contribution_pct = (contributions / total_contrib).tolist()

    # 综合评分方差
    scores = [r.get("score", 0.0) for r in score_rank] if score_rank else []
    score_variance = float(np.var(scores)) if len(scores) >= 2 else 0.0

    # 最大贡献因子
    top_idx = int(np.argmax(contributions))
    top_contribution_pct = contribution_pct[top_idx]

    return {
        "factor_names": factor_names[:n_comp],
        "contributions": contributions.tolist(),
        "contribution_pct": contribution_pct,
        "top_factor": factor_names[top_idx],
        "top_contribution_pct": round(top_contribution_pct, 4),
        "score_variance": round(score_variance, 6),
    }
