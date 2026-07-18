"""全球供需平衡表 Admin API(2026-07-11 新增)。

职责:
- 手动触发拉取(POST /admin/pull)
- 查询拉取状态(GET /admin/status)
- 查询拉取历史(GET /admin/logs)
- 查询某国 DB 概览(GET /admin/summary/{code})

集成到 /system/crawler-console 菜单的 Cattle Global 数据源卡片:
  后端路由: /api/v1/cattle-global/balance-sheet/admin/*
  前端卡片: CATTLE_GLOBAL_CARDS['usda_psd']

DDD 分层: api → application/handlers → infrastructure
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.src.apps.crawler.cattle_global.application.handlers.balance_sheet_admin_handler import (
    BalanceSheetAdminHandler,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/balance-sheet/admin", tags=["global-balance-sheet-admin"])

# 全局 Handler 实例(无状态,可复用)
_admin_handler = BalanceSheetAdminHandler()


# ━━━ Response Schemas ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class PullRequest(BaseModel):
    """POST /admin/pull 请求体"""

    trigger: str = Field(default="admin", description="触发来源标签(admin / manual / cli)")
    countries: list[str] | None = Field(default=None, description="ISO 代码子集,None=全 10 国（非中国）")


class CountryPullResult(BaseModel):
    """单国拉取结果"""

    iso: str
    status: str  # 'success' / 'empty' / 'failed'
    records: int = 0
    inserted: int = 0
    updated: int = 0
    error: str | None = None


class PullResponse(BaseModel):
    """POST /admin/pull 响应"""

    log_id: int
    status: str  # 'success' / 'partial' / 'failed'
    countries_attempted: int
    countries_succeeded: int
    records_inserted: int
    records_updated: int
    duration_seconds: float
    error_message: str | None = None
    country_results: list[CountryPullResult]


class CountrySummary(BaseModel):
    """某国数据概览"""

    iso: str
    total: int
    years: int
    attributes: int
    last_fetched: str | None


class AllSummary(BaseModel):
    """全球(10 国,非中国)总览"""

    total_records: int
    countries_with_data: int
    last_fetched: str | None


class PullLogEntry(BaseModel):
    """拉取日志条目"""

    id: int
    pull_at: str
    trigger: str
    status: str
    countries_attempted: int
    countries_succeeded: int
    records_inserted: int
    records_updated: int
    error_message: str | None
    duration_seconds: float | None


class StatusResponse(BaseModel):
    """GET /admin/status 响应"""

    latest: PullLogEntry | None
    summary: AllSummary
    db_path: str
    api_key_configured: bool


# ━━━ 端点 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@router.post(
    "/pull",
    response_model=PullResponse,
    summary="手动触发拉取 10 国（非中国）USDA FAS PS&D 数据",
)
async def trigger_pull(req: PullRequest) -> PullResponse:
    ConfigurationError = _admin_handler.get_configuration_error_type()
    try:
        result = await _admin_handler.trigger_pull(trigger=req.trigger, countries=req.countries)
    except ConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return PullResponse(
        log_id=result["log_id"],
        status=result["status"],
        countries_attempted=result["countries_attempted"],
        countries_succeeded=result["countries_succeeded"],
        records_inserted=result["records_inserted"],
        records_updated=result["records_updated"],
        duration_seconds=result["duration_seconds"],
        error_message=result["error_message"],
        country_results=[CountryPullResult(**r) for r in result["country_results"]],
    )


@router.get(
    "/status",
    response_model=StatusResponse,
    summary="查询最近拉取状态 + 全局概览",
)
async def get_status() -> StatusResponse:
    result = _admin_handler.get_status()
    latest = result["latest"]
    summary = result["summary"]

    return StatusResponse(
        latest=PullLogEntry(**latest) if latest else None,
        summary=AllSummary(**summary),
        db_path=result["db_path"],
        api_key_configured=result["api_key_configured"],
    )


@router.get(
    "/logs",
    response_model=list[PullLogEntry],
    summary="查询最近 N 条拉取日志",
)
async def get_logs(limit: int = 20) -> list[PullLogEntry]:
    logs = _admin_handler.get_logs(limit=limit)
    return [PullLogEntry(**log) for log in logs]


@router.get(
    "/summary/{country_code}",
    response_model=CountrySummary,
    summary="查询某国数据概览(用于前端 status 卡片)",
)
async def get_country_summary(country_code: str) -> CountrySummary:
    iso = country_code.upper()
    try:
        summary = _admin_handler.get_country_summary(iso)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return CountrySummary(**summary)
