"""
因子分析 — 高级稳健性子路由（Phase 1/2）
========================================
从 factor_router_advanced.py 拆分而来。

端点清单：
  POST /robustness   因子稳定性分析（滚动IC + 环境分层 + 参数敏感性）
  POST /clustering   因子聚类分析（层次聚类树状图）
  POST /attribution  因子归因分析（方差分解）
  POST /lifecycle    因子生命周期分析（滚动IC + PELT变点检测）
  POST /bootstrap    Bootstrap IC 检验（重抽样 → 分布 → p-value）
  POST /event-study  事件驱动分析（因子极端值事件）
"""

import logging

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException, Request

from backend.src.apps.strategies.api._factor_models import (
    AttributionRequest,
    BootstrapRequest,
    ClusteringRequest,
    EventStudyRequest,
    LifecycleRequest,
    RobustnessRequest,
)
from backend.src.shared.core.permissions import require_perm_async
from backend.src.shared.core.safe_api import safe_api_call

logger = logging.getLogger(__name__)

router = APIRouter()


# ── 共享辅助：获取因子序列 + 价格序列 ─────────────────────────────────


def _get_factor_and_price(source: str, symbol: str, period: str, count: int, factor_name: str):
    """获取因子序列和价格序列的通用辅助函数。"""
    from backend.src.apps.strategies.infrastructure.factor.service import _get_factor_engine_and_api

    factor_engine = _get_factor_engine_and_api(source or "akshare")
    main_df = factor_engine.get_kline_data(symbol, period, count)
    if main_df.empty:
        raise ValueError(f"无法获取 {symbol} 的K线数据")

    main_factor = factor_engine.compute_factor(main_df, factor_name)
    if main_factor is None:
        raise ValueError(f"因子 {factor_name} 计算失败")

    price_series = main_df["close"].tolist()
    factor_median = float(main_factor.median()) if not main_factor.empty else 0.0
    factor_series = main_factor.fillna(factor_median).tolist()

    return factor_series, price_series


# ── Phase 1 高级分析 ──────────────────────────────────────────────────


@router.post("/robustness", summary="因子稳定性分析（滚动IC + 环境分层 + 参数敏感性）")
@require_perm_async("strategies:factor-robustness:analyze")
async def analyze_robustness(
    request: Request,
    req: RobustnessRequest,
):
    """
    稳定性分析端点：
    - 滚动窗口 IC（6m/1y/2y）
    - 市场环境分层（牛/熊/震荡）
    - 市值/行业分组 IC
    - 参数敏感性热力图（窗口 × 预测期）
    """
    from backend.src.apps.strategies.infrastructure.factor_engine.analysis.robustness import run_robustness_analysis

    def _analyze():
        factor_series, price_series = _get_factor_and_price(
            req.source, req.symbol, req.period, req.count, req.factor_name
        )
        return run_robustness_analysis(factor_series, price_series, req.forward_days)

    data = safe_api_call(_analyze, error_msg="稳定性分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "稳定性分析完成",
    }


@router.post("/clustering", summary="因子聚类分析（层次聚类树状图）")
@require_perm_async("strategies:factor-clustering:analyze")
async def analyze_clustering(
    request: Request,
    req: ClusteringRequest,
):
    """
    基于载荷矩阵对标的做层次聚类，返回树状图数据和聚类标签。
    需要先调用 /loadings 获取载荷矩阵，再传入此端点。
    """
    from backend.src.apps.strategies.infrastructure.factor_engine.analysis.clustering import run_factor_clustering

    def _analyze():
        if not req.loadings or len(req.loadings) < 2:
            raise ValueError("载荷矩阵至少需要 2 行（2 个标的）")

        return run_factor_clustering(
            loadings=req.loadings,
            labels=req.labels,
            method=req.method,
            n_clusters=req.n_clusters,
        )

    data = safe_api_call(_analyze, error_msg="聚类分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "聚类分析完成",
    }


