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
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from backend.src.apps.crawler.cattle_global.api.agridata_extra import (
    router as agridata_extra_router,
)
from backend.src.apps.crawler.cattle_global.api.ams_lmr import (
    router as ams_lmr_router,
)
from backend.src.apps.crawler.cattle_global.api.balance_sheet import (
    router as balance_sheet_router,
)
from backend.src.apps.crawler.cattle_global.api.balance_sheet_admin import (
    router as balance_sheet_admin_router,
)
from backend.src.apps.crawler.cattle_global.api.canada_router import (
    router as canada_router,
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
from backend.src.apps.crawler.cattle_global.api.fao_router import (
    router as fao_router,
)
from backend.src.apps.crawler.cattle_global.api.grace import (
    router as grace_router,
)
from backend.src.apps.crawler.cattle_global.api.mars_market import (
    router as mars_market_router,
)
from backend.src.apps.crawler.cattle_global.api.nass_cattle_inventory import (
    router as nass_cattle_inventory_router,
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
    ApiResponse,
    CrawlLogItem,
    CrawlLogsClearResponse,
    CrawlLogsResponse,
    FetchAllRequest,
    FetchAllStartResponse,
    FetchSourceRequest,
    JobStatusResponse,
    ListTablesResponse,
    PaginatedData,
    SourceProgressSchema,
    SourceStatusResponse,
    StatsResponse,
    StopSourceResponse,
    TableSchemaResponse,
)
from backend.src.apps.crawler.cattle_global.api.secex_router import (
    router as secex_router,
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
from backend.src.apps.crawler.cattle_global.api.wasde import (
    router as wasde_router,
)
from backend.src.apps.crawler.cattle_global.application.commands import (
    StopSourceCommand,
)
from backend.src.apps.crawler.cattle_global.application.handlers import (
    FetchAllHandler,
    GetAllStatusHandler,
    GetSourceStatusHandler,
    QueryDataHandler,
    StopSourceHandler,
    _fire_and_forget,
    build_service,
)
from backend.src.apps.crawler.cattle_global.application.handlers.crawl_health_handler import (
    CrawlHealthHandler,
)
from backend.src.apps.crawler.cattle_global.application.job_manager import (
    get_job_manager,
)
from backend.src.apps.crawler.cattle_global.application.queries import (
    GetAllStatusQuery,
    GetSourceStatusQuery,
    GetStatsQuery,
    GetTableSchemaQuery,
    ListTablesQuery,
    QueryDataQuery,
)
from backend.src.db.engine import get_db
from backend.src.shared.core.audit import audit_from_request
from backend.src.shared.core.auth import extract_ws_bearer_token, get_current_user, validate_websocket_token_or_raise
from backend.src.shared.core.config import settings
from backend.src.shared.core.middleware.rate_limit import get_remote_address, rate_limit_dependency

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/cattle-global", tags=["Cattle Global 数据采集"], dependencies=[Depends(get_current_user)]
)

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
router.include_router(ams_lmr_router, prefix="/ams-lmr")
router.include_router(cold_storage_router, prefix="/cold-storage")
# 与前端 src/api/market/usda-market-price.ts 请求路径一致（/usda-market-price/years 等）
router.include_router(usda_market_price_router, prefix="/usda-market-price")
router.include_router(cost_benefit_router)
# T04 Phase 4A: P2 新数据源路由
router.include_router(ers_feed_grains_router, prefix="/ers-feed-grains")
router.include_router(ers_livestock_outlook_router, prefix="/ers-livestock-outlook")
router.include_router(nass_cattle_inventory_router, prefix="/nass-cattle-inventory")
router.include_router(us_drought_router, prefix="/us-drought")
# WASDE 月度供需报告
router.include_router(wasde_router)
# GEE NDVI 植被指数 —— 2026-08-28 数据治理：gee_ndvi 源整体删除（adapter/collector/handler/api
# 及全部注册已移除），确认系统无真实卫星 NDVI 数据，永不挂载。
# GRACE 地下水储量 —— 真表 grace_tws 已装入 GRACE_GSFC 实测数据（2032 行，非 SPEI 模拟），
# 2026-08-24 治理时曾暂停挂载，现恢复（仅暴露真实数据）。
router.include_router(grace_router)
# SECEX 巴西月度贸易数据
router.include_router(secex_router)
# Canada 加拿大牛产业数据（8 个只读端点）
router.include_router(canada_router)
# FAO 供需平衡数据
router.include_router(fao_router)
# D2: Agridata 奶制品端点
router.include_router(agridata_extra_router)
# T03: Shipping 海运运价路由（从独立 /api/v1/shipping 迁移至 /api/v1/cattle-global/shipping）
from backend.src.apps.crawler.cattle_global.shipping.api import excel_router as shipping_excel_router
from backend.src.apps.crawler.cattle_global.shipping.api import router as shipping_router

router.include_router(shipping_router, prefix="/shipping")
router.include_router(shipping_excel_router, prefix="/shipping/excel")

# WebSocket 连接管理
_active_ws_connections: set[WebSocket] = set()
_ws_lock = asyncio.Lock()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 依赖注入：构建领域服务
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _build_service(session: Session):
    """从 Session 构建完整的领域服务(委托给 application handler 工厂)。"""
    return build_service(session, ws_broadcast_fn=_broadcast_ws)


async def _fetch_single_background(
    source_name: str,
    full_refresh: bool,
    service,
    job_id: str,
) -> None:
    """后台执行单个数据源采集（fire-and-forget）。

    在 asyncio.create_task 中运行，不阻塞 HTTP 响应。
    采集完成后自动更新 JobManager 状态并通过 WebSocket 广播。

    Args:
        source_name: 数据源名称
        full_refresh: 是否全量刷新
        service: 领域服务实例
        job_id: 关联的 job ID（用于状态跟踪）
    """
    jm = get_job_manager()
    try:
        await jm.update_source(job_id, source_name, "running", "")
        # 审计 #11：单源路径必须取 per-DB 锁（进程内共享），与 fetch-all 后台任务
        # 并发写同一源 DB 时串行化，防止 SQLITE_BUSY / 写坏库。
        # 使用 fetch_source_guarded（内部 _get_semaphore 加锁）而非裸 fetch_source。
        task = await service.fetch_source_guarded(source_name, full_refresh=full_refresh)
        result = {
            "success": task.status.value == "completed",
            "status": task.status.value,
            "task_id": task.task_id,
            "source_name": task.source_name,
            "rows_fetched": task.rows_fetched,
            "error": task.error_message,
        }
        if result["status"] == "skipped":
            # SKIPPED 独立状态：不计成功也不计失败（审计 A1/#7）
            await jm.update_source(
                job_id,
                source_name,
                "skipped",
                result.get("error") or "Skipped (update window not reached)",
            )
        elif result.get("success"):
            await jm.update_source(
                job_id,
                source_name,
                "completed",
                f"Fetched {result.get('rows_fetched', 0)} rows",
            )
        else:
            await jm.update_source(
                job_id,
                source_name,
                "failed",
                result.get("error", "Fetch failed"),
            )
    except Exception:
        logger.exception("Single fetch background task failed for %s", source_name)
        await jm.update_source(job_id, source_name, "failed", "Background task exception")
    else:
        # 父子级联：澳大利亚采集结束后，顺序采集 mla 子源。
        # 2026-09-06 治理：MLA 已并入 cattle_australia.db，与 australia 落同一物理库，
        # 必须串行（同协程内 await）以规避 SQLITE_BUSY（审计 #11 per-DB 锁的并发等价约束）。
        if source_name == "australia":
            try:
                mla_task = await service.fetch_source_guarded("mla", full_refresh=full_refresh)
                mla_status = mla_task.status.value
                mla_msg = (
                    f"Fetched {mla_task.rows_fetched} rows"
                    if mla_status == "completed"
                    else (mla_task.error_message or "Skipped (update window not reached)")
                )
                await jm.update_source(job_id, "mla", mla_status, mla_msg)
            except Exception:
                logger.exception("Chained mla fetch failed for australia job %s", job_id)
                await jm.update_source(job_id, "mla", "failed", "Chained mla fetch exception")
    finally:
        job = await jm.get_job(job_id)
        if job:
            await jm.mark_completed(job_id, succeeded=job.succeeded, failed=job.failed, skipped=job.skipped)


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


@router.post("/fetch/{source_name}", status_code=202)
async def fetch_source(
    source_name: str,
    request: FetchSourceRequest | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """采集单个数据源（fire-and-forget 模式）。

    立即返回 jobId，采集在后台执行。
    对指定数据源执行数据采集（从源 DB 读取数据写入 cattle_global.db）。

    Args:
        source_name: 数据源名称（如 'argentina', 'brazil', 'usa' 等）
        request: 可选请求体，支持 fullRefresh 参数
    """
    full_refresh = request.fullRefresh if request else False
    service = _build_service(db)

    # 创建 job 用于状态跟踪
    jm = get_job_manager()

    # 审计 #11 全局互斥：fetch-all 运行中时，单源请求返回 409（避免与 fetch-all 后台
    # 任务并发写同一批源 DB）。仅拦截 fetch_all 类型 job —— 单源之间仍可跨 DB 并行。
    is_running, running_job_id = await jm.is_any_running(kind="fetch_all")
    if is_running:
        raise HTTPException(
            status_code=409,
            detail=f"已有全量采集任务正在运行 (job_id={running_job_id})，请等待完成后再试",
        )

    # 澳大利亚父子级联：mla 子源随父源一并采集（2026-09-06 治理：MLA 已并入
    # cattle_australia.db）。级联在单后台任务内顺序执行，故 job total 计为 2。
    total = 2 if source_name == "australia" else 1
    job = await jm.create_job(total=total, kind="fetch_single")

    # fire-and-forget: 后台执行采集（使用 _fire_and_forget 保存 task 引用 + 异常回调）
    _fire_and_forget(
        _fetch_single_background(source_name, full_refresh, service, job.job_id),
        name=f"fetch_single_{source_name}_{job.job_id}",
    )

    return {
        "status": "started",
        "jobId": job.job_id,
        "sourceName": source_name,
        "message": f"已启动 {source_name} 采集 (job_id={job.job_id})，进度请通过 WebSocket 监听",
    }


# 交付文档《安全设计》限流矩阵：采集批量端点 5 次/分钟（IP 维度专用桶）
# rate 以"每秒令牌数"计：5/min ≈ 0.0834/s，burst=5 允许瞬时重试
_fetch_all_limiter = rate_limit_dependency(
    rate=5 / 60,
    burst=5,
    ttl=600,
    key_func=get_remote_address,
)


@router.post(
    "/fetch-all",
    response_model=FetchAllStartResponse,
    status_code=202,
    dependencies=[Depends(_fetch_all_limiter)],
)
async def fetch_all(
    request: FetchAllRequest | None = None,
    db: Session = Depends(get_db),
    # 注意：不能写 Request | None —— 新版 FastAPI/Pydantic 会把它当响应字段解析导致路由注册失败
    raw: Request = None,
) -> FetchAllStartResponse:
    """一键采集全部数据（fire-and-forget 模式）。

    立即返回 job_id，采集在后台执行，进度通过 WebSocket 推送。
    并发控制：同一时间只允许一个 job 运行。

    Returns:
        FetchAllStartResponse with job_id for status polling
    """
    service = _build_service(db)
    handler = FetchAllHandler(service)
    full_refresh = request.fullRefresh if request else False
    # 契约落地（审计 #12）：读取 sourceNames，非空时只采集指定子集
    source_names = request.sourceNames if request and request.sourceNames else None
    try:
        job_id, total = await handler.handle_async(
            ws_broadcast_fn=_broadcast_ws,
            full_refresh=full_refresh,
            source_names=source_names,
        )
        if raw is not None:
            audit_from_request(
                raw,
                action="crawler.fetch_all.start",
                resource=f"sources={','.join(source_names) if source_names else 'all'} full_refresh={full_refresh}",
                result="started",
                detail={"job_id": job_id, "total": total},
            )
        return FetchAllStartResponse(
            status="started",
            jobId=job_id,
            totalSources=total,
            message=f"已启动全量采集 (job_id={job_id})，进度请通过 WebSocket 监听或轮询 /fetch-all/status/{job_id}",
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("fetch_all fire-and-forget failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/fetch-all/status/{job_id}", response_model=JobStatusResponse)
async def get_fetch_all_status(job_id: str) -> JobStatusResponse:
    """查询 fetch-all job 的状态。

    前端通过轮询此端点获取实时采集进度（配合 WebSocket 推送）。

    Args:
        job_id: 采集任务的唯一 ID（由 POST /fetch-all 返回）
    """
    jm = get_job_manager()
    job = await jm.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} 不存在")

    return JobStatusResponse(
        jobId=job.job_id,
        status=job.status,
        total=job.total,
        succeeded=job.succeeded,
        failed=job.failed,
        completed=job.completed,
        startedAt=job.started_at,
        completedAt=job.completed_at,
        sources=[
            SourceProgressSchema(
                sourceName=s.source_name,
                status=s.status,
                message=s.message,
                timestamp=s.timestamp,
            )
            for s in job.sources.values()
        ],
    )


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


@router.get("/data/{source_name}/{table_name}")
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
) -> ApiResponse[PaginatedData]:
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
    return ApiResponse(
        success=True,
        data=PaginatedData(
            rows=result.get("rows", []),
            total=result.get("total", 0),
            page=result.get("page", page),
            page_size=result.get("page_size", page_size),
        ),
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

# 从 COLLECTOR_REGISTRY 推导，确保与 infrastructure 一致


@router.get("/sources/health")
async def get_all_sources_health(
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, Any]]:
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
    handler = CrawlHealthHandler(db)
    result = await handler.get_all_sources_health()
    return ApiResponse(success=True, data=result)


@router.get("/sources/{source_name}/health")
async def get_source_health(
    source_name: str,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, Any]]:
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
    if not CrawlHealthHandler.is_known_source(source_name):
        raise HTTPException(
            status_code=404,
            detail=f"Unknown source: {source_name}. Available: {', '.join(CrawlHealthHandler.get_all_source_names())}",
        )

    handler = CrawlHealthHandler(db)

    try:
        stats = await handler.get_source_health(source_name)
        return ApiResponse(success=True, data=stats)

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
    token = extract_ws_bearer_token(websocket)
    if not token:
        await websocket.accept()
        await websocket.close(code=4001, reason="Missing token")
        return
    if not await validate_websocket_token_or_raise(websocket, token):
        await websocket.accept()
        await websocket.close(code=4001, reason="Invalid token")
        return
    await websocket.accept()
    async with _ws_lock:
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
                    logger.exception("WebSocket heartbeat error (client=%s)", id(websocket))

                    break

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as exc:
        logger.warning("WebSocket error: %s", exc)
    finally:
        async with _ws_lock:
            _active_ws_connections.discard(websocket)


