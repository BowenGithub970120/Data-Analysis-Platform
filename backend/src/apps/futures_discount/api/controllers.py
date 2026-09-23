"""期货折价现货模型 - API 控制器"""

import logging

from fastapi import APIRouter, Depends, Query

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..application.commands import CalculateCommand
from ..application.dependencies import create_command_handler, create_query_handler, get_repository, get_service
from ..domain.entities import CalculationParams, FuturesDiscountResult
from .schemas import (
    CalculateRequest,
    CalculateResponse,
    CalculationParamsRequest,
    FilterOptionsResponse,
    SpotConvertedPointResponse,
)

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/futures-discount",
    tags=["futures-discount"],
    dependencies=[Depends(get_current_user)],
)

_repository = get_repository()
_service = get_service()
_command_handler = create_command_handler(_service, _repository)
_query_handler = create_query_handler(_repository)


def _params_from_request(req: CalculationParamsRequest) -> CalculationParams:
    return CalculationParams(
        futures_data_sources=req.futures_data_sources,
        futures_origin=req.futures_origin,
        futures_part=req.futures_part,
        futures_percentile=req.futures_percentile,
        spot_data_sources=req.spot_data_sources,
        spot_origin=req.spot_origin,
        spot_part=req.spot_part,
        spot_factory_code=getattr(req, "spot_factory_code", "") or "",
        spot_percentile=req.spot_percentile,
        tariff_rate=req.tariff_rate,
        vat_rate=req.vat_rate,
        annual_funding_cost_rate=req.annual_funding_cost_rate,
        first_payment_ratio=req.first_payment_ratio,
        first_payment_days=req.first_payment_days,
        second_payment_ratio=req.second_payment_ratio,
        second_payment_days=req.second_payment_days,
        final_payment_ratio=req.final_payment_ratio,
        final_payment_days=req.final_payment_days,
        misc_fees=req.misc_fees,
    )


def _result_to_response(result: FuturesDiscountResult) -> CalculateResponse:
    points = [
        SpotConvertedPointResponse(
            date=p.date,
            futures_price=p.futures_price,
            spot_price=p.spot_price,
            exchange_rate=p.exchange_rate,
            converted_price=p.converted_price,
            spread=p.spread,
            spread_rate=p.spread_rate,
        )
        for p in result.points
    ]
    return CalculateResponse(
        points=points,
        avg_spread=result.avg_spread,
        avg_spread_rate=result.avg_spread_rate,
    )


# ── 筛选选项端点 ──


@router.get("/filter-options")
async def get_filter_options(
    supply_type: str = Query(..., description="供货类型: 期货 | 现货"),
    data_sources: str = Query(None, description="数据来源，逗号分隔"),
):
    """获取产地列表（选择产地后前端再请求部位）"""
    try:
        ds_list = data_sources.split(",") if data_sources else None
        origins = _repository.get_origins(supply_type, ds_list)
        return {"data": FilterOptionsResponse(origins=origins), "error": None}
    except Exception as e:
        return {"data": FilterOptionsResponse(), "error": str(e)}


@router.get("/filter-options/parts")
async def get_parts(
    supply_type: str = Query(..., description="供货类型"),
    origin: str = Query(..., description="产地"),
    data_sources: str = Query(None, description="数据来源，逗号分隔"),
):
    """获取指定产地下的部位列表"""
    try:
        ds_list = data_sources.split(",") if data_sources else None
        parts = _repository.get_parts(supply_type, origin, ds_list)
        return {"data": FilterOptionsResponse(parts=parts), "error": None}
    except Exception as e:
        return {"data": FilterOptionsResponse(), "error": str(e)}


@router.get("/filter-options/factory-codes")
async def get_factory_codes(
    supply_type: str = Query(..., description="供货类型"),
    origin: str = Query(..., description="产地"),
    part: str = Query(..., description="部位/品名"),
    data_sources: str = Query(None, description="数据来源，逗号分隔"),
):
    """获取指定产地+部位下的厂号列表"""
    try:
        ds_list = data_sources.split(",") if data_sources else None
        factory_codes = _repository.get_factory_codes(supply_type, origin, part, ds_list)
        return {"data": {"factoryCodes": factory_codes}, "error": None}
    except Exception as e:
        return {"data": {"factoryCodes": []}, "error": str(e)}


@router.get("/filter-options/data-sources")
async def get_data_sources(supply_type: str = Query(..., description="供货类型: 期货 | 现货")):
    """获取数据来源列表"""
    try:
        sources = _repository.get_data_sources(supply_type)
        return {"data": {"dataSources": sources}, "error": None}
    except Exception as e:
        return {"data": {"dataSources": []}, "error": str(e)}


# ── 计算端点 ──


@router.post("/calculate")
@require_perm_async("futures_discount:api:calculate")
async def calculate(req: CalculateRequest, user=Depends(get_current_user)):
    """执行期货折价现货折算计算"""
    try:
        params = _params_from_request(req.params)
        cmd = CalculateCommand(
            start_date=req.start_date,
            end_date=req.end_date,
            params=params,
        )
        result = _command_handler.handle_calculate(cmd)
        response = _result_to_response(result)
        return {"data": response.model_dump(by_alias=True), "error": None}
    except ValueError as e:
        return {"data": None, "error": str(e)}
    except Exception as e:
        logger.exception("折算计算失败")
        return {"data": None, "error": str(e)}
