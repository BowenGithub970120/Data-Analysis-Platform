"""Cattle Global API —— FastAPI 路由。

提供 RESTful 接口 + WebSocket 实时进度推送。

端点：
  GET    /api/v1/cattle-global/sources                    — 所有数据源状态
  GET    /api/v1/cattle-global/sources/{source_name}      — 单个数据源状态
  POST   /api/v1/cattle-global/fetch/{source_name}        — 采集单个数据源
  POST   /api/v1/cattle-global/fetch-all                  — 批量采集
  POST   /api/v1/cattle-global/stop/{source_name}         — 停止采集
  GET    /api/v1/cattle-global/data/{source}/{table}      — 查询数据
  GET    /api/v1/cattle-global/schema/{source}/{table}    — 表结构
  GET    /api/v1/cattle-global/tables                     — 列出所有表
  GET    /api/v1/cattle-global/stats                      — 统计概览
  GET    /api/v1/cattle-global/sources/health             — 所有源健康状态
  GET    /api/v1/cattle-global/sources/{name}/health      — 单源健康详情
  GET    /api/v1/cattle-global/logs/{source_name}         — 采集日志（前端爬虫控制台迁移 2026-07-10）
  DELETE /api/v1/cattle-global/logs/{source_name}         — 清空采集日志
  WS     /api/v1/cattle-global/ws/progress                — WebSocket 进度

CP2 新增 4 个采样接口（架构 §4.2 + 7.1）：
  GET    /api/v1/cattle-global/usa/nass-cattle-data/sample
  GET    /api/v1/cattle-global/europe/meat-prod/sample
  GET    /api/v1/cattle-global/australia/mla-saleyard/sample
  GET    /api/v1/cattle-global/uruguay/weekly-dressing/sample

2026-07-11 新增供需平衡表路由(USDA PS&D, 10 国 + 中国独立公式 = 11 市场):
  GET    /api/v1/cattle-global/balance-sheet/countries          — 11 国列表
  GET    /api/v1/cattle-global/balance-sheet/{code}             — 单国原始数据(无派生)
  POST   /api/v1/cattle-global/balance-sheet/admin/pull         — 手动触发拉取
  GET    /api/v1/cattle-global/balance-sheet/admin/status       — 拉取状态
  GET    /api/v1/cattle-global/balance-sheet/admin/logs         — 拉取历史
  GET    /api/v1/cattle-global/balance-sheet/admin/summary/{code} — 单国概览

中国牛肉供需平衡表路由(从 /global/china/* 迁移):
  GET    /api/v1/cattle-global/china/years                      — 中国平衡表年度
  GET    /api/v1/cattle-global/china/table-data                 — 中国 4 段公式表
  GET    /api/v1/cattle-global/china/kpi                        — 中国最新年度 KPI
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from backend.db.engine import get_db
from backend.src.apps.crawler.cattle_global.api.balance_sheet import (
    router as balance_sheet_router,
)
from backend.src.apps.crawler.cattle_global.api.balance_sheet_admin import (
    router as balance_sheet_admin_router,
)
from backend.src.apps.crawler.cattle_global.api.china_beef import (
    router as china_beef_router,
)
from backend.src.apps.crawler.cattle_global.api.climate_extra import (
    router as climate_extra_router,
)
from backend.src.apps.crawler.cattle_global.api.cold_storage import (
    router as cold_storage_router,
)
from backend.src.apps.crawler.cattle_global.api.cost_benefit import (
    router as cost_benefit_router,
)
from backend.src.apps.crawler.cattle_global.api.ers_feed_grains import (
    router as ers_feed_grains_router,
)
from backend.src.apps.crawler.cattle_global.api.ers_livestock_outlook import (
    router as ers_livestock_outlook_router,
)
from backend.src.apps.crawler.cattle_global.api.mars_market import (
    router as mars_market_router,
)
from backend.src.apps.crawler.cattle_global.api.nass_cattle_inventory import (
    router as nass_cattle_inventory_router,
)
from backend.src.apps.crawler.cattle_global.api.oecd_meat import (
    router as oecd_meat_router,
)
from backend.src.apps.crawler.cattle_global.api.pagination_config import MAX_PAGE
from backend.src.apps.crawler.cattle_global.api.sample_data import (
    australia_router as sample_australia_mla_router,
)
from backend.src.apps.crawler.cattle_global.api.sample_data import (
    europe_router as sample_europe_meat_router,
)
from backend.src.apps.crawler.cattle_global.api.sample_data import (
    uruguay_router as sample_uruguay_dressing_router,
)
from backend.src.apps.crawler.cattle_global.api.sample_data import (
    usa_router as sample_usa_nass_router,
)
from backend.src.apps.crawler.cattle_global.api.schemas import (
    AllStatusResponse,
    CrawlLogItem,
    CrawlLogsClearResponse,
    CrawlLogsResponse,
    FetchAllRequest,
    FetchAllResponse,
    FetchSourceRequest,
    FetchSourceResponse,
    ListTablesResponse,
    QueryDataResponse,
    SourceStatusResponse,
    StatsResponse,
    StopSourceResponse,
    TableSchemaResponse,
)
from backend.src.apps.crawler.cattle_global.api.us_drought import (
    router as us_drought_router,
)
from backend.src.apps.crawler.cattle_global.api.usa_inventory_clean import (
    router as usa_inventory_clean_router,
)
from backend.src.apps.crawler.cattle_global.api.usda_market_price import (
    router as usda_market_price_router,
)
from backend.src.apps.crawler.cattle_global.application.commands import (
    FetchAllCommand,
    FetchSourceCommand,
    StopSourceCommand,
)
from backend.src.apps.crawler.cattle_global.application.handlers import (
    FetchAllHandler,
    FetchSourceHandler,
    GetAllStatusHandler,
    GetSourceStatusHandler,
    QueryDataHandler,
    StopSourceHandler,
)
from backend.src.apps.crawler.cattle_global.application.queries import (
    GetAllStatusQuery,
    GetSourceStatusQuery,
    GetStatsQuery,
    GetTableSchemaQuery,
    ListTablesQuery,
    QueryDataQuery,
)
from backend.src.apps.crawler.cattle_global.domain.services import CattleGlobalDomainService
from backend.src.apps.crawler.cattle_global.infrastructure.repositories import (
    SqlCrawlCheckpointRepository,
    SqlDataQueryRepository,
    SqlDataSourceRepository,
    SqlFetchTaskRepository,
)
from backend.src.apps.crawler.cattle_global.infrastructure.repositories.crawl_log_repository import (
    CrawlLogRepository,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/cattle-global", tags=["Cattle Global 数据采集"])

# 注册 CP2 4 个采样路由（架构 §4.2 + 7.1）
router.include_router(sample_usa_nass_router)
router.include_router(sample_europe_meat_router)
router.include_router(sample_australia_mla_router)
router.include_router(sample_uruguay_dressing_router)
router.include_router(usa_inventory_clean_router)
router.include_router(china_beef_router)
router.include_router(climate_extra_router)
# 重要: balance_sheet_admin_router 必须在 balance_sheet_router 之前注册
# 因为 balance_sheet_router 有 /balance-sheet/{country_code} catch-all,会拦截 /balance-sheet/admin/*
router.include_router(balance_sheet_admin_router)
router.include_router(balance_sheet_router)
router.include_router(mars_market_router)
router.include_router(cold_storage_router, prefix="/cold-storage")
router.include_router(usda_market_price_router)
router.include_router(cost_benefit_router)
# T04 Phase 4A: P2 新数据源路由
router.include_router(ers_feed_grains_router, prefix="/ers-feed-grains")
router.include_router(ers_livestock_outlook_router, prefix="/ers-livestock-outlook")
router.include_router(nass_cattle_inventory_router, prefix="/nass-cattle-inventory")
router.include_router(us_drought_router, prefix="/us-drought")
# OECD MEAT_CONSUMP 牛肉人均消费量
router.include_router(oecd_meat_router, prefix="/oecd")

# WebSocket 连接管理
_active_ws_connections: set[WebSocket] = set()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 依赖注入：构建领域服务
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _build_service(session: Session) -> CattleGlobalDomainService:
    """从 Session 构建完整的领域服务。

    注入 4 个仓储实现，注册 WebSocket 进度回调。

    SqlDataQueryRepository 不再需要 Session 参数用于数据查询
    （改为 sqlite3 直连源 DB），但保留 Session 用于 get_stats()
    中读取 crawl_checkpoint 表。
    """
    source_repo = SqlDataSourceRepository(session)
    task_repo = SqlFetchTaskRepository(session)
    checkpoint_repo = SqlCrawlCheckpointRepository(session)
    query_repo = SqlDataQueryRepository(session=session)

    service = CattleGlobalDomainService(
        session=session,
        source_repo=source_repo,
        task_repo=task_repo,
        checkpoint_repo=checkpoint_repo,
        query_repo=query_repo,
    )

    # 注册 WebSocket 进度推送
    def _ws_progress(source_name: str, status: str, message: str) -> None:
        _broadcast_ws(
            {
                "type": "progress",
                "sourceName": source_name,
                "status": status,
                "message": message,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    service.on_progress(_ws_progress)

    return service


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据源状态
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/sources", response_model=AllStatusResponse)
async def get_all_sources(db: Session = Depends(get_db)) -> AllStatusResponse:
    """获取所有数据源的状态。

    返回每个数据源的名称、国家、类型、表数量、总行数、最后采集时间等。
    """
    service = _build_service(db)
    handler = GetAllStatusHandler(service)
    result = await handler.handle(GetAllStatusQuery())
    return AllStatusResponse(**result)


@router.get("/sources/{source_name}", response_model=SourceStatusResponse)
async def get_source_status(
    source_name: str,
    db: Session = Depends(get_db),
) -> SourceStatusResponse:
    """获取单个数据源的详细状态。

    Args:
        source_name: 数据源名称（如 'argentina', 'brazil'）
    """
    service = _build_service(db)
    handler = GetSourceStatusHandler(service)
    result = await handler.handle(GetSourceStatusQuery(source_name=source_name))

    if "error" in result and result.get("source") == source_name and not result.get("tables"):
        raise HTTPException(status_code=404, detail=result["error"])

    return SourceStatusResponse(**result)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据采集
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.post("/fetch/{source_name}", response_model=FetchSourceResponse)
async def fetch_source(
    source_name: str,
    request: FetchSourceRequest | None = None,
    db: Session = Depends(get_db),
) -> FetchSourceResponse:
    """采集单个数据源。

    对指定数据源执行数据采集（从源 DB 读取数据写入 cattle_global.db）。

    Args:
        source_name: 数据源名称（如 'argentina', 'brazil', 'usa' 等）
        request: 可选请求体，支持 fullRefresh 参数
    """
    full_refresh = request.fullRefresh if request else False
    service = _build_service(db)
    handler = FetchSourceHandler(service)
    result = await handler.handle(FetchSourceCommand(source_name=source_name, full_refresh=full_refresh))

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result.get("error", "Fetch failed"))

    return FetchSourceResponse(**result)


@router.post("/fetch-all", response_model=FetchAllResponse)
async def fetch_all(
    request: FetchAllRequest | None = None,
    db: Session = Depends(get_db),
) -> FetchAllResponse:
    """批量采集数据源。

    如果不指定 sourceNames，则采集所有数据源。
    采集在后台并行执行，通过 WebSocket 推送实时进度。

    Args:
        request: 可选，指定要采集的数据源列表
    """
    source_names = request.sourceNames if request else []
    full_refresh = request.fullRefresh if request else False
    service = _build_service(db)
    handler = FetchAllHandler(service)
    result = await handler.handle(FetchAllCommand(source_names=source_names, full_refresh=full_refresh))
    return FetchAllResponse(**result)


@router.post("/stop/{source_name}", response_model=StopSourceResponse)
async def stop_source(
    source_name: str,
    db: Session = Depends(get_db),
) -> StopSourceResponse:
    """停止正在运行的采集。

    Args:
        source_name: 数据源名称
    """
    service = _build_service(db)
    handler = StopSourceHandler(service)
    result = await handler.handle(StopSourceCommand(source_name=source_name))
    return StopSourceResponse(**result)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据查询
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/data/{source_name}/{table_name}", response_model=QueryDataResponse)
async def query_data(
    source_name: str,
    table_name: str,
    # CP2 调整：max_page 100 → 8（架构 §6 T03 + pagination_config.MAX_PAGE）
    # 配合 page_size=500 → 单次最大 4000 行；大表走 /sample 顶层接口
    page: int = Query(1, ge=1, le=MAX_PAGE),
    # 分页上限放宽到 50000。本国大表（cepea_precos 35k / b3_bgi_futures 11k）单页拉全；
    # 跨国源带 filter 时单页拿全。
    # 仍保留 le=50000 防止 OOM；如需全表可加 `?page_size=50000`。
    page_size: int = Query(500, ge=1, le=50000),
    # 跨国源按列等值过滤（FAO/COMTRADE/MLA 按 area/reporter_name 等），避免前端分页漏国家数据
    filter_column: str | None = Query(None, description="按列等值过滤（跨国源用）"),
    filter_value: str | None = Query(None, description="过滤值（与 filter_column 配对）"),
    date_start: str | None = Query(None, description="日期范围起始（YYYY-MM-DD）"),
    date_end: str | None = Query(None, description="日期范围结束（YYYY-MM-DD）"),
    db: Session = Depends(get_db),
) -> QueryDataResponse:
    """分页查询指定数据源表的数据。

    Args:
        source_name: 数据源名称
        table_name: 表名（不含 source 前缀）
        page: 页码
        page_size: 每页条条数（最大 500）
        filter_column: 跨国源按列等值过滤（避免分页漏数据，例：FAO 的 area='Brazil'）
        filter_value: 过滤值
        date_start: 日期范围起始（YYYY-MM-DD）
        date_end: 日期范围结束（YYYY-MM-DD）
    """
    service = _build_service(db)
    handler = QueryDataHandler(service)
    # 构造 filters dict（仅在两者都提供时生效）
    filters: dict | None = None
    if filter_column and filter_value is not None:
        filters = {filter_column: filter_value}
    # 构造 date_range dict
    date_range: dict | None = None
    if date_start or date_end:
        date_range = {}
        if date_start:
            date_range["start"] = date_start
        if date_end:
            date_range["end"] = date_end
    result = await handler.handle_query_data(
        QueryDataQuery(
            source_name=source_name,
            table_name=table_name,
            filters=filters,
            page=page,
            page_size=page_size,
            date_range=date_range,
        )
    )
    return QueryDataResponse(
        rows=result.get("rows", []),
        total=result.get("total", 0),
        page=result.get("page", page),
        pageSize=result.get("page_size", page_size),
        error=result.get("error"),
    )


@router.get("/schema/{source_name}/{table_name}", response_model=TableSchemaResponse)
async def get_table_schema(
    source_name: str,
    table_name: str,
    db: Session = Depends(get_db),
) -> TableSchemaResponse:
    """获取指定表的结构信息（列名 + 类型 + 行数）。

    Args:
        source_name: 数据源名称
        table_name: 表名（不含 source 前缀）
    """
    service = _build_service(db)
    handler = QueryDataHandler(service)
    result = await handler.handle_get_schema(GetTableSchemaQuery(source_name=source_name, table_name=table_name))
    return TableSchemaResponse(**result)


@router.get("/tables", response_model=ListTablesResponse)
async def list_tables(
    source_name: str | None = Query(None),
    db: Session = Depends(get_db),
) -> ListTablesResponse:
    """列出所有已采集的表（可按数据源过滤）。

    Args:
        source_name: 可选数据源名称过滤
    """
    service = _build_service(db)
    handler = QueryDataHandler(service)
    result = await handler.handle_list_tables(ListTablesQuery(source_name=source_name))
    return ListTablesResponse(**result)


@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    source_name: str | None = Query(None),
    db: Session = Depends(get_db),
) -> StatsResponse:
    """获取数据统计概览。

    Args:
        source_name: 可选数据源名称过滤
    """
    service = _build_service(db)
    handler = QueryDataHandler(service)
    result = await handler.handle_get_stats(GetStatsQuery(source_name=source_name))
    return StatsResponse(**result)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 健康检查
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 所有数据源名称（与 _SOURCE_META 保持同步）
ALL_SOURCES: list[str] = [
    "argentina",
    "brazil",
    "usa",
    "australia",
    "canada",
    "europe",
    "new_zealand",
    "uruguay",
    "uk",
    "climate",
    "comtrade",
    "fao",
    "mla",
    "mars",
    "cold_storage",
    "cftc_cot",
    "nass_pasture_crop",
    "grain_futures",
    "pasture_weather",
    "pasture_pdsi",
    "pasture_spei",
    "pasture_ndvi",
    "ers_feed_grains",
    "ers_livestock_outlook",
    "nass_cattle_inventory",
    "us_drought",
    "oecd",
]


@router.get("/sources/health")
async def get_all_sources_health(
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """获取所有数据源的健康状态。

    基于 crawl_log 表计算每个数据源的：
    - status: healthy / degraded / failed / unknown
    - latest_date: 最近一次成功采集的日期
    - rows_total: 累计采集行数
    - last_collect_at: 最近一次采集时间
    - recent_success_rate: 最近 7 天成功率

    Returns:
        {
            "sources": [{source_health}, ...],
            "summary": {"healthy": N, "degraded": N, "failed": N, "unknown": N}
        }
    """
    repo = CrawlLogRepository(db)
    sources: list[dict[str, Any]] = []
    summary: dict[str, int] = {"healthy": 0, "degraded": 0, "failed": 0, "unknown": 0}

    for source_name in ALL_SOURCES:
        try:
            stats = await repo.get_health_stats(source_name)
            sources.append(stats)
            status = stats.get("status", "unknown")
            if status in summary:
                summary[status] += 1
        except Exception as exc:
            logger.warning("Failed to get health stats for %s: %s", source_name, exc)
            sources.append(
                {
                    "name": source_name,
                    "status": "unknown",
                    "latest_date": None,
                    "rows_total": 0,
                    "last_collect_at": None,
                    "recent_success_rate": 0.0,
                    "errors": [str(exc)],
                }
            )
            summary["unknown"] += 1

    return {"sources": sources, "summary": summary}


@router.get("/sources/{source_name}/health")
async def get_source_health(
    source_name: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """获取单个数据源的详细健康信息。

    包含健康统计 + 最近 10 条采集日志。

    Args:
        source_name: 数据源名称（如 'brazil'）

    Returns:
        {
            "name": "brazil",
            "status": "healthy",
            "latest_date": "2026-07-06",
            "rows_total": 12345,
            "last_collect_at": "2026-07-06T09:00:00",
            "recent_success_rate": 1.0,
            "errors": [],
            "recent_logs": [...]
        }
    """
    if source_name not in ALL_SOURCES:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown source: {source_name}. Available: {', '.join(ALL_SOURCES)}",
        )

    repo = CrawlLogRepository(db)

    try:
        stats = await repo.get_health_stats(source_name)

        # 附加最近的采集日志
        recent_logs = await repo.get_recent_logs(source_name, limit=10)
        stats["recent_logs"] = [
            {
                "id": log.id,
                "table_name": log.table_name,
                "status": log.status.value if log.status else "unknown",
                "rows_inserted": log.rows_inserted,
                "started_at": log.started_at.isoformat() if log.started_at else None,
                "completed_at": log.completed_at.isoformat() if log.completed_at else None,
                "error_message": log.error_message,
            }
            for log in recent_logs
        ]

        return stats

    except Exception as exc:
        logger.exception("Failed to get health stats for %s", source_name)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get health stats for {source_name}: {exc}",
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# WebSocket 实时进度
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.websocket("/ws/progress")
async def ws_progress(websocket: WebSocket) -> None:
    """WebSocket 端点 —— 实时推送采集进度。

    客户端连接后自动接收所有数据源的采集进度消息。
    消息格式：
    {
        "type": "progress",
        "sourceName": "argentina",
        "status": "running",
        "message": "Starting fetch for argentina",
        "timestamp": "2026-01-01T00:00:00+00:00"
    }
    """
    await websocket.accept()
    _active_ws_connections.add(websocket)

    try:
        # 发送欢迎消息
        await websocket.send_json(
            {
                "type": "connected",
                "sourceName": "",
                "status": "connected",
                "message": "WebSocket connected — receiving Cattle Global progress updates",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

        # 保持连接，等待客户端断开
        while True:
            try:
                # 接收客户端消息（心跳 / ping）
                data = await asyncio.wait_for(websocket.receive_text(), timeout=60)
                if data == "ping":
                    await websocket.send_json(
                        {
                            "type": "pong",
                            "sourceName": "",
                            "status": "",
                            "message": "pong",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    )
            except asyncio.TimeoutError:
                # 发送心跳保持连接
                try:
                    await websocket.send_json(
                        {
                            "type": "heartbeat",
                            "sourceName": "",
                            "status": "",
                            "message": "",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    )
                except Exception:
                    break

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as exc:
        logger.warning("WebSocket error: %s", exc)
    finally:
        _active_ws_connections.discard(websocket)


def _broadcast_ws(message: dict[str, Any]) -> None:
    """向所有已连接的 WebSocket 客户端广播消息。

    使用 asyncio.create_task 异步发送，不阻塞调用方。

    Args:
        message: 要发送的消息字典
    """
    disconnected: set[WebSocket] = set()
    for ws in _active_ws_connections:
        try:
            # 使用 create_task 非阻塞发送
            asyncio.create_task(_ws_send(ws, message, disconnected))
        except Exception:
            disconnected.add(ws)
    _active_ws_connections.difference_update(disconnected)


async def _ws_send(
    ws: WebSocket,
    message: dict[str, Any],
    disconnected: set[WebSocket],
) -> None:
    """异步发送单条 WebSocket 消息。"""
    try:
        await ws.send_json(message)
    except Exception:
        disconnected.add(ws)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 采集日志（迁移前端爬虫控制台，2026-07-10）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/logs/{source_name}", response_model=CrawlLogsResponse)
async def get_crawl_logs(
    source_name: str,
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> CrawlLogsResponse:
    """获取指定数据源的最近采集日志。

    返回 crawl_log 表中 source_name 匹配的最近 N 条记录（按 started_at 降序）。
    用于前端爬虫控制台显示采集历史，等价于老架构的
    `GET /api/v1/crawler/cattle_global/logs/{script_key}`。

    Args:
        source_name: 数据源名称（必须为 ALL_SOURCES 之一）
        limit: 返回条数上限（默认 200，最大 1000）

    Returns:
        { sourceName, logs: [CrawlLogItem...], total }
    """
    if source_name not in ALL_SOURCES:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown source: {source_name}. Available: {', '.join(ALL_SOURCES)}",
        )

    repo = CrawlLogRepository(db)
    try:
        records = await repo.get_recent_logs(source_name, limit=limit)
        logs = [
            CrawlLogItem(
                id=rec.id,
                sourceName=rec.source_name,
                tableName=rec.table_name,
                status=rec.status.value if rec.status else "unknown",
                rowsInserted=rec.rows_inserted,
                startedAt=rec.started_at.isoformat() if rec.started_at else None,
                completedAt=rec.completed_at.isoformat() if rec.completed_at else None,
                errorMessage=rec.error_message,
            )
            for rec in records
        ]
        return CrawlLogsResponse(sourceName=source_name, logs=logs, total=len(logs))
    except Exception as exc:
        logger.exception("Failed to get crawl logs for %s", source_name)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get crawl logs for {source_name}: {exc}",
        ) from exc


@router.delete("/logs/{source_name}", response_model=CrawlLogsClearResponse)
async def clear_crawl_logs(
    source_name: str,
    db: Session = Depends(get_db),
) -> CrawlLogsClearResponse:
    """清空指定数据源的全部采集日志。

    等价于老架构的
    `DELETE /api/v1/crawler/cattle_global/logs/{script_key}`。

    Args:
        source_name: 数据源名称

    Returns:
        { sourceName, deleted: N, success: true }
    """
    if source_name not in ALL_SOURCES:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown source: {source_name}. Available: {', '.join(ALL_SOURCES)}",
        )

    repo = CrawlLogRepository(db)
    try:
        deleted = await repo.delete_logs(source_name)
        return CrawlLogsClearResponse(sourceName=source_name, deleted=deleted, success=True)
    except Exception as exc:
        logger.exception("Failed to clear crawl logs for %s", source_name)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to clear crawl logs for {source_name}: {exc}",
        ) from exc
