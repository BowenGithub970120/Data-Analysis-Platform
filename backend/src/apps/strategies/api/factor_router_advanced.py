"""
因子分析路由 — 高级分析端点（Phase 0/1/2）
============================================
路由前缀: /api/v1/factor

端点:
  POST /suitability           因子适合性检验（Bartlett + KMO）
  POST /loadings              因子载荷矩阵（PCA / EFA）
  POST /score                 因子综合评分排名
  POST /cost-analysis         实盘可行性评估（交易成本 + 容量）
  POST /batch-scan            批量因子扫描
  POST /robustness            因子稳定性分析
  POST /clustering            因子聚类分析
  POST /attribution           因子归因分析
  POST /lifecycle             因子生命周期分析
  POST /bootstrap             Bootstrap IC 检验
  POST /event-study           事件驱动分析
  POST /analyze               统一分析入口（智能路由）
"""

import asyncio
import logging

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from backend.src.apps.strategies.api._factor_models import (
    AttributionRequest,
    BatchScanRequest,
    BootstrapRequest,
    ClusteringRequest,
    CostAnalysisRequest,
    EventStudyRequest,
    LifecycleRequest,
    LoadingsRequest,
    RobustnessRequest,
    ScoreRequest,
    SuitabilityRequest,
)
from backend.src.apps.strategies.infrastructure.factor.service import FactorService, get_factor_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.safe_api import safe_api_call
from backend.src.shared.schemas.factor import (
    CorrelationRequest,
    MultiFactorRequest,
    OrthogonalRequest,
    SingleTearSheetRequest,
    UnifiedAnalysisRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["因子分析 — 高级分析"],
    dependencies=[Depends(get_current_user)],
)


# ── Phase 0 组合模型 ──────────────────────────────────────────────────────────


@router.post("/suitability", summary="因子适合性检验（Bartlett + KMO）")
async def check_suitability(
    req: SuitabilityRequest,
    service: FactorService = Depends(get_factor_service),
):
    """Bartlett 球形检验 + KMO 取样充分性检验，判断因子数据是否适合进行因子分析。"""
    from backend.src.apps.strategies.infrastructure import factor_service as fs

    def _check():
        try:
            data = fs.run_suitability_check(
                symbols=req.symbols,
                factor_name=req.factor_name,
                period=req.period,
                count=req.count,
                source=req.source,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_check, error_msg="适合性检验失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"适合性检验完成（KMO={data.get('kmo', '-'):.3f}，Bartlett p={data.get('bartlett_p', '-')}）"
        if isinstance(data.get("kmo"), float)
        else "适合性检验完成",
    }


@router.post("/loadings", summary="因子载荷矩阵（PCA / EFA）")
async def get_factor_loadings(
    req: LoadingsRequest,
    service: FactorService = Depends(get_factor_service),
):
    """计算因子载荷矩阵（PCA 或 EFA），返回各标的在公因子上的载荷。"""
    from backend.src.apps.strategies.infrastructure import factor_service as fs

    def _get():
        try:
            data = fs.run_factor_loadings(
                symbols=req.symbols,
                factor_name=req.factor_name,
                period=req.period,
                count=req.count,
                extract_method=req.extract_method,
                rotation=req.rotation,
                source=req.source,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_get, error_msg="载荷矩阵计算失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": (
            f"载荷矩阵计算完成：提取 {data.get('n_components', '?')} 个公因子，"
            f"累计方差贡献 {data.get('cumulative_variance', 0):.1%}"
        ),
    }


@router.post("/score", summary="因子综合评分排名")
async def calc_factor_score(
    req: ScoreRequest,
    service: FactorService = Depends(get_factor_service),
):
    """计算各标的因子综合评分，返回排名表（可基于方差贡献加权 / 等权 / IC 加权）。"""
    from backend.src.apps.strategies.infrastructure import factor_service as fs

    def _calc():
        try:
            data = fs.run_factor_score(
                symbols=req.symbols,
                factor_name=req.factor_name,
                period=req.period,
                count=req.count,
                score_method=req.score_method,
                loadings=req.loadings,
                explained_variance=req.explained_variance,
                source=req.source,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_calc, error_msg="因子评分计算失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"因子评分完成：{data.get('n_assets', '?')} 个标的（{data.get('method', '?')}加权）",
    }


