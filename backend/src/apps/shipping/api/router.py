"""海运运价 API —— FastAPI 路由。

提供全球海运运价指数的 RESTful 接口。

端点：
  GET    /api/v1/shipping/routes              — 航线列表
  GET    /api/v1/shipping/prices               — 运价查询
  GET    /api/v1/shipping/prices/latest        — 最新运价
  GET    /api/v1/shipping/prices/ranking       — 涨跌幅排行
  POST   /api/v1/shipping/crawl/{source}       — 手动触发采集
  GET    /api/v1/shipping/crawl/logs           — 采集日志
  GET    /api/v1/shipping/stats                — 数据概览

注意：路由 prefix 由 router_registry 根据 __router_meta__ 注入，
      此处 router 内部路径不加 /api/v1/shipping 前缀。
"""

from __future__ import annotations

import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.async_engine import get_async_db
from backend.src.apps.shipping.api.schemas import ApiResponse

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据库依赖注入（shipping_freight 独立数据库）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _get_shipping_db() -> AsyncSession:
    """获取 shipping_freight 独立数据库的异步会话。"""
    async for session in get_async_db("shipping_freight"):
        yield session


from backend.src.apps.shipping.application.commands import CrawlCommand
from backend.src.apps.shipping.application.handlers import (
    CrawlCommandHandler,
    PriceQueryHandler,
    RouteQueryHandler,
)
from backend.src.apps.shipping.application.queries import (
    GetCrawlLogsQuery,
    GetLatestPricesQuery,
    GetPricesQuery,
    GetRankingQuery,
    GetRoutesQuery,
    GetStatsQuery,
)
from backend.src.apps.shipping.infrastructure.repositories import SqlShippingRepository

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Router 声明 — prefix 由 router_registry 通过 __router_meta__ 注入
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

router = APIRouter(prefix="/api/v1/shipping", tags=["Shipping 海运运价"])

# 声明式元信息：router_registry 自动发现并注册
__router_meta__ = {
    "router": {
        "domain": "Shipping",
        "prefix": "/api/v1/shipping",
        "tags": ["Shipping 海运运价"],
    }
}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 依赖注入：构建仓储和处理器
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _build_repo(db: AsyncSession) -> SqlShippingRepository:
    """从异步会话构建仓储实例。"""
    return SqlShippingRepository(db)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/routes", response_model=ApiResponse)