@router.post("/attribution", summary="因子归因分析（方差分解）")
@require_perm_async("strategies:factor-attribution:analyze")
async def analyze_attribution(
    request: Request,
    req: AttributionRequest,
):
    """
    基于载荷矩阵和评分，计算各公因子对综合评分的贡献度（方差分解）。
    """
    from backend.src.apps.strategies.infrastructure.factor_engine.analysis.attribution import run_factor_attribution

    def _analyze():
        if not req.loadings or not req.explained_variance:
            raise ValueError("载荷矩阵和方差贡献不能为空")

        return run_factor_attribution(
            loadings=req.loadings,
            explained_variance=req.explained_variance,
            score_rank=req.score_rank,
            factor_names=req.factor_names,
        )

    data = safe_api_call(_analyze, error_msg="归因分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "归因分析完成",
    }


# ── Phase 2 高级分析 ──────────────────────────────────────────────────


@router.post("/lifecycle", summary="因子生命周期分析（滚动IC + PELT变点检测）")
@require_perm_async("strategies:factor-lifecycle:analyze")
async def analyze_lifecycle(
    request: Request,
    req: LifecycleRequest,
):
    """
    因子生命周期分析：
    - 滚动 IC 时序
    - PELT 变点检测（因子结构变化）
    - 生命周期统计（stable / declining / recovering）
    """
    from backend.src.apps.strategies.infrastructure.factor_engine.analysis.lifecycle import run_lifecycle_analysis

    def _analyze():
        factor_series, price_series = _get_factor_and_price(
            req.source, req.symbol, req.period, req.count, req.factor_name
        )
        return run_lifecycle_analysis(factor_series, price_series, req.forward_days)

    data = safe_api_call(_analyze, error_msg="生命周期分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "生命周期分析完成",
    }


@router.post("/bootstrap", summary="Bootstrap IC 检验（重抽样 → 分布 → p-value）")
@require_perm_async("strategies:factor-bootstrap:analyze")
async def analyze_bootstrap(
    request: Request,
    req: BootstrapRequest,
):
    """
    Bootstrap 检验：
    - IC 均值重抽样分布
    - 双侧 p-value
    - 95% 置信区间
    """
    from backend.src.apps.strategies.infrastructure.factor_engine.analysis.bootstrap import run_bootstrap_analysis

    def _analyze():
        factor_series, price_series = _get_factor_and_price(
            req.source, req.symbol, req.period, req.count, req.factor_name
        )

        # 计算 IC 序列（步长=1）
        n = len(factor_series)
        forward_days = req.forward_days
        ic_series: list[float] = []
        window = min(20, n // 5)
        for i in range(window, n - forward_days):
            f_seg = np.array(factor_series[max(0, i - window) : i + 1], dtype=float)
            p_seg = np.array(price_series[max(0, i - window) : i + 1], dtype=float)
            fwd = np.full(len(f_seg), float("nan"))
            for j in range(len(f_seg) - forward_days):
                if p_seg[j] > 0:
                    fwd[j] = (p_seg[j + forward_days] - p_seg[j]) / p_seg[j]
            valid = np.isfinite(f_seg) & np.isfinite(fwd)
            if valid.sum() >= 5:
                ic = float(
                    np.corrcoef(
                        pd.Series(f_seg[valid]).rank(),
                        pd.Series(fwd[valid]).rank(),
                    )[0, 1]
                )
                if np.isfinite(ic):
                    ic_series.append(ic)

        return run_bootstrap_analysis(ic_series, req.n_bootstrap)

    data = safe_api_call(_analyze, error_msg="Bootstrap 检验失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "Bootstrap 检验完成",
    }


@router.post("/event-study", summary="事件驱动分析（因子极端值事件）")
@require_perm_async("strategies:factor-event-study:analyze")
async def analyze_event_study(
    request: Request,
    req: EventStudyRequest,
):
    """
    事件驱动分析：
    - 因子极端值事件识别
    - 事件前后收益统计
    - 事件窗口收益曲线
    """
    from backend.src.apps.strategies.infrastructure.factor_engine.analysis.event_study import run_event_study

    def _analyze():
        factor_series, price_series = _get_factor_and_price(
            req.source, req.symbol, req.period, req.count, req.factor_name
        )
        return run_event_study(factor_series, price_series, req.n_std, req.forward_days)

    data = safe_api_call(_analyze, error_msg="事件驱动分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": "事件驱动分析完成",
    }
