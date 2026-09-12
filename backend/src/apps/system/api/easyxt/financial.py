"""
EasyXT 扩展接口：财务数据、交易日历、批量下载、因子计算
"""

import logging

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.src.apps.system.api.easyxt.helpers import get_easyxt_client

logger = logging.getLogger(__name__)

router = APIRouter()


class FinancialDataRequest(BaseModel):
    codes: list[str]
    tables: list[str] | None = None
    start: str | None = None
    end: str | None = None
    report_type: str = "report_time"


class DownloadRequest(BaseModel):
    codes: list[str]
    period: str = "1d"
    start: str | None = None
    end: str | None = None


class EasyFactorRequest(BaseModel):
    codes: list[str]
    factors: list[str]
    start_date: str | None = None
    end_date: str | None = None


@router.post("/market/financial")
async def get_financial_data(req: FinancialDataRequest, source: str = Query(None)):
    """获取财务数据（资产负债表/利润表/现金流量表）"""
    try:
        client = get_easyxt_client(source)
        result = client.get_financial_data(
            codes=req.codes,
            tables=req.tables,
            start=req.start,
            end=req.end,
            report_type=req.report_type,
        )
        return {"data": result, "error": None}
    except Exception as e:
        logger.error("[EasyXT] 获取财务数据失败: %s", e)
        raise HTTPException(status_code=500, detail="操作失败")  # noqa: B904


@router.get("/market/trading-dates")
async def get_trading_dates(
    market: str = Query("SH"),
    start: str = Query(None),
    end: str = Query(None),
    count: int = Query(-1),
    source: str = Query(None),
):
    """获取交易日列表"""
    try:
        client = get_easyxt_client(source)
        result = client.get_trading_dates(market=market, start=start, end=end, count=count)
        return {"data": result, "error": None}
    except Exception as e:
        logger.error("[EasyXT] 获取交易日失败: %s", e)
        raise HTTPException(status_code=500, detail="操作失败")  # noqa: B904


@router.post("/market/download")
async def download_history_data(req: DownloadRequest, source: str = Query(None)):
    """批量下载历史数据到本地（后台任务）"""
    try:
        client = get_easyxt_client(source)
        result = client.download_history_batch(
            codes=req.codes,
            period=req.period,
            start=req.start,
            end=req.end,
        )
        return {"data": result, "error": None}
    except Exception as e:
        logger.error("[EasyXT] 批量下载失败: %s", e)
        raise HTTPException(status_code=500, detail="操作失败")  # noqa: B904


@router.post("/factor/easy-factor")
async def compute_easy_factor(req: EasyFactorRequest):
    """计算因子值（支持 50+ 因子类型）"""
    try:
        from backend.src.apps.market_data.infrastructure.easyxt.core.easy_xt_adapter import get_adapter

        result = get_adapter().compute_easy_factor(
            codes=req.codes,
            factors=req.factors,
            start_date=req.start_date,
            end_date=req.end_date,
        )
        return {"data": result, "error": None}
    except Exception as e:
        logger.error("[EasyXT] 因子计算失败: %s", e)
        raise HTTPException(status_code=500, detail="操作失败")  # noqa: B904
