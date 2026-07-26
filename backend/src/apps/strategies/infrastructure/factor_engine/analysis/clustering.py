# ── factor_engine/analysis/clustering.py ────────────────────────────────────
# 因子聚类分析（层次聚类 + 可选 KMeans）
# Phase 1 新增：基于载荷矩阵对标的做层次聚类，返回树状图 + 聚类标签
# =============================================================================

import numpy as np
from scipy.cluster.hierarchy import fcluster, leaves_list, linkage
from scipy.spatial.distance import pdist


def run_factor_clustering(
    loadings: list[list[float]],
    labels: list[str],
    method: str = "ward",
    n_clusters: int | None = None,
) -> dict:
    """
    基于载荷矩阵对标的做层次聚类。

    Parameters
    ----------
    loadings : list[list[float]]
        载荷矩阵，shape = (n_assets, n_components)
    labels : list[str]
        标的名称列表，与 loadings 行对齐
    method : str
        层次聚类连接方法（ward / complete / average / single）
    n_clusters : int | None
        指定聚类数。None 时自动取 silhouette 最优（2~6 范围搜索）

    Returns
    -------
    dict
        {
            "labels": ["000001.SZ", ...],        # 标的名称
            "cluster_ids": [1, 1, 2, ...],       # 聚类归属
            "n_clusters": 2,
            "linkage": [[i, j, dist, count], ...], # 层次聚类链接矩阵
            "dendro_order": [3, 0, 1, 2, ...],    # 树状图叶子排列
            "method": "ward"
        }
    """
    arr = np.array(loadings, dtype=float)
    if arr.ndim != 2 or arr.shape[0] < 2:
        return {
            "labels": labels,
            "cluster_ids": [1] * len(labels),
            "n_clusters": 1,
            "linkage": [],
            "dendro_order": list(range(len(labels))),
            "method": method,
        }

    # 层次聚类
    Z = linkage(pdist(arr), method=method)

    # 确定聚类数
    if n_clusters is None:
        n_clusters = _auto_n_clusters(arr, Z)

    cluster_ids = fcluster(Z, t=n_clusters, criterion="maxclust").tolist()
    dendro_order = leaves_list(Z).tolist()

    # linkage 矩阵转为可序列化列表
    linkage_list = Z.tolist()

    return {
        "labels": labels[: arr.shape[0]],
        "cluster_ids": cluster_ids,
        "n_clusters": int(n_clusters),
        "linkage": linkage_list,
        "dendro_order": dendro_order,
        "method": method,
    }


def _auto_n_clusters(arr: np.ndarray, Z: np.ndarray) -> int:
    """
    简易自动聚类数选择：在 2~6 之间搜索，
    使用类内方差 / 总方差 比（越小越好）来选最优 k。
    """
    from scipy.cluster.hierarchy import fcluster

    best_k = 2
    best_score = float("inf")
    total_var = np.var(arr, axis=0).sum()

    for k in range(2, min(7, arr.shape[0] + 1)):
        labels = fcluster(Z, t=k, criterion="maxclust")
        # 类内方差
        within_var = 0.0
        for c in range(1, k + 1):
            mask = labels == c
            if mask.sum() <= 1:
                continue
            within_var += np.var(arr[mask], axis=0).sum() * mask.sum()
        ratio = within_var / (total_var * arr.shape[0]) if total_var > 0 else 1.0
        if ratio < best_score:
            best_score = ratio
            best_k = k

    return best_k