async def get_routes(
    source: str | None = Query(
        None,
        description="按数据来源筛选（CICFI/XSIC/FBX/WCI/SEARATES/BDI/SCFI/CCFI/SIGNAL_OCEAN/COMPASS_MARITIME/NEW_CONTEX/HARPEX/BDTI）",
    ),
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """获取航线列表。

    支持按数据来源筛选，返回所有匹配的航线元数据。
    """
    try:
        repo = _build_repo(db)
        handler = RouteQueryHandler(repo)
        query = GetRoutesQuery(source=source)
        result = await handler.handle(query)
        return ApiResponse(success=True, data=result)
    except Exception as exc:
        logger.exception("[Shipping] 获取航线列表失败")
        raise HTTPException(status_code=500, detail=str(exc))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 运价端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/prices", response_model=ApiResponse)
async def get_prices(
    route_ids: str | None = Query(None, description="航线ID列表（逗号分隔，如 '1,2,3'）"),
    date_start: str | None = Query(None, description="开始日期 (YYYY-MM-DD)"),
    date_end: str | None = Query(None, description="结束日期 (YYYY-MM-DD)"),
    source: str | None = Query(None, description="按数据来源筛选"),
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """查询运价数据。

    支持按航线ID、日期范围、数据来源组合筛选。
    返回含关联航线信息的完整运价数据。
    """
    try:
        repo = _build_repo(db)
        handler = PriceQueryHandler(repo)

        # 解析 route_ids
        parsed_route_ids: list[int] | None = None
        if route_ids:
            try:
                parsed_route_ids = [int(rid.strip()) for rid in route_ids.split(",") if rid.strip()]
            except ValueError:
                return ApiResponse(success=False, data=None, error="route_ids 格式错误，应为逗号分隔的整数")

        # 解析日期
        parsed_date_start: date | None = None
        parsed_date_end: date | None = None
        try:
            if date_start:
                parsed_date_start = date.fromisoformat(date_start)
            if date_end:
                parsed_date_end = date.fromisoformat(date_end)
        except ValueError:
            return ApiResponse(success=False, data=None, error="日期格式错误，应为 YYYY-MM-DD")

        query = GetPricesQuery(
            route_ids=parsed_route_ids,
            date_start=parsed_date_start,
            date_end=parsed_date_end,
            source=source,
        )
        result = await handler.handle_get_prices(query)
        return ApiResponse(success=True, data=result)
    except Exception as exc:
        logger.exception("[Shipping] 查询运价数据失败")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/prices/latest", response_model=ApiResponse)
async def get_latest_prices(
    source: str | None = Query(None, description="按数据来源筛选"),
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """获取每条航线的最新运价。

    返回每条航线最近一个交易日的运价指数数据。
    """
    try:
        repo = _build_repo(db)
        handler = PriceQueryHandler(repo)
        query = GetLatestPricesQuery(source=source)
        result = await handler.handle_get_latest(query)
        return ApiResponse(success=True, data=result)
    except Exception as exc:
        logger.exception("[Shipping] 获取最新运价失败")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/prices/ranking", response_model=ApiResponse)
async def get_price_ranking(
    limit: int = Query(10, ge=1, le=100, description="返回条数上限"),
    sort: str = Query("desc", description="排序方向: desc（涨幅最大）/ asc（涨幅最小）"),
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """获取涨跌幅排行。

    基于每条航线最新运价的 change_pct 排序，展示涨跌幅最大的航线。
    """
    try:
        if sort not in ("asc", "desc"):
            return ApiResponse(success=False, data=None, error="sort 参数无效，应为 asc 或 desc")

        repo = _build_repo(db)
        handler = PriceQueryHandler(repo)
        query = GetRankingQuery(limit=limit, sort=sort)
        result = await handler.handle_get_ranking(query)
        return ApiResponse(success=True, data=result)
    except Exception as exc:
        logger.exception("[Shipping] 获取涨跌幅排行失败")
        raise HTTPException(status_code=500, detail=str(exc))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 采集端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.post("/crawl/{source}", response_model=ApiResponse)
async def trigger_crawl(
    source: str,
    triggered_by: str = Query("manual", description="触发方式: manual / scheduler"),
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """手动触发数据采集（骨架实现）。

    当前仅记录采集日志，实际采集逻辑将在 T03 阶段完善。

    Args:
        source: 数据来源（CICFI/XSIC/FBX/WCI/SEARATES/BDI/SCFI/CCFI/
                SIGNAL_OCEAN/COMPASS_MARITIME/NEW_CONTEX/HARPEX/BDTI）
        triggered_by: 触发方式
    """
    try:
        # 校验 source 是否合法
        valid_sources = {
            "CICFI",
            "XSIC",
            "FBX",
            "WCI",
            "SEARATES",
            "BDI",
            "SCFI",
            "CCFI",
            "SIGNAL_OCEAN",
            "COMPASS_MARITIME",
            "NEW_CONTEX",
            "HARPEX",
            "BDTI",
        }
        if source.upper() not in valid_sources:
            return ApiResponse(
                success=False,
                data=None,
                error=f"无效的数据来源: {source}，有效值: {', '.join(sorted(valid_sources))}",
            )

        repo = _build_repo(db)
        handler = CrawlCommandHandler(repo)
        command = CrawlCommand(source=source.upper(), triggered_by=triggered_by)
        result = await handler.handle(command)
        return ApiResponse(success=True, data=result)
    except Exception as exc:
        logger.exception("[Shipping] 触发采集失败")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/crawl/logs", response_model=ApiResponse)
async def get_crawl_logs(
    source: str | None = Query(None, description="按数据来源筛选"),
    limit: int = Query(50, ge=1, le=200, description="返回条数上限"),
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """获取采集日志列表。

    返回最近的采集任务执行记录，按时间倒序排列。
    """
    try:
        repo = _build_repo(db)
        handler = PriceQueryHandler(repo)
        query = GetCrawlLogsQuery(source=source, limit=limit)
        result = await handler.handle_get_logs(query)
        return ApiResponse(success=True, data=result)
    except Exception as exc:
        logger.exception("[Shipping] 获取采集日志失败")
        raise HTTPException(status_code=500, detail=str(exc))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 统计端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/stats", response_model=ApiResponse)
async def get_stats(
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """获取数据概览统计。

    返回航线总数、运价记录总数、最近采集时间、各数据源统计汇总。
    """
    try:
        repo = _build_repo(db)
        handler = PriceQueryHandler(repo)
        query = GetStatsQuery()
        result = await handler.handle_get_stats(query)
        return ApiResponse(success=True, data=result)
    except Exception as exc:
        logger.exception("[Shipping] 获取数据概览失败")
        raise HTTPException(status_code=500, detail=str(exc))
