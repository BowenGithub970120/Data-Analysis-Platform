"""海运运价 API —— FastAPI 路由（挂载于 cattle_global）。

从 backend/src/apps/shipping/api/router.py 迁移 7 个端点，
挂载路径前缀：/api/v1/cattle-global/shipping（由父路由注入）。

端点：
  GET    /routes              — 航线列表
  GET    /prices               — 运价查询
  GET    /prices/latest        — 最新运价
  GET    /prices/ranking       — 涨跌幅排行
  POST   /crawl/{source}       — 手动触发采集（通过 COLLECTOR_REGISTRY）
  GET    /crawl/logs           — 采集日志
  GET    /stats                — 数据概览

注意：
  - router 不带 prefix（由父路由的 prefix="/shipping" 提供）
  - 数据库 session 依赖保持为 _get_shipping_db()（独立 shipping_freight.db）
  - 采集端点改用 cattle_global 的 Collector 模式（COLLECTOR_REGISTRY）
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.src.apps.crawler.cattle_global.shipping.api.schemas import (
    ApiResponse,
    ShippingSectionDataSchema,
)
from backend.src.db.async_engine import get_async_db

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据库依赖注入（shipping_freight 独立数据库）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _get_shipping_db() -> AsyncSession:
    """获取 shipping_freight 独立数据库的异步会话。"""
    async for session in get_async_db("shipping_freight"):
        yield session


from backend.src.apps.crawler.cattle_global.shipping.application.handlers import (
    PriceQueryHandler,
    RouteQueryHandler,
)
from backend.src.apps.crawler.cattle_global.shipping.application.queries import (
    GetCrawlLogsQuery,
    GetLatestPricesQuery,
    GetPricesQuery,
    GetRankingQuery,
    GetRoutesQuery,
    GetStatsQuery,
)
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.indicator_registry import get_section_sources
from backend.src.apps.crawler.cattle_global.shipping.infrastructure.repositories import SqlShippingRepository

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Router 声明 — 无 prefix，由父路由 cattle_global 注入 /shipping
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

router = APIRouter(tags=["Shipping 海运运价"])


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
        description="按数据来源筛选（CICFI/SCFI/CCFI/BDI/BDTI）",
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
# 采集端点（使用 cattle_global COLLECTOR_REGISTRY）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.post("/crawl/{source}", response_model=ApiResponse)
async def trigger_crawl(
    source: str,
    triggered_by: str = Query("manual", description="触发方式: manual / scheduler"),
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """手动触发数据采集。

    使用 cattle_global shipping 的 COLLECTOR_REGISTRY 执行采集。

    Args:
        source: 数据来源（cicfi/scfi/ccfi/bdi/bdti）
        triggered_by: 触发方式
    """
    try:
        source_lower = source.lower()

        # 通过 cattle_global COLLECTOR_REGISTRY 校验 source
        from backend.src.apps.crawler.cattle_global.shipping.infrastructure.collectors import COLLECTOR_REGISTRY

        if source_lower not in COLLECTOR_REGISTRY:
            valid_sources = ", ".join(sorted(COLLECTOR_REGISTRY.keys()))
            return ApiResponse(
                success=False,
                data=None,
                error=f"无效的数据来源: {source}，有效值: {valid_sources}",
            )

        # 使用 cattle_global Collector 执行采集
        from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult

        collector_cls = COLLECTOR_REGISTRY[source_lower]
        collector = collector_cls()

        try:
            fetch_result: FetchResult = await collector._fetch_external(full_refresh=False)
            status = "SUCCESS" if fetch_result.success else "FAILED"
            result = {
                "source": source.upper(),
                "status": status,
                "records_count": fetch_result.rows_inserted,
                "crawled_at": None,  # collector 内部处理时间戳
                "error_message": None if fetch_result.success else f"采集失败: {fetch_result.rows_errors} 条错误",
                "message": (
                    f"采集成功: {fetch_result.rows_inserted} 条记录"
                    if fetch_result.success
                    else f"采集失败: {fetch_result.rows_errors} 条错误"
                ),
            }
        except Exception as fetch_exc:
            logger.exception("[Shipping] Collector 采集异常: source=%s", source)
            result = {
                "source": source.upper(),
                "status": "FAILED",
                "records_count": 0,
                "crawled_at": None,
                "error_message": str(fetch_exc),
                "message": f"采集失败: {fetch_exc}",
            }

        return ApiResponse(success=(result["status"] == "SUCCESS"), data=result)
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
# Section 查询端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/sources", response_model=ApiResponse)
async def get_shipping_source_statuses(
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """获取海运各数据源状态（供采集控制台 DDD 模式状态面板合并展示）。

    返回与 cattle-global /sources 兼容的简版状态结构：
    - source 统一小写（scfi / ccfi / cicfi / bdi / bdti），与前端卡片 key 对齐；
    - lastFetched 取自该源最近一次采集日志的 crawled_at（无则 null）；
    - 仅暴露状态展示所需字段，不混入运价明细。
    """
    try:
        repo = _build_repo(db)
        stats = await repo.get_stats()
        data: list[dict[str, object]] = []
        for s in stats.get("sources", []):
            src = (s.get("source") or "").lower()
            if not src:
                continue
            price_count = s.get("price_count") or 0
            data.append(
                {
                    "source": src,
                    "country": "",
                    "sourceType": "shipping-freight",
                    "enabled": True,
                    "lastFetched": s.get("last_crawl"),
                    "tableCount": 1 if price_count > 0 else 0,
                    "totalRows": price_count,
                    "status": s.get("last_status") or "idle",
                    "tables": [],
                }
            )
        return ApiResponse(success=True, data=data)
    except Exception as exc:
        logger.exception("[Shipping] 获取源状态失败")
        raise HTTPException(status_code=500, detail=str(exc))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Section 查询端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/prices/section", response_model=ApiResponse)
async def get_section_prices(
    section: str = Query(..., description="Section key: global-dry-bulk/china-europe/china-us/other-routes"),
    date_start: str | None = Query(None, description="开始日期 (YYYY-MM-DD)"),
    date_end: str | None = Query(None, description="结束日期 (YYYY-MM-DD)"),
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """按 Section 获取运价数据。

    根据 Section key 自动查询该分组下所有数据来源的运价数据，
    同时为 china-europe section 附加 SCFIS 期货数据。

    Args:
        section: Section key
        date_start: 可选开始日期
        date_end: 可选结束日期
    """
    try:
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

        # 获取该 section 的 sources
        sources = get_section_sources(section)
        if not sources:
            return ApiResponse(success=False, data=None, error=f"无效的 section: {section}")

        repo = _build_repo(db)

        # 查询运价数据
        prices = await repo.get_prices_by_source_list(
            sources=sources,
            date_start=parsed_date_start,
            date_end=parsed_date_end,
        )

        # 按 route_code 分组为 series
        series_map: dict[str, dict[str, object]] = {}
        for p in prices:
            rc = p.get("route_code", "")
            if rc not in series_map:
                series_map[rc] = {
                    "name": p.get("route_name", rc),
                    "data": [],
                    "unit": p.get("unit", ""),
                    "source": p.get("source", ""),
                    "route_code": p.get("route_code", rc),
                }
            # 计算 prev_value 和 change_pct（与前一个数据点比较）
            prev_data = series_map[rc]["data"]
            prev_value: float | None = prev_data[-1]["value"] if prev_data else None
            cur_value = p["index_value"]
            change_pct: float | None = None
            if prev_value is not None and prev_value != 0:
                change_pct = round((cur_value - prev_value) / prev_value * 100, 2)
            series_map[rc]["data"].append(
                {
                    "date": p["price_date"],
                    "value": cur_value,
                    "prev_value": prev_value,
                    "change_pct": change_pct,
                }
            )

        series_list = list(series_map.values())

        # 确定最后更新时间
        last_update: str | None = None
        if prices:
            last_update = max(
                (p["price_date"] for p in prices if p.get("price_date")),
                default=None,
            )

        # 如果是 china-europe section，附加 SCFIS 期货数据
        scfis_futures: list[dict[str, Any]] | None = None
        if section == "china-europe":
            scfis_futures = await repo.get_scfis_futures(
                contract_type="active",
                date_start=parsed_date_start,
                date_end=parsed_date_end,
            )

        result = ShippingSectionDataSchema(
            section_key=section,
            series=series_list,
            scfis_futures=scfis_futures,
            last_update=last_update,
        )

        return ApiResponse(success=True, data=result.model_dump())

    except Exception as exc:
        logger.exception("[Shipping] Section 查询失败")
        raise HTTPException(status_code=500, detail=str(exc))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SCFIS 期货查询端点
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/scfis-futures", response_model=ApiResponse)
async def get_scfis_futures(
    contract_type: str = Query("active", description="合约类型: active / continuous"),
    date_start: str | None = Query(None, description="开始日期 (YYYY-MM-DD)"),
    date_end: str | None = Query(None, description="结束日期 (YYYY-MM-DD)"),
    db: AsyncSession = Depends(_get_shipping_db),
) -> ApiResponse:
    """获取 SCFIS 欧线期货数据。

    Args:
        contract_type: 合约类型，默认 active
        date_start: 可选开始日期
        date_end: 可选结束日期
    """
    try:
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

        repo = _build_repo(db)
        futures = await repo.get_scfis_futures(
            contract_type=contract_type,
            date_start=parsed_date_start,
            date_end=parsed_date_end,
        )

        return ApiResponse(success=True, data=futures)

    except Exception as exc:
        logger.exception("[Shipping] SCFIS 期货查询失败")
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
