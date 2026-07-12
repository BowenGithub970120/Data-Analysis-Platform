"""全球供需平衡表 Admin API(2026-07-11 新增)。

职责:
- 手动触发拉取(POST /admin/pull)
- 查询拉取状态(GET /admin/status)
- 查询拉取历史(GET /admin/logs)
- 查询某国 DB 概览(GET /admin/summary/{code})

集成到 /system/crawler-console 菜单的 Cattle Global 数据源卡片:
  后端路由: /api/v1/cattle-global/balance-sheet/admin/*
  前端卡片: CATTLE_GLOBAL_CARDS['usda_psd']
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_db import (
    get_db_path,
    init_schema,
)
from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_repository import (
    GlobalPsdRepository,
)
from backend.src.apps.crawler.cattle_global.infrastructure.db.usda_psd_puller import (
    ConfigurationError,
    UsdaPsdPuller,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/balance-sheet/admin", tags=["global-balance-sheet-admin"])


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
    init_schema()
    puller = UsdaPsdPuller()
    try:
        result = await puller.pull_all(trigger=req.trigger, countries=req.countries)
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
    init_schema()
    repo = GlobalPsdRepository()
    latest = repo.get_latest_pull_log()
    summary = repo.get_all_summary()

    # 检查 API key 是否配置
    import os

    api_key = os.environ.get("USDA_FAS_API_KEY", "").strip()
    api_key_configured = bool(api_key)

    return StatusResponse(
        latest=PullLogEntry(**latest) if latest else None,
        summary=AllSummary(**summary),
        db_path=str(get_db_path()),
        api_key_configured=api_key_configured,
    )


@router.get(
    "/logs",
    response_model=list[PullLogEntry],
    summary="查询最近 N 条拉取日志",
)
async def get_logs(limit: int = 20) -> list[PullLogEntry]:
    init_schema()
    repo = GlobalPsdRepository()
    logs = repo.get_pull_log(limit=limit)
    return [PullLogEntry(**log) for log in logs]


@router.get(
    "/summary/{country_code}",
    response_model=CountrySummary,
    summary="查询某国数据概览(用于前端 status 卡片)",
)
async def get_country_summary(country_code: str) -> CountrySummary:
    iso = country_code.upper()
    init_schema()
    repo = GlobalPsdRepository()
    countries = {c["iso_code"] for c in repo.list_countries()}
    if iso not in countries:
        raise HTTPException(status_code=404, detail=f"Country '{country_code}' not in target list")
    summary = repo.get_count_summary(iso)
    return CountrySummary(iso=iso, **summary)