@router.post("/cost-analysis", summary="实盘可行性评估（交易成本 + 容量）")
async def analyze_cost(
    req: CostAnalysisRequest,
    service: FactorService = Depends(get_factor_service),
):
    """
    基于单因子分析结果估算实盘可行性：
    - 换手率（复用 Alphalens）
    - 净收益 = 毛收益 - 手续费 - 滑点
    - 策略容量估算
    - 调仓频率优化建议
    - 成本敏感性矩阵
    """
    from backend.src.apps.strategies.infrastructure.factor_engine.analysis.cost_analysis import run_cost_analysis

    def _analyze():
        try:
            # 获取单因子分析数据以提取换手率和 ICIR
            single_data = service.run_single_tear_sheet(
                symbol=req.symbol,
                period=req.period,
                count=req.count,
                factor_name=req.factor_name,
                forward_days=req.forward_days,
                quantiles=5,
                periods=[1, 5, 10],
                source=req.source,
                n_peers=req.n_peers,
            )

            # 从 tear_sheet 结果中提取换手率序列
            turnover_series = single_data.get("turnover_series", [])
            if not turnover_series:
                turnover_series = []

            # 提取 ICIR 用于毛收益估算
            ic_stats = single_data.get("ic_stats", {})
            first_period_stats = next(iter(ic_stats.values()), {}) if ic_stats else {}
            icir = abs(first_period_stats.get("ir", 0.5) or 0.5)

            # 调用 cost_analysis 服务模块
            result = run_cost_analysis(
                turnover_series=turnover_series,
                gross_return_annualized=0.0,  # 由 ICIR 估算
                icir=icir,
                commission=req.commission,
                slippage=req.slippage,
                capital=req.capital,
                rebalance_freq=req.rebalance_freq,
            )
            return result
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_analyze, error_msg="实盘评估失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"实盘评估完成：净收益 {data.get('net_return_annualized', 0):.2%}，容量 ¥{data.get('capacity_rmb', 0):,.0f}",
    }


# ── 批量扫描 ──────────────────────────────────────────────────────────────────


@router.post("/batch-scan", summary="批量因子扫描（一次请求计算所有因子 IC）")
async def batch_scan_factors(
    req: BatchScanRequest,
    service: FactorService = Depends(get_factor_service),
):
    """
    批量扫描所有因子的 IC/评分，一次请求返回全量排名数据。
    后端串行执行（避免并发数据源压力），但省去了 N 次 HTTP 往返。
    """

    async def _scan():
        # 获取因子目录
        catalog = service.get_factor_catalog()
        items = catalog.get("items", [])

        # 确定要扫描的因子列表
        if req.factor_names:
            targets = [f for f in items if f.get("value") in req.factor_names]
        else:
            targets = [f for f in items if f.get("implemented")]

        from backend.src.apps.strategies.infrastructure.factor.service import _compute_quality_score, _score_to_grade

        async def _scan_one(factor_info):
            fname = factor_info.get("value", "")
            try:
                loop = asyncio.get_event_loop()
                data = await loop.run_in_executor(
                    None,
                    lambda: service.run_single_tear_sheet(
                        symbol=req.symbol,
                        period=req.period,
                        count=req.count,
                        factor_name=fname,
                        forward_days=req.forward_days,
                        quantiles=req.quantiles,
                        periods=req.periods,
                        source=req.source,
                        n_peers=20,
                    ),
                )

                ic_summary = data.get("tear_sheet", {}).get("ic_analysis", {}).get("ic_summary", {})
                first_key = next(iter(ic_summary), None)
                s = ic_summary.get(first_key, {}) if first_key else {}

                if s:
                    quality_score = _compute_quality_score(data.get("tear_sheet"))
                    quality_grade = _score_to_grade(quality_score) if quality_score is not None else "D"
                    ic_mean = float(s.get("mean", 0))
                    icir = float(s.get("ir", 0))
                    ic_win_rate = float(s.get("positive_rate", 50)) / 100.0
                    return {
                        "factorName": fname,
                        "label": factor_info.get("label", fname),
                        "category": factor_info.get("category", "其他"),
                        "icMean": ic_mean,
                        "icir": icir,
                        "icWinRate": ic_win_rate,
                        "qualityScore": quality_score,
                        "qualityGrade": quality_grade,
                        "error": None,
                    }
                return {
                    "factorName": fname,
                    "label": factor_info.get("label", fname),
                    "category": factor_info.get("category", "其他"),
                    "icMean": 0,
                    "icir": 0,
                    "icWinRate": 0,
                    "qualityScore": 0,
                    "qualityGrade": "D",
                    "error": None,
                }
            except Exception as e:
                return {
                    "factorName": fname,
                    "label": factor_info.get("label", fname),
                    "category": factor_info.get("category", "其他"),
                    "icMean": 0,
                    "icir": 0,
                    "icWinRate": 0,
                    "qualityScore": 0,
                    "qualityGrade": "D",
                    "error": str(e),
                }

        # 并发扫描（最多 3 个并行，避免压垮数据源）
        sem = asyncio.Semaphore(3)

        async def _with_sem(factor_info):
            async with sem:
                return await _scan_one(factor_info)

        tasks = [_with_sem(f) for f in targets]
        results = await asyncio.gather(*tasks)

        success = [r for r in results if r["error"] is None]
        failed = [r for r in results if r["error"] is not None]
        return {
            "results": results,
            "total": len(results),
            "successCount": len(success),
            "failCount": len(failed),
        }

    try:
        data = await _scan()
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("批量扫描失败")
        return {
            "data": None,
            "error": f"批量扫描失败: {e}",
        }
    return {
        "data": data,
        "error": None,
        "message": f"批量扫描完成：{data['successCount']} 成功 / {data['failCount']} 失败",
    }


