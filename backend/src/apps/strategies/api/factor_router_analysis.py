"""
因子分析路由 — 核心分析端点
============================
路由前缀: /api/v1/factor

端点:
  POST /real-factor-series  生成真实因子截面序列
  POST /tear-sheet          完整 Tear Sheet（多标的截面分析）
  POST /single               单因子分析（单标的，自动构建截面）
  POST /multi-factor         多因子组合分析
  POST /correlation          因子相关性矩阵
  POST /orthogonal           因子正交化分析
"""

import logging

from fastapi import APIRouter, Depends, HTTPException

from backend.src.apps.strategies.infrastructure.factor.service import FactorService, get_factor_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.safe_api import safe_api_call
from backend.src.shared.schemas.factor import (
    CorrelationRequest,
    MultiFactorRequest,
    OrthogonalRequest,
    RealFactorSeriesRequest,
    SingleTearSheetRequest,
    TearSheetRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    tags=["因子分析 — 核心分析"],
    dependencies=[Depends(get_current_user)],
)


@router.post("/real-factor-series", summary="生成真实因子序列（多标的截面）")
async def get_real_factor_series(
    req: RealFactorSeriesRequest,
    service: FactorService = Depends(get_factor_service),
):
    """基于真实多资产行情生成截面因子序列。"""

    def _get_series():
        try:
            data = service.run_real_factor_series(
                symbols=req.symbols,
                period=req.period,
                count=req.count,
                factor_name=req.factor_name,
                source=req.source,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_get_series, error_msg="生成真实因子序列失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"真实因子序列生成完成：{len(data['symbols'])} 个标的 / {req.factor_name}",
    }


@router.post("/tear-sheet", summary="完整 Tear Sheet（多标的截面分析）")
async def run_tear_sheet(
    req: TearSheetRequest,
    service: FactorService = Depends(get_factor_service),
):
    """完整 Alphalens Tear Sheet 分析（多标的截面，手动提供数据）。"""

    def _run_tear_sheet():
        result = service.run_tear_sheet(
            prices=[p.model_dump() for p in req.prices],
            factors=[f.model_dump() for f in req.factors],
            quantiles=req.quantiles,
            periods=tuple(req.periods),
            demeaned=req.demeaned,
            group_adjust=req.group_adjust,
            zero_aware=req.zero_aware,
        )
        return {"data": result, "error": None, "message": "Tear Sheet 分析完成"}

    return safe_api_call(_run_tear_sheet, error_msg="Tear Sheet 分析失败")


@router.post("/single", summary="单因子分析（单标的，自动构建截面）")
async def analyze_single_factor(
    req: SingleTearSheetRequest,
    service: FactorService = Depends(get_factor_service),
):
    """单标的因子回测：自动拉取同市场对标标的构建截面，走 Alphalens 管线。"""

    def _analyze_single():
        try:
            data = service.run_single_tear_sheet(
                symbol=req.symbol,
                period=req.period,
                count=req.count,
                factor_name=req.factor_name,
                forward_days=req.forward_days,
                quantiles=req.quantiles,
                periods=req.periods,
                source=req.source,
                n_peers=req.n_peers,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_analyze_single, error_msg="单因子分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"单标的 Tear Sheet 完成（{data['n_peers'] + 1} 标的截面 / {req.factor_name}）",
    }


@router.post("/multi-factor", summary="多因子组合分析")
async def analyze_multi_factor(
    req: MultiFactorRequest,
    service: FactorService = Depends(get_factor_service),
):
    """多因子组合分析：合成组合因子，计算 IC/收益/换手率。"""

    def _analyze_multi():
        try:
            data = service.run_multi_factor_analysis(
                prices_raw=[p.model_dump() for p in req.prices],
                factors=req.factors,
                method=req.method,
                quantiles=req.quantiles,
                periods=req.periods,
                demeaned=req.demeaned,
                group_adjust=req.group_adjust,
                zero_aware=req.zero_aware,
            )
            return data
        except (ValueError, RuntimeError) as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_analyze_multi, error_msg="多因子组合分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"多因子组合分析完成（{req.method} 加权，{len(req.factors)} 个因子）",
    }


@router.post("/correlation", summary="因子相关性分析")
async def analyze_correlation(
    req: CorrelationRequest,
    service: FactorService = Depends(get_factor_service),
):
    """基于多因子截面数据计算相关性矩阵。"""

    def _analyze_correlation():
        try:
            data = service.run_correlation_analysis(factors=req.factors, method=req.method)
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_analyze_correlation, error_msg="相关性分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"相关性分析完成：{len(data['factor_ids'])} 个因子 / {data['sample_size']} 个截面样本",
    }


@router.post("/orthogonal", summary="因子正交化分析")
async def analyze_orthogonal(
    req: OrthogonalRequest,
    service: FactorService = Depends(get_factor_service),
):
    """因子正交化分析：残差收益/增量信息/冗余检验。"""

    def _analyze_orthogonal():
        try:
            data = service.run_orthogonal_analysis(
                target_factor=req.target_factor,
                control_factors=req.control_factors,
                symbols=req.symbols,
                period=req.period,
                count=req.count,
                source=req.source,
                method=req.method,
                quantiles=req.quantiles,
            )
            return data
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e

    data = safe_api_call(_analyze_orthogonal, error_msg="因子正交化分析失败", reraise=(HTTPException,))
    return {
        "data": data,
        "error": None,
        "message": f"因子正交化分析完成：{req.target_factor} vs {len(req.control_factors)} 控制因子",
    }