async def _broadcast_ws(message: dict[str, Any]) -> None:
    """向所有已连接的 WebSocket 客户端广播消息。

    使用 asyncio.Lock 保护 _active_ws_connections 的读写操作，
    避免并发 add/discard 导致的数据竞争。

    Args:
        message: 要发送的消息字典
    """
    disconnected: set[WebSocket] = set()
    async with _ws_lock:
        connections = list(_active_ws_connections)
    tasks = []
    for ws in connections:
        tasks.append(_ws_send(ws, message, disconnected))

    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)

    async with _ws_lock:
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
    if not CrawlHealthHandler.is_known_source(source_name):
        raise HTTPException(
            status_code=404,
            detail=f"Unknown source: {source_name}. Available: {', '.join(CrawlHealthHandler.get_all_source_names())}",
        )

    handler = CrawlHealthHandler(db)
    try:
        records = await handler.get_crawl_logs(source_name, limit=limit)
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
                level=rec.level,
                traceId=rec.trace_id,
                durationMs=rec.duration_ms,
                httpStatusCode=rec.http_status_code,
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
    if not CrawlHealthHandler.is_known_source(source_name):
        raise HTTPException(
            status_code=404,
            detail=f"Unknown source: {source_name}. Available: {', '.join(CrawlHealthHandler.get_all_source_names())}",
        )

    handler = CrawlHealthHandler(db)
    try:
        deleted = await handler.clear_crawl_logs(source_name)
        return CrawlLogsClearResponse(sourceName=source_name, deleted=deleted, success=True)
    except Exception as exc:
        logger.exception("Failed to clear crawl logs for %s", source_name)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to clear crawl logs for {source_name}: {exc}",
        ) from exc


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据库统一健康检查（P2-5）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.get("/db/health")
async def db_health_check() -> JSONResponse:
    """对所有物理 DB 文件执行统一健康检查。

    遍历 settings.DB_PATHS 中所有去重后的物理 SQLite 文件，
    对每个 DB 执行 PRAGMA integrity_check 验证数据完整性，
    并收集文件大小和 WAL 大小信息。

    Returns:
        {
            "status": "ok" | "degraded",
            "total": 20,
            "healthy": 19,
            "unhealthy": 1,
            "databases": [
                {
                    "name": "cattle_argentina.db",
                    "path": "/data/...",
                    "status": "ok" | "error",
                    "file_size_bytes": 12345,
                    "wal_size_bytes": 678,
                    "error": null | "error message"
                },
                ...
            ]
        }

    如果有任何 DB 不可用，返回 HTTP 503 而非 500。
    """
    # 收集去重后的物理 DB 路径
    db_paths: dict[str, Path] = {}
    for source_name, path in settings.DB_PATHS.items():
        resolved = Path(str(path)).resolve()
        key = str(resolved)
        if key not in db_paths:
            db_paths[key] = resolved

    results: list[dict[str, Any]] = []
    healthy_count = 0
    unhealthy_count = 0

    for db_key, db_path in sorted(db_paths.items()):
        entry: dict[str, Any] = {
            "name": db_path.name,
            "path": str(db_path),
            "status": "unknown",
            "file_size_bytes": None,
            "wal_size_bytes": None,
            "error": None,
        }

        try:
            if db_path.exists():
                entry["file_size_bytes"] = db_path.stat().st_size
                wal_path = Path(str(db_path) + "-wal")
                if wal_path.exists():
                    entry["wal_size_bytes"] = wal_path.stat().st_size

                # PRAGMA integrity_check
                conn = sqlite3.connect(str(db_path), timeout=5)
                try:
                    cursor = conn.execute("PRAGMA integrity_check")
                    integrity_result = cursor.fetchone()[0]
                    if integrity_result == "ok":
                        entry["status"] = "ok"
                        healthy_count += 1
                    else:
                        entry["status"] = "error"
                        entry["error"] = f"Integrity check failed: {integrity_result}"
                        unhealthy_count += 1
                finally:
                    conn.close()

                # 快速连接验证
                conn2 = sqlite3.connect(str(db_path), timeout=5)
                try:
                    conn2.execute("SELECT 1").fetchone()
                finally:
                    conn2.close()
            else:
                entry["status"] = "missing"
                entry["error"] = "Database file does not exist"
                unhealthy_count += 1

        except Exception as exc:
            entry["status"] = "error"
            entry["error"] = str(exc)
            unhealthy_count += 1

        results.append(entry)

    overall_status = "degraded" if unhealthy_count > 0 else "ok"
    http_status = 503 if unhealthy_count > 0 else 200

    return JSONResponse(
        status_code=http_status,
        content={
            "status": overall_status,
            "total": len(results),
            "healthy": healthy_count,
            "unhealthy": unhealthy_count,
            "databases": results,
        },
    )