# ── Phase 1 高级分析 ──────────────────────────────────────────────────────────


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


@router.post("/robustness", summary="因子稳定性分析（滚动IC + 环境分层 + 参数敏感性）")
async def analyze_robustness(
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
async def analyze_clustering(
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
async def analyze_attribution(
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


# ── Phase 2 高级分析 ──────────────────────────────────────────────────────────


@router.post("/lifecycle", summary="因子生命周期分析（滚动IC + PELT变点检测）")
async def analyze_lifecycle(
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
async def analyze_bootstrap(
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
async def analyze_event_study(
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


# ── 统一入口 ──────────────────────────────────────────────────────────────────


@router.post("/analyze", summary="统一分析入口（智能路由）")
async def analyze_factor_unified(
    req: UnifiedAnalysisRequest,
    service: FactorService = Depends(get_factor_service),
):
    """统一因子分析入口，根据 mode 自动路由到对应分析端点。"""
    from backend.src.apps.strategies.api.factor_router_analysis import (
        analyze_correlation,
        analyze_multi_factor,
        analyze_orthogonal,
        analyze_single_factor,
    )

    try:
        if req.mode == "single":
            if not req.symbol or not req.factor_name:
                raise HTTPException(status_code=400, detail="mode=single 时 symbol 和 factor_name 必填")
            single_req = SingleTearSheetRequest(
                symbol=req.symbol,
                factor_name=req.factor_name,
                period=req.period,
                count=req.count,
                n_peers=req.n_peers,
                quantiles=req.quantiles,
                periods=req.periods,
                source=req.source,
            )
            return await analyze_single_factor(single_req, service)

        elif req.mode == "multi":
            if not req.prices or not req.factors:
                raise HTTPException(status_code=400, detail="mode=multi 时 prices 和 factors 必填")
            multi_req = MultiFactorRequest(
                prices=req.prices,
                factors=req.factors,
                method=req.method,
                quantiles=req.quantiles,
                periods=req.periods,
                demeaned=req.demeaned,
                group_adjust=req.group_adjust,
                zero_aware=req.zero_aware,
            )
            return await analyze_multi_factor(multi_req, service)

        elif req.mode == "correlation":
            if not req.factors:
                raise HTTPException(status_code=400, detail="mode=correlation 时 factors 必填")
            corr_req = CorrelationRequest(factors=req.factors, method="spearman")
            return await analyze_correlation(corr_req, service)

        elif req.mode == "orthogonal":
            if not req.target_factor or not req.control_factors or not req.symbols:
                raise HTTPException(
                    status_code=400,
                    detail="mode=orthogonal 时 target_factor、control_factors 和 symbols 必填",
                )
            ortho_req = OrthogonalRequest(
                target_factor=req.target_factor,
                control_factors=req.control_factors,
                symbols=req.symbols,
                period=req.period,
                count=req.count,
                source=req.source,
                method=req.orthogonal_method,
                quantiles=req.quantiles,
            )
            return await analyze_orthogonal(ortho_req, service)

        else:
            raise HTTPException(status_code=400, detail=f"不支持的分析模式: {req.mode}")

    except HTTPException:
        raise
    except Exception as e:
        logger.error("[Factor] 统一分析入口失败: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="统一因子分析失败") from e
