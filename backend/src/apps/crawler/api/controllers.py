"""爬虫领域 - FastAPI 控制器（单 Router 版本）

将 article/task/source/process 子路由器展开到主路由器，
避免子路由器 prefix 与 router_registry 期望的挂载路径不匹配。

@deprecated (2026-05-25): Articles endpoints 已迁至 routers/beef/articles.py
  原 /api/crawler/articles/* → /api/v1/beef/articles/*
  DDD 桥接端点 manual/stop 已迁至 routers/beef/article_crawler.py (/api/v1/article-crawler/ddd/*)
  保留: tasks, sources, process (爬虫进程管理 / WebSocket) 暂不受影响
"""

import asyncio
import contextlib
import json
import logging
import sqlite3
import time
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)

from backend.core.auth import extract_ws_bearer_token, get_current_user, validate_websocket_token_or_raise

from ..application.command_handlers import ArticleCommandHandler, CrawlTaskCommandHandler, DataSourceCommandHandler
from ..application.commands import (
    BatchDeleteArticlesCommand,
    CreateArticleCommand,
    CreateCrawlTaskCommand,
    CreateDataSourceCommand,
    DeleteArticleCommand,
    DeleteCrawlTaskCommand,
    DeleteDataSourceCommand,
    DisableDataSourceCommand,
    EnableDataSourceCommand,
    UpdateArticleCommand,
    UpdateCrawlTaskStatusCommand,
    UpdateDataSourceCommand,
)
from ..application.queries import (
    GetArticleByIdQuery,
    GetArticlesQuery,
    GetCrawlTasksQuery,
    GetDataSourcesQuery,
    GetFilterOptionsQuery,
    GetSourcesQuery,
    GetStatsQuery,
)
from ..application.query_handlers import ArticleQueryHandler, CrawlTaskQueryHandler, DataSourceQueryHandler
from ..domain.services import CrawlerProcessService, MooketAuthService
from ..infrastructure.repositories import SQLiteArticleRepository, SQLiteCrawlTaskRepository, SQLiteDataSourceRepository
from .schemas import (
    VALID_CRAWLER_NAMES,
    ArticleBatchDeleteRequest,
    ArticleBatchDeleteResponse,
    ArticleCreateRequest,
    ArticleDeleteResponse,
    ArticleListResponse,
    ArticleUpdateRequest,
    ConfigUpdateRequest,
    CrawlTaskCreateRequest,
    CrawlTaskListResponse,
    CrawlTaskStatusUpdateRequest,
    DataSourceCreateRequest,
    DataSourceListResponse,
    DataSourceUpdateRequest,
    FilterOptionsResponse,
    MooketLoginVerifyRequest,
    MooketLoginVerifyResponse,
    MooketManualLoginRequest,
    MooketManualLoginResponse,
    MooketQrcodeImageResponse,
    MooketQrcodeLoginResponse,
    MooketQrcodeStatusResponse,
    MooketSmsRequest,
    MooketSmsResponse,
    SourcesResponse,
    StartCrawlerRequest,
    StatsResponse,
)

# 创建仓储实例
_article_repo = SQLiteArticleRepository()
_task_repo = SQLiteCrawlTaskRepository()
_source_repo = SQLiteDataSourceRepository()

router = APIRouter(prefix="/api/v1/crawler", tags=["爬虫管理"])


# ==================== 文章路由 /api/crawler/articles/* ====================
# [WARN] @deprecated: 已迁至 routers/beef/articles.py → /api/v1/beef/articles/*
# 保留此路由仅向后兼容，新代码请使用 /api/v1/beef/articles/*


@router.get("/articles", response_model=ArticleListResponse)
async def get_articles(
    keyword: str = "",
    source: str = "",
    category: str = "",
    product_type: str = "",
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "publish_time",
    order: str = "desc",
    date_from: str = "",
    date_to: str = "",
):
    """获取文章列表"""
    query = GetArticlesQuery(
        keyword=keyword,
        source=source,
        category=category,
        product_type=product_type,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        order=order,
        date_from=date_from,
        date_to=date_to,
    )
    handler = ArticleQueryHandler(_article_repo)
    result = handler.handle_get_articles(query)
    return result


@router.get("/articles/sources", response_model=SourcesResponse)
async def get_sources():
    """获取所有来源"""
    query = GetSourcesQuery()
    handler = ArticleQueryHandler(_article_repo)
    result = handler.handle_get_sources(query)
    return result


@router.get("/articles/filter-options", response_model=FilterOptionsResponse)
async def get_filter_options():
    """获取筛选选项"""
    query = GetFilterOptionsQuery()
    handler = ArticleQueryHandler(_article_repo)
    result = handler.handle_get_filter_options(query)
    return result


@router.get("/articles/stats", response_model=StatsResponse)
async def get_article_stats():
    """获取统计信息"""
    query = GetStatsQuery()
    handler = ArticleQueryHandler(_article_repo)
    result = handler.handle_get_stats(query)
    return result


@router.get("/articles/{article_id}", response_model=dict)
async def get_article_by_id(article_id: int):
    """根据ID获取文章"""
    query = GetArticleByIdQuery(article_id=article_id)
    handler = ArticleQueryHandler(_article_repo)
    result = handler.handle_get_by_id(query)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "文章不存在"))
    return result


@router.post("/articles", status_code=201)
async def create_article(request: ArticleCreateRequest):
    """创建文章"""
    command = CreateArticleCommand(
        title=request.title,
        content=request.content,
        source=request.source,
        url=request.url,
        publish_time=request.publishTime,
        category=request.category,
        product_type=request.productType,
        metadata=request.metadata,
    )
    handler = ArticleCommandHandler(_article_repo)
    return handler.handle_create(command)


@router.put("/articles/{article_id}")
async def update_article(article_id: int, request: ArticleUpdateRequest):
    """更新文章"""
    command = UpdateArticleCommand(
        article_id=article_id,
        title=request.title,
        content=request.content,
        source=request.source,
        url=request.url,
        publish_time=request.publishTime,
        category=request.category,
        product_type=request.productType,
        metadata=request.metadata,
    )
    handler = ArticleCommandHandler(_article_repo)
    result = handler.handle_update(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "文章不存在"))
    return result


@router.delete("/articles/{article_id}", response_model=ArticleDeleteResponse)
async def delete_article(article_id: int):
    """删除文章"""
    command = DeleteArticleCommand(article_id=article_id)
    handler = ArticleCommandHandler(_article_repo)
    result = handler.handle_delete(command)
    return {"success": result.get("success", False)}


@router.post("/articles/batch-delete", response_model=ArticleBatchDeleteResponse)
async def batch_delete_articles(request: ArticleBatchDeleteRequest):
    """批量删除文章"""
    command = BatchDeleteArticlesCommand(article_ids=request.ids)
    handler = ArticleCommandHandler(_article_repo)
    result = handler.handle_batch_delete(command)
    return result


# ==================== 爬取任务路由 /api/crawler/tasks/* ====================


@router.get("/tasks", response_model=CrawlTaskListResponse)
async def get_tasks(status: str | None = None):
    """获取任务列表"""
    query = GetCrawlTasksQuery(status=status)
    handler = CrawlTaskQueryHandler(_task_repo)
    result = handler.handle_get_tasks(query)
    return result


@router.post("/tasks", status_code=201)
async def create_task(request: CrawlTaskCreateRequest):
    """创建任务"""
    command = CreateCrawlTaskCommand(
        name=request.name,
        source=request.source,
        config=request.config,
    )
    handler = CrawlTaskCommandHandler(_task_repo)
    return handler.handle_create(command)


@router.put("/tasks/{task_id}/status")
async def update_task_status(task_id: int, request: CrawlTaskStatusUpdateRequest):
    """更新任务状态"""
    command = UpdateCrawlTaskStatusCommand(
        task_id=task_id,
        status=request.status,
        error=request.error,
    )
    handler = CrawlTaskCommandHandler(_task_repo)
    result = handler.handle_update_status(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "任务不存在"))
    return result


@router.delete("/tasks/{task_id}")
async def delete_task(task_id: int):
    """删除任务"""
    command = DeleteCrawlTaskCommand(task_id=task_id)
    handler = CrawlTaskCommandHandler(_task_repo)
    result = handler.handle_delete(command)
    return {"success": result.get("success", False)}


# ==================== 数据源路由 /api/crawler/sources/* ====================


@router.get("/sources", response_model=DataSourceListResponse)
async def list_sources(enabled_only: bool = False):
    """获取数据源列表"""
    query = GetDataSourcesQuery(enabled_only=enabled_only)
    handler = DataSourceQueryHandler(_source_repo)
    result = handler.handle_get_sources(query)
    return result


@router.post("/sources", status_code=201)
async def create_source(request: DataSourceCreateRequest):
    """创建数据源"""
    command = CreateDataSourceCommand(
        name=request.name,
        url=request.url,
        source_type=request.sourceType,
        enabled=request.enabled,
    )
    handler = DataSourceCommandHandler(_source_repo)
    return handler.handle_create(command)


@router.put("/sources/{source_id}")
async def update_source(source_id: int, request: DataSourceUpdateRequest):
    """更新数据源"""
    command = UpdateDataSourceCommand(
        source_id=source_id,
        name=request.name,
        url=request.url,
        source_type=request.sourceType,
        enabled=request.enabled,
    )
    handler = DataSourceCommandHandler(_source_repo)
    result = handler.handle_update(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "数据源不存在"))
    return result


@router.delete("/sources/{source_id}")
async def delete_source(source_id: int):
    """删除数据源"""
    command = DeleteDataSourceCommand(source_id=source_id)
    handler = DataSourceCommandHandler(_source_repo)
    result = handler.handle_delete(command)
    return {"success": result.get("success", False)}


@router.post("/sources/{source_id}/enable")
async def enable_source(source_id: int):
    """启用数据源"""
    command = EnableDataSourceCommand(source_id=source_id)
    handler = DataSourceCommandHandler(_source_repo)
    result = handler.handle_enable(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "数据源不存在"))
    return result


@router.post("/sources/{source_id}/disable")
async def disable_source(source_id: int):
    """禁用数据源"""
    command = DisableDataSourceCommand(source_id=source_id)
    handler = DataSourceCommandHandler(_source_repo)
    result = handler.handle_disable(command)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "数据源不存在"))
    return result


# ==================== 爬虫进程管理路由 /api/crawler/process/* ====================


def _check_name(name: str) -> None:
    """校验爬虫名称"""
    if name not in VALID_CRAWLER_NAMES:
        raise HTTPException(status_code=400, detail=f"未知爬虫名称: {name}")


# ── 配置 ──────────────────────────────────────────────────────────────────


@router.get("/process/config")
def get_config(_: dict = Depends(get_current_user)):
    """获取爬虫配置"""
    return CrawlerProcessService.load_config()


@router.post("/process/config")
def update_config(body: ConfigUpdateRequest, _: dict = Depends(get_current_user)):
    """更新爬虫配置"""
    ok = CrawlerProcessService.save_config(body.config)
    return {"success": ok}


# ── 状态 ──────────────────────────────────────────────────────────────────


@router.get("/process/status")
def get_all_status(_: dict = Depends(get_current_user)):
    """获取所有爬虫状态"""
    return {"data": CrawlerProcessService.get_all_status()}


@router.get("/process/status/{name}")
def get_status(name: str, _: dict = Depends(get_current_user)):
    """获取指定爬虫状态"""
    _check_name(name)
    return {"data": CrawlerProcessService.get_status(name)}


# ── 统计 ──────────────────────────────────────────────────────────────────


@router.get("/process/stats")
def get_all_stats(_: dict = Depends(get_current_user)):
    """获取所有爬虫统计"""
    return {"data": CrawlerProcessService.get_all_stats()}


@router.get("/process/stats/{name}")
def get_stats(name: str, _: dict = Depends(get_current_user)):
    """获取指定爬虫统计"""
    _check_name(name)
    return {"data": CrawlerProcessService.get_stats(name)}


# ── 日志 ──────────────────────────────────────────────────────────────────


@router.get("/process/logs/{name}")
def get_logs(name: str, limit: int = Query(200, ge=1, le=500), _: dict = Depends(get_current_user)):
    """获取爬虫日志"""
    _check_name(name)
    return {"data": CrawlerProcessService.get_logs(name, limit)}


@router.delete("/process/logs/{name}")
def clear_logs(name: str, _: dict = Depends(get_current_user)):
    """清空爬虫日志"""
    _check_name(name)
    CrawlerProcessService.clear_logs(name)
    return {"success": True}


# ── 启停 ──────────────────────────────────────────────────────────────────


@router.post("/process/start/{name}")
def start_crawler(name: str, body: StartCrawlerRequest, _: dict = Depends(get_current_user)):
    """启动爬虫"""
    _check_name(name)
    from backend.crawlers.mooket_macro_data import MooketMacroAuthError

    try:
        ok, message = CrawlerProcessService.start_crawler(
            name,
            catid=body.catid,
            start_date=body.start_date,
            end_date=body.end_date,
            phone=body.phone,
            sms_code=body.sms_code,
            request_sms=body.request_sms,
            product_category=body.product_category,
            keyword=body.keyword,
            limit=body.limit,
            page_size=body.page_size,
            category=body.category,
            miniapp_id=body.miniapp_id,
            max_pages=body.max_pages,
            max_records=body.max_records,
            incremental=body.incremental,
            accounts=body.accounts,
            keywords=body.keywords,
        )
    except MooketMacroAuthError as e:
        raise HTTPException(status_code=401, detail=f"牧集未登录: {e}")
    if not ok:
        raise HTTPException(status_code=409, detail=message)
    return {"success": True, "message": message}


@router.post("/process/stop/{name}")
def stop_crawler(name: str, miniapp_id: str | None = None, _: dict = Depends(get_current_user)):
    """停止爬虫"""
    _check_name(name)
    CrawlerProcessService.stop_crawler(name, miniapp_id=miniapp_id)
    return {"success": True, "message": f"{name} 爬虫停止信号已发送"}


# ── 牧集认证状态 ──────────────────────────────────────────────────────────


@router.get("/process/mooket/auth-status")
def get_mooket_auth_status(_: dict = Depends(get_current_user)):
    """获取牧集登录认证状态"""
    return CrawlerProcessService.get_mooket_auth_status()


@router.delete("/process/mooket/auth")
def delete_mooket_auth(_: dict = Depends(get_current_user)):
    """清除牧集登录认证数据"""
    from pathlib import Path

    from backend.utils.db_path import get_db_path

    try:
        auth_file = Path(get_db_path("mooket_auth.json"))
        status_file = Path(get_db_path("mooket_qrcode_status.json"))
        if auth_file.exists():
            auth_file.unlink()
        if status_file.exists():
            status_file.unlink()
        return {"success": True, "message": "牧集认证数据已清除"}
    except Exception as _exc:
        logger.exception("Suppressed error in controllers")
        raise HTTPException(status_code=500, detail="清除认证数据失败") from None


# ── 牧集二维码登录 /api/crawler/process/mooket/* ──────────────────────────


@router.get("/process/mooket/qrcode-status", response_model=MooketQrcodeStatusResponse)
def get_mooket_qrcode_status(_: dict = Depends(get_current_user)):
    """获取扫码登录状态"""
    return MooketAuthService.get_qrcode_status()


@router.get("/process/mooket/qrcode-image", response_model=MooketQrcodeImageResponse)
def get_mooket_qrcode_image(_: dict = Depends(get_current_user)):
    """生成牧集扫码登录二维码"""
    try:
        data_url, uuid = MooketAuthService.get_qrcode_image()
        MooketAuthService._write_qrcode_status("waiting", "请用牧集APP扫码，扫码后点击确认登录", uuid)
        MooketAuthService.start_qrcode_background(uuid)
        return {"image": data_url}
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成二维码失败: {e}") from e


@router.post("/process/mooket/open-browser")
def open_mooket_browser(_: dict = Depends(get_current_user)):
    """启动 Playwright 有头浏览器打开扫码页面"""
    try:
        data_url, uuid = MooketAuthService.get_qrcode_image()
        scan_url = f"https://web.mooket.com/login?redirect=/marketTrends/index&uuid={uuid}"
        MooketAuthService._write_qrcode_status("waiting", "请用牧集APP扫码，扫码后点击确认登录", uuid)
        MooketAuthService.open_browser_and_start(uuid, scan_url)
        MooketAuthService.start_qrcode_background(uuid)
        return {"success": True, "uuid": uuid, "url": scan_url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"启动浏览器失败: {e}") from e


@router.post("/process/mooket/capture-after-scan")
def capture_after_scan(_: dict = Depends(get_current_user)):
    """获取扫码后的认证数据"""
    return MooketAuthService.get_auth_after_scan()


@router.post("/process/mooket/login-confirm")
def login_confirm(_: dict = Depends(get_current_user)):
    """确认扫码登录"""
    return MooketAuthService.login_confirm()


@router.post("/process/mooket/request-sms", response_model=MooketSmsResponse)
def request_sms(body: MooketSmsRequest, _: dict = Depends(get_current_user)):
    """请求发送短信验证码"""
    result = MooketAuthService.request_sms(body.phone)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message"))
    return result


@router.post("/process/mooket/qrcode-login", response_model=MooketQrcodeLoginResponse)
def qrcode_login(_: dict = Depends(get_current_user)):
    """DOM 监听模式扫码登录"""
    return MooketAuthService.qrcode_login(phone="")


@router.post("/process/mooket/manual-login", response_model=MooketManualLoginResponse)
def manual_login(body: MooketManualLoginRequest, _: dict = Depends(get_current_user)):
    """手动浏览器+短信验证码登录"""
    result = MooketAuthService.manual_sms_login(body.phone, "")
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message"))
    return result


@router.post("/process/mooket/login-verify", response_model=MooketLoginVerifyResponse)
def login_verify(body: MooketLoginVerifyRequest, _: dict = Depends(get_current_user)):
    """验证 SMS 登录"""
    result = MooketAuthService.verify_sms_login(body.session_id, body.sms_code)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message"))
    return result


# ── WebSocket 实时日志 ────────────────────────────────────────────────────


_STATUS_CACHE: dict[str, tuple[list, float]] = {}
_STATUS_CACHE_TTL = 2.0


@router.websocket("/process/ws/logs/{name}")
async def ws_logs(websocket: WebSocket, name: str):
    """实时日志流 WebSocket"""
    if name not in VALID_CRAWLER_NAMES:
        await websocket.close(code=4000)
        return

    token = extract_ws_bearer_token(websocket)
    try:
        validate_websocket_token_or_raise(websocket, token)
    except Exception as _exc:
        logger.exception("Suppressed error in controllers")
        await websocket.close(code=4401)
        return

    # 回传客户端请求的 subprotocol（浏览器规范：客户端发 Sec-WebSocket-Protocol 时，服务端必须选一个回传）
    requested = websocket.headers.get("sec-websocket-protocol", "")
    subprotocol = None
    if requested:
        for item in requested.split(","):
            candidate = item.strip()
            if candidate.lower().startswith("bearer."):
                subprotocol = candidate
                break
    await websocket.accept(subprotocol=subprotocol)

    try:
        sent = 0
        while True:
            logs = CrawlerProcessService.get_logs(name, limit=500)
            if len(logs) > sent:
                new_lines = logs[sent:]
                for line in new_lines:
                    await websocket.send_text(json.dumps({"log": line}))
                sent = len(logs)

            # 推送状态（2秒缓存）
            now_ts = time.time()
            cached = _STATUS_CACHE.get(name)
            if not cached or (now_ts - cached[1]) > _STATUS_CACHE_TTL:
                status = CrawlerProcessService.get_status(name)
                _STATUS_CACHE[name] = (status, now_ts)
                await websocket.send_text(json.dumps({"status": status}))

            await asyncio.sleep(2)

    except WebSocketDisconnect:
        # 客户端正常断开，无需打 traceback
        logger.debug("ws_logs client disconnected: %s", name)
    except Exception:
        logger.exception("Unhandled error in ws_logs for %s", name)
    finally:
        with contextlib.suppress(Exception):
            await websocket.close()


# ── 小程序爬虫列表 ─────────────────────────────────────────────────────


@router.get("/process/mini-program/list")
def list_mini_programs(_: dict = Depends(get_current_user)):
    """获取已注册的小程序爬虫列表"""
    try:
        # 显式导入所有爬虫子类以触发 __init_subclass__ 注册
        import backend.crawlers.miniapp.abagui_crawler  # noqa: F401
        import backend.crawlers.miniapp.cokuai_crawler  # noqa: F401
        from backend.crawlers.miniapp.base_crawler import CRAWLER_REGISTRY

        items = []
        for miniapp_id, crawler_cls in CRAWLER_REGISTRY.items():
            items.append(
                {
                    "id": miniapp_id,
                    "name": crawler_cls.miniapp_name,
                    "emoji": crawler_cls.miniapp_emoji,
                    "description": f"{crawler_cls.miniapp_name} 小程序价格爬虫",
                    "enabled": True,
                    "api_url": "",
                    "auth_config": {},
                }
            )
        return {"data": items}
    except Exception:
        return {"data": []}


# ── 小程序价格数据查询 ──────────────────────────────────────────────


@router.get("/process/wechat-prices")
def get_wechat_prices(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = Query(""),
    sources: str = Query(""),
    categories: str = Query(""),
    origins: str = Query(""),
    factories: str = Query(""),
    date_from: str = Query(""),
    date_to: str = Query(""),
    sort_by: str = Query("published_date"),
    sort_order: str = Query("desc"),
    _: dict = Depends(get_current_user),
):
    """查询小程序价格数据"""
    import sqlite3

    from backend.crawlers.config import MARKET_PRICES_DB

    try:
        conn = sqlite3.connect(MARKET_PRICES_DB)
        conn.row_factory = sqlite3.Row

        where = ["pr.data_source IN ('酷快', '阿巴圭')"]
        params = []

        if keyword:
            where.append("(pr.product_name LIKE ? OR pr.origin LIKE ? OR p.factory_code LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"])

        if sources:
            src_list = [s.strip() for s in sources.split(",") if s.strip()]
            if src_list:
                # Map source_miniapp to data_source
                mapped_src_list = ["酷快" if s == "cokuai" else "阿巴圭" if s == "abagui" else s for s in src_list]
                placeholders = ",".join(["?" for _ in mapped_src_list])
                where.append(f"pr.data_source IN ({placeholders})")
                params.extend(mapped_src_list)

        if categories:
            cat_list = [c.strip() for c in categories.split(",") if c.strip()]
            if cat_list:
                placeholders = ",".join(["?" for _ in cat_list])
                where.append(f"pr.product_category IN ({placeholders})")
                params.extend(cat_list)

        if origins:
            org_list = [o.strip() for o in origins.split(",") if o.strip()]
            if org_list:
                placeholders = ",".join(["?" for _ in org_list])
                where.append(f"pr.origin IN ({placeholders})")
                params.extend(org_list)

        if factories:
            fac_list = [f.strip() for f in factories.split(",") if f.strip()]
            if fac_list:
                placeholders = ",".join(["?" for _ in fac_list])
                where.append(f"p.factory_code IN ({placeholders})")
                params.extend(fac_list)

        if date_from:
            where.append("p.created_at >= ?")
            params.append(date_from)
        if date_to:
            where.append("p.created_at <= ?")
            date_to_val = date_to
            if len(date_to_val) == 10:
                date_to_val += " 23:59:59"
            params.append(date_to_val)

        where_clause = " AND ".join(where)

        # Sort (whitelist only)
        allowed_sort = {
            "source_miniapp": "pr.data_source",
            "product_name": "pr.product_name",
            "product_category": "pr.product_category",
            "origin": "pr.origin",
            "price": "p.price",
            "published_date": "p.date",
        }
        sort_col = allowed_sort.get(sort_by, "p.date")
        sort_dir = "DESC" if sort_order.lower() == "desc" else "ASC"

        # Count
        count_sql = f"SELECT COUNT(*) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE {where_clause}"
        total = conn.execute(count_sql, params).fetchone()[0]

        # Data
        data_sql = (
            f"SELECT p.*, pr.data_source as source_miniapp, pr.product_name, pr.product_category, pr.origin, p.factory_code as part, p.date as published_date "
            f"FROM prices p JOIN products pr ON p.sku_code = pr.sku_code "
            f"WHERE {where_clause} ORDER BY {sort_col} {sort_dir} LIMIT ? OFFSET ?"
        )
        offset = (page - 1) * page_size
        rows = conn.execute(data_sql, params + [page_size, offset]).fetchall()

        items = []
        for row in rows:
            item = dict(row)
            # Map data_source back to source_miniapp for frontend compatibility
            if item.get("source_miniapp") == "酷快":
                item["source_miniapp"] = "cokuai"
            elif item.get("source_miniapp") == "阿巴圭":
                item["source_miniapp"] = "abagui"
            items.append(item)

        conn.close()

        return {"data": {"list": items, "total": total}}
    except Exception as e:
        logger.exception(f"查询小程序价格数据失败: {e}")
        return {"data": {"list": [], "total": 0}}


@router.get("/process/wechat-prices/distinct")
def get_wechat_prices_distinct(_: dict = Depends(get_current_user)):
    """获取筛选选项的唯一值"""
    import sqlite3

    from backend.crawlers.config import MARKET_PRICES_DB

    try:
        conn = sqlite3.connect(MARKET_PRICES_DB)
        conn.row_factory = sqlite3.Row

        categories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT product_category FROM products WHERE data_source IN ('酷快', '阿巴圭') AND product_category != '' ORDER BY product_category"
            ).fetchall()
        ]
        origins = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT origin FROM products WHERE data_source IN ('酷快', '阿巴圭') AND origin != '' ORDER BY origin"
            ).fetchall()
        ]
        factories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT factory_code FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source IN ('酷快', '阿巴圭') AND factory_code != '' ORDER BY factory_code"
            ).fetchall()
        ]

        conn.close()
        return {"data": {"categories": categories, "origins": origins, "factories": factories}}
    except Exception as e:
        logger.exception(f"获取唯一值失败: {e}")
        return {"data": {"categories": [], "origins": [], "factories": []}}


# ── 小程序价格数据导入（Excel）──────────────────────────────────────────


# wechat_miniapp_prices 全部列（与 base_crawler._insert_price 一致）
_WECHAT_PRICE_COLUMNS: list[str] = [
    "source_miniapp",
    "product_name",
    "product_category",
    "origin",
    "part",
    "price",
    "price_min",
    "price_max",
    "price_unit",
    "price_type",
    "quantity",
    "quantity_unit",
    "published_date",
    "article_url",
    "article_title",
    "raw_data",
    "feeding_mode",
    "spec",
    "warehouse",
    "brand",
    "remark",
]

# Excel 表头 → DB 列名 映射
# 同时支持：英文 DB 列名、中文显示名、常见别名
_HEADER_ALIASES: dict[str, str] = {
    # 英文列名直通
    "source_miniapp": "source_miniapp",
    "source": "source_miniapp",
    "数据来源": "source_miniapp",
    "来源": "source_miniapp",
    "product_name": "product_name",
    "name": "product_name",
    "产品名称": "product_name",
    "产品名": "product_name",
    "名称": "product_name",
    "部位": "product_name",  # 用户确认：Excel 部位列 = product_name
    "product_category": "product_category",
    "category": "product_category",
    "产品分类": "product_category",
    "产品类别": "product_category",  # 用户确认：Excel 产品类别 = product_category
    "origin": "origin",
    "country": "origin",
    "产地": "origin",
    "国家": "origin",
    "part": "part",
    "factory": "part",
    "factory_number": "part",
    "factoryNumber": "part",
    "厂号": "part",
    "厂家": "part",
    "price": "price",
    "价格": "price",
    "价格（元/吨）": "price",  # 用户确认：Excel 价格（元/吨）列 = price
    "价格(元/吨)": "price",
    "价格（元/kg）": "price",
    "价格(元/kg)": "price",
    "average": "price",
    "avg": "price",
    "均价": "price",
    "price_min": "price_min",
    "min": "price_min",
    "lowest": "price_min",
    "最低价": "price_min",
    "price_max": "price_max",
    "max": "price_max",
    "highest": "price_max",
    "最高价": "price_max",
    "price_unit": "price_unit",
    "unit": "price_unit",
    "价格单位": "price_unit",
    "单位": "price_unit",
    "price_type": "price_type",
    "type": "price_type",
    "价格类型": "price_type",
    "状态": "price_type",
    "供货类型": "price_type",
    "quantity": "quantity",
    "qty": "quantity",
    "num": "quantity",
    "数量": "quantity",
    "quantity_unit": "quantity_unit",
    "数量单位": "quantity_unit",
    "published_date": "published_date",
    "date": "published_date",
    "release_time": "published_date",
    "releaseTime": "published_date",
    "published": "published_date",
    "发布时间": "published_date",  # 用户确认：Excel 发布时间 = published_date
    "日期": "published_date",
    "article_url": "article_url",
    "url": "article_url",
    "source_url": "article_url",
    "链接": "article_url",
    "原文链接": "article_url",
    "article_title": "article_title",
    "title": "article_title",
    "标题": "article_title",
    "原文标题": "article_title",
    "feeding_mode": "feeding_mode",
    "饲养方式": "feeding_mode",
    "spec": "spec",
    "规格": "spec",
    "warehouse": "warehouse",
    "仓库": "warehouse",
    "brand": "brand",
    "品牌": "brand",
    "remark": "remark",
    "comment": "remark",
    "备注": "remark",
    "raw_data": "raw_data",
    "原始数据": "raw_data",
    "currency": "currency",
    "币种": "currency",
    "货币": "currency",
    "currency_type": "currency",
}


def _ensure_wechat_price_table(conn: sqlite3.Connection) -> None:
    """确保 prices 和 products 表存在（幂等）"""
    # products 表
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_code TEXT NOT NULL UNIQUE,
            data_source TEXT NOT NULL,
            product_category TEXT,
            origin TEXT,
            feeding_mode TEXT,
            product_name TEXT,
            created_at TEXT,
            updated_at TEXT
        )
        """
    )
    # prices 表
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_code TEXT NOT NULL,
            factory_code TEXT,
            date TEXT,
            supply_type TEXT,
            price_type TEXT,
            price REAL,
            currency_type TEXT,
            grade TEXT,
            spec TEXT,
            warehouse TEXT,
            quantity TEXT,
            FOREIGN KEY (sku_code) REFERENCES products(sku_code)
        )
        """
    )
    # 索引
    conn.execute("CREATE INDEX IF NOT EXISTS idx_products_data_source ON products(data_source)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_products_category ON products(product_category)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_products_origin ON products(origin)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_prices_sku_code ON prices(sku_code)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_prices_date ON prices(date)")
    conn.commit()


def _coerce_value(col: str, val: Any) -> Any:
    """根据列名做类型转换；空字符串/NaN 转 None"""
    if val is None:
        return None
    # pandas NaN
    try:
        if isinstance(val, float) and val != val:  # NaN
            return None
    except Exception:
        pass
    if isinstance(val, str):
        s = val.strip()
        if s == "" or s.lower() in ("nan", "null", "none", "nat"):
            return None
        val = s

    if col in ("price", "price_min", "price_max"):
        try:
            return float(val)
        except (TypeError, ValueError):
            return None

    if col == "raw_data":
        if isinstance(val, (dict, list)):
            return json.dumps(val, ensure_ascii=False)
        if isinstance(val, str):
            try:
                # 已是 JSON 字符串
                json.loads(val)
                return val
            except (ValueError, TypeError):
                return json.dumps({"raw": val}, ensure_ascii=False)
        return json.dumps(val, ensure_ascii=False)

    # 其它列：转字符串
    return str(val)


def _import_wechat_prices_sync(file_bytes: bytes, default_source: str, sheet_name: str | int = 0) -> dict:
    """解析 Excel 并写入 wechat_miniapp_prices（同步函数，放到线程池执行）"""
    import io

    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=True)
    ws = wb[sheet_name] if isinstance(sheet_name, str) else wb.worksheets[sheet_name]

    rows_iter = ws.iter_rows(values_only=True)
    try:
        header_row = next(rows_iter)
    except StopIteration:
        return {
            "success": False,
            "message": "Excel 为空",
            "total": 0,
            "inserted": 0,
            "skipped": 0,
            "failed": 0,
            "errors": [],
        }

    # 表头归一化：strip、映射到 DB 列名
    raw_headers = [str(h).strip() if h is not None else "" for h in header_row]
    column_map: list[str | None] = [_HEADER_ALIASES.get(h) for h in raw_headers]
    mapped_cols = [c for c in column_map if c]

    # ── price_unit 自动推断：从价格列标题中提取单位 ──────────────────────
    _UNIT_PATTERNS = [
        ("元/吨", "元/吨"),
        ("元/kg", "元/kg"),
        ("元/千克", "元/千克"),
        ("元/磅", "元/磅"),
        ("$/kg", "$/kg"),
        ("$/MT", "$/MT"),
    ]
    detected_price_unit: str | None = None
    for raw_h in raw_headers:
        if not raw_h:
            continue
        for pattern, unit_str in _UNIT_PATTERNS:
            if pattern in str(raw_h):
                detected_price_unit = unit_str
                break
        if detected_price_unit:
            break

    if not mapped_cols:
        return {
            "success": False,
            "message": f"未识别任何有效列名: {raw_headers}",
            "total": 0,
            "inserted": 0,
            "skipped": 0,
            "failed": 0,
            "errors": [],
        }

    import hashlib
    import os as _os
    from datetime import datetime

    from backend.crawlers.config import MARKET_PRICES_DB

    _os.makedirs(_os.path.dirname(MARKET_PRICES_DB), exist_ok=True)

    conn = sqlite3.connect(MARKET_PRICES_DB, timeout=30)
    conn.row_factory = sqlite3.Row
    _ensure_wechat_price_table(conn)

    total = 0
    inserted = 0
    skipped = 0
    failed = 0
    errors: list[dict] = []

    for row_idx, row in enumerate(rows_iter, start=2):  # 行号从 2 开始（第1行是表头）
        if row is None:
            continue
        # 跳过完全空行
        if all(v is None or (isinstance(v, str) and v.strip() == "") for v in row):
            continue
        total += 1

        # 按表头位置映射到 DB 列
        record: dict[str, Any] = {c: None for c in _WECHAT_PRICE_COLUMNS}
        # 默认 source_miniapp
        if default_source:
            record["source_miniapp"] = default_source
        for col_idx, db_col in enumerate(column_map):
            if db_col is None or col_idx >= len(row):
                continue
            record[db_col] = _coerce_value(db_col, row[col_idx])

        # ── price_unit 兜底：Excel 无 price_unit 列但从价格标题推断出单位 ──
        if record.get("price_unit") is None and detected_price_unit:
            record["price_unit"] = detected_price_unit

        # raw_data 若空且存在数据 → 至少记录原始行
        if not record.get("raw_data"):
            raw_payload = {
                "row": [str(v) if v is not None else "" for v in row],
                "headers": raw_headers,
            }
            record["raw_data"] = json.dumps(raw_payload, ensure_ascii=False)

        try:
            source_miniapp = record.get("source_miniapp", "")
            data_source = (
                "酷快" if source_miniapp == "cokuai" else "阿巴圭" if source_miniapp == "abagui" else source_miniapp
            )

            date = record.get("published_date", "")

            product_category = ""
            product_name = ""

            if source_miniapp == "abagui":
                article_title = record.get("article_title", "")
                if article_title and " - " in article_title:
                    product_category = article_title.split(" - ")[0]
                else:
                    pos = record.get("product_category", "")
                    if pos and "羊" in pos:
                        product_category = "羊产品"
                    elif pos and "猪" in pos:
                        product_category = "猪产品"
                    else:
                        product_category = "牛产品"
                product_name = record.get("product_category", "")
            else:
                product_category = "牛产品"
                product_name = record.get("product_name", "")

            factory_code = record.get("part", "")
            origin = record.get("origin", "")

            raw_price = record.get("price")
            price = None
            if raw_price is not None:
                if source_miniapp == "cokuai":
                    price = float(raw_price) * 1000
                else:
                    price = float(raw_price)

            currency_type = "RMB"
            feeding_mode = record.get("feeding_mode", "")
            price_type = record.get("price_type", "")

            spec = record.get("spec", "")
            warehouse = record.get("warehouse", "")

            quantity_val = record.get("quantity", "")
            quantity_unit = record.get("quantity_unit", "")
            quantity = f"{quantity_val} {quantity_unit}".strip() if quantity_val else ""

            created_at = datetime.now().isoformat()

            # Generate sku_code
            raw_str = f"{data_source}|{origin}|{product_name}|{feeding_mode}"
            sku_code = "WX_" + hashlib.md5(raw_str.encode("utf-8")).hexdigest()[:12].upper()

            # Insert into products
            conn.execute(
                """
                INSERT OR IGNORE INTO products (
                    sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, created_at),
            )

            # Insert into prices
            cur = conn.execute(
                """
                INSERT INTO prices (
                    sku_code, factory_code, date, supply_type, price_type, price, currency_type, 
                    grade, spec, warehouse, quantity
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (sku_code, factory_code, date, "", price_type, price, currency_type, "", spec, warehouse, quantity),
            )

            if cur.rowcount > 0:
                inserted += 1
            else:
                skipped += 1
        except Exception as exc:  # noqa: BLE001
            failed += 1
            if len(errors) < 20:  # 最多记录前 20 条错误
                errors.append({"row": row_idx, "error": str(exc)})

    conn.commit()
    conn.close()

    return {
        "success": True,
        "message": f"解析 {total} 行，成功插入 {inserted} 行，跳过重复 {skipped} 行，失败 {failed} 行",
        "total": total,
        "inserted": inserted,
        "skipped": skipped,
        "failed": failed,
        "errors": errors,
        "mapped_columns": sorted(set(mapped_cols)),
        "detected_price_unit": detected_price_unit,
    }


@router.post("/process/wechat-prices/import")
async def import_wechat_prices(
    file: UploadFile = File(...),
    source: str = Query("", description="默认数据来源（当 Excel 未指定 source_miniapp 时使用）"),
    sheet_name: str = Query("0", description="Sheet 名称或索引（0 表示第一个）"),
    _: dict = Depends(get_current_user),
):
    """从 Excel 导入小程序价格数据

    - 支持 .xlsx / .xls
    - 自动按列名匹配（中英文均可），缺失列留空
    - 重复行自动跳过（基于唯一索引）
    """
    # 1. 校验扩展名
    if not file.filename or "." not in file.filename:
        raise HTTPException(400, "文件名必须包含扩展名")
    ext = file.filename.rsplit(".", 1)[-1].lower()
    if ext not in {"xlsx", "xls"}:
        raise HTTPException(400, f"不支持的文件类型 .{ext}，仅支持 .xlsx / .xls")

    # 2. 限制大小（20MB）
    MAX_SIZE = 20 * 1024 * 1024
    content = await file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(400, "文件大小不能超过 20MB")
    if len(content) == 0:
        raise HTTPException(400, "文件为空")

    # 3. 解析 sheet_name
    if sheet_name.isdigit():
        resolved_sheet: str | int = int(sheet_name)
    else:
        resolved_sheet = sheet_name

    # 4. 放线程池执行（pandas/openpyxl 同步阻塞）
    loop = asyncio.get_running_loop()
    try:
        result = await loop.run_in_executor(None, _import_wechat_prices_sync, content, source, resolved_sheet)
    except Exception as exc:  # noqa: BLE001
        logger.exception(f"导入 Excel 失败: {exc}")
        raise HTTPException(500, f"导入失败: {exc}") from exc

    if not result.get("success"):
        raise HTTPException(400, result.get("message", "导入失败"))

    return {"data": result}


# ==================== 微信公众号价格数据 (wechat_oa_prices) ====================
# 与微信小程序解耦：独立表 wechat_oa_prices、独立 DB、独立端点


# wechat_oa_prices 全部列（参照 wechat_miniapp_prices，与 base_crawler._insert_price 一致）
_WECHAT_OA_PRICE_COLUMNS: list[str] = [
    "source_miniapp",
    "product_name",
    "product_category",
    "origin",
    "part",
    "price",
    "price_min",
    "price_max",
    "price_unit",
    "price_type",
    "quantity",
    "quantity_unit",
    "published_date",
    "article_url",
    "article_title",
    "raw_data",
    "feeding_mode",
    "spec",
    "warehouse",
    "brand",
    "remark",
    "currency",
]


def _ensure_wechat_oa_price_table(conn: sqlite3.Connection) -> None:
    """确保 wechat_oa_prices 表存在（幂等）"""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS wechat_oa_prices (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            source_miniapp  TEXT DEFAULT '',
            product_name    TEXT DEFAULT '',
            product_category TEXT DEFAULT '',
            origin          TEXT DEFAULT '',
            part            TEXT DEFAULT '',
            price           REAL,
            price_min       REAL,
            price_max       REAL,
            price_unit      TEXT DEFAULT '',
            price_type      TEXT DEFAULT '',
            quantity        TEXT DEFAULT '',
            quantity_unit   TEXT DEFAULT '',
            published_date  TEXT DEFAULT '',
            article_url     TEXT DEFAULT '',
            article_title   TEXT DEFAULT '',
            raw_data        TEXT DEFAULT '',
            feeding_mode    TEXT DEFAULT '',
            spec            TEXT DEFAULT '',
            warehouse       TEXT DEFAULT '',
            brand           TEXT DEFAULT '',
            remark          TEXT DEFAULT '',
            currency        TEXT DEFAULT 'RMB',
            created_at      TEXT DEFAULT (datetime('now','localtime'))
        )
        """
    )
    # 唯一索引：去重幂等键
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_wechat_oa_prices_uniq
        ON wechat_oa_prices (
            source_miniapp, product_name, product_category, origin, part,
            price, price_type, published_date
        )
        """
    )
    # 创建日期字段索引以优化查询性能
    conn.execute("CREATE INDEX IF NOT EXISTS idx_wechat_oa_prices_published_date ON wechat_oa_prices(published_date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_wechat_oa_prices_created_at ON wechat_oa_prices(created_at)")
    conn.commit()


@router.get("/process/wechat-oa-prices")
def get_wechat_oa_prices(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = Query(""),
    sources: str = Query(""),
    categories: str = Query(""),
    origins: str = Query(""),
    factories: str = Query(""),
    date_from: str = Query(""),
    date_to: str = Query(""),
    sort_by: str = Query("published_date"),
    sort_order: str = Query("desc"),
    _: dict = Depends(get_current_user),
):
    """查询微信公众号价格数据（独立表 wechat_oa_prices）"""
    from backend.crawlers.config import WECHAT_OA_DB

    try:
        conn = sqlite3.connect(WECHAT_OA_DB)
        conn.row_factory = sqlite3.Row

        where = ["1=1"]
        params = []

        if keyword:
            where.append("(product_name LIKE ? OR origin LIKE ? OR part LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"])

        if sources:
            src_list = [s.strip() for s in sources.split(",") if s.strip()]
            if src_list:
                placeholders = ",".join(["?" for _ in src_list])
                where.append(f"source_miniapp IN ({placeholders})")
                params.extend(src_list)

        if categories:
            cat_list = [c.strip() for c in categories.split(",") if c.strip()]
            if cat_list:
                placeholders = ",".join(["?" for _ in cat_list])
                where.append(f"product_category IN ({placeholders})")
                params.extend(cat_list)

        if origins:
            org_list = [o.strip() for o in origins.split(",") if o.strip()]
            if org_list:
                placeholders = ",".join(["?" for _ in org_list])
                where.append(f"origin IN ({placeholders})")
                params.extend(org_list)

        if factories:
            fac_list = [f.strip() for f in factories.split(",") if f.strip()]
            if fac_list:
                placeholders = ",".join(["?" for _ in fac_list])
                where.append(f"part IN ({placeholders})")
                params.extend(fac_list)

        if date_from:
            where.append("created_at >= ?")
            params.append(date_from)
        if date_to:
            where.append("created_at <= ?")
            date_to_val = date_to
            if len(date_to_val) == 10:
                date_to_val += " 23:59:59"
            params.append(date_to_val)

        where_clause = " AND ".join(where)

        # Sort (whitelist only)
        allowed_sort = {"source_miniapp", "product_name", "product_category", "origin", "price", "published_date"}
        sort_col = sort_by if sort_by in allowed_sort else "published_date"
        sort_dir = "DESC" if sort_order.lower() == "desc" else "ASC"

        # Count
        count_sql = f"SELECT COUNT(*) FROM wechat_oa_prices WHERE {where_clause}"
        total = conn.execute(count_sql, params).fetchone()[0]

        # Data
        offset = (page - 1) * page_size
        data_sql = (
            f"SELECT * FROM wechat_oa_prices WHERE {where_clause} ORDER BY {sort_col} {sort_dir} LIMIT ? OFFSET ?"
        )
        rows = conn.execute(data_sql, params + [page_size, offset]).fetchall()

        items = [dict(row) for row in rows]
        conn.close()

        return {"data": {"list": items, "total": total}}
    except Exception as e:
        logger.exception(f"查询微信公众号价格数据失败: {e}")
        return {"data": {"list": [], "total": 0}}


@router.get("/process/wechat-oa-prices/distinct")
def get_wechat_oa_prices_distinct(_: dict = Depends(get_current_user)):
    """获取微信公众号价格数据筛选选项的唯一值"""
    from backend.crawlers.config import WECHAT_OA_DB

    try:
        conn = sqlite3.connect(WECHAT_OA_DB)
        conn.row_factory = sqlite3.Row

        categories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT product_category FROM wechat_oa_prices WHERE product_category != '' ORDER BY product_category"
            ).fetchall()
        ]
        origins = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT origin FROM wechat_oa_prices WHERE origin != '' ORDER BY origin"
            ).fetchall()
        ]
        factories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT part FROM wechat_oa_prices WHERE part != '' ORDER BY part"
            ).fetchall()
        ]
        sources = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT source_miniapp FROM wechat_oa_prices WHERE source_miniapp != '' ORDER BY source_miniapp"
            ).fetchall()
        ]

        conn.close()
        return {"data": {"categories": categories, "origins": origins, "factories": factories, "sources": sources}}
    except Exception as e:
        logger.exception(f"获取微信公众号唯一值失败: {e}")
        return {"data": {"categories": [], "origins": [], "factories": []}}


def _import_wechat_oa_prices_sync(file_bytes: bytes, default_source: str, sheet_name: str | int = 0) -> dict:
    """解析 Excel 并写入 wechat_oa_prices（同步函数，放到线程池执行）

    与 wechat_miniapp_prices 共用同一份 _HEADER_ALIASES / _coerce_value：
    因为字段语义相同（部位/产品类别/价格（元/吨）→ product_name/product_category/price）。
    """
    import io

    from openpyxl import load_workbook

    from backend.crawlers.config import WECHAT_OA_DB

    wb = load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=True)
    ws = wb[sheet_name] if isinstance(sheet_name, str) else wb.worksheets[sheet_name]

    rows_iter = ws.iter_rows(values_only=True)
    try:
        header_row = next(rows_iter)
    except StopIteration:
        return {
            "success": False,
            "message": "Excel 为空",
            "total": 0,
            "inserted": 0,
            "skipped": 0,
            "failed": 0,
            "errors": [],
        }

    raw_headers = [str(h).strip() if h is not None else "" for h in header_row]
    column_map: list[str | None] = [_HEADER_ALIASES.get(h) for h in raw_headers]
    mapped_cols = [c for c in column_map if c]

    # price_unit 自动推断：从价格列标题中提取单位
    _UNIT_PATTERNS = [
        ("元/吨", "元/吨"),
        ("元/kg", "元/kg"),
        ("元/千克", "元/千克"),
        ("元/磅", "元/磅"),
        ("$/kg", "$/kg"),
        ("$/MT", "$/MT"),
    ]
    detected_price_unit: str | None = None
    for raw_h in raw_headers:
        if not raw_h:
            continue
        for pattern, unit_str in _UNIT_PATTERNS:
            if pattern in str(raw_h):
                detected_price_unit = unit_str
                break
        if detected_price_unit:
            break

    if not mapped_cols:
        return {
            "success": False,
            "message": f"未识别任何有效列名: {raw_headers}",
            "total": 0,
            "inserted": 0,
            "skipped": 0,
            "failed": 0,
            "errors": [],
        }

    import os as _os

    _os.makedirs(_os.path.dirname(WECHAT_OA_DB), exist_ok=True)

    conn = sqlite3.connect(WECHAT_OA_DB, timeout=30)
    conn.row_factory = sqlite3.Row
    _ensure_wechat_oa_price_table(conn)

    total = 0
    inserted = 0
    skipped = 0
    failed = 0
    errors: list[dict] = []

    insert_sql = (
        f"INSERT OR IGNORE INTO wechat_oa_prices ({','.join(_WECHAT_OA_PRICE_COLUMNS)}) "
        f"VALUES ({','.join(['?'] * len(_WECHAT_OA_PRICE_COLUMNS))})"
    )

    for row_idx, row in enumerate(rows_iter, start=2):
        if row is None:
            continue
        if all(v is None or (isinstance(v, str) and v.strip() == "") for v in row):
            continue
        total += 1

        record: dict[str, Any] = {c: None for c in _WECHAT_OA_PRICE_COLUMNS}
        if default_source:
            record["source_miniapp"] = default_source
        for col_idx, db_col in enumerate(column_map):
            if db_col is None or col_idx >= len(row):
                continue
            record[db_col] = _coerce_value(db_col, row[col_idx])

        if record.get("price_unit") is None and detected_price_unit:
            record["price_unit"] = detected_price_unit

        if not record.get("raw_data"):
            raw_payload = {
                "row": [str(v) if v is not None else "" for v in row],
                "headers": raw_headers,
            }
            record["raw_data"] = json.dumps(raw_payload, ensure_ascii=False)

        values = [record.get(c) for c in _WECHAT_OA_PRICE_COLUMNS]
        try:
            cur = conn.execute(insert_sql, values)
            if cur.rowcount > 0:
                inserted += 1
            else:
                skipped += 1
        except Exception as exc:  # noqa: BLE001
            failed += 1
            if len(errors) < 20:
                errors.append({"row": row_idx, "error": str(exc)})

    conn.commit()
    conn.close()

    return {
        "success": True,
        "message": f"解析 {total} 行，成功插入 {inserted} 行，跳过重复 {skipped} 行，失败 {failed} 行",
        "total": total,
        "inserted": inserted,
        "skipped": skipped,
        "failed": failed,
        "errors": errors,
        "mapped_columns": sorted(set(mapped_cols)),
        "detected_price_unit": detected_price_unit,
    }


@router.post("/process/wechat-oa-prices/import")
async def import_wechat_oa_prices(
    file: UploadFile = File(...),
    source: str = Query("", description="默认数据来源（当 Excel 未指定 source_miniapp 时使用）"),
    sheet_name: str = Query("0", description="Sheet 名称或索引（0 表示第一个）"),
    _: dict = Depends(get_current_user),
):
    """从 Excel 导入微信公众号价格数据（写入独立表 wechat_oa_prices）"""
    if not file.filename or "." not in file.filename:
        raise HTTPException(400, "文件名必须包含扩展名")
    ext = file.filename.rsplit(".", 1)[-1].lower()
    if ext not in {"xlsx", "xls"}:
        raise HTTPException(400, f"不支持的文件类型 .{ext}，仅支持 .xlsx / .xls")

    MAX_SIZE = 20 * 1024 * 1024
    content = await file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(400, "文件大小不能超过 20MB")
    if len(content) == 0:
        raise HTTPException(400, "文件为空")

    if sheet_name.isdigit():
        resolved_sheet: str | int = int(sheet_name)
    else:
        resolved_sheet = sheet_name

    loop = asyncio.get_running_loop()
    try:
        result = await loop.run_in_executor(None, _import_wechat_oa_prices_sync, content, source, resolved_sheet)
    except Exception as exc:  # noqa: BLE001
        logger.exception(f"导入微信公众号 Excel 失败: {exc}")
        raise HTTPException(500, f"导入失败: {exc}") from exc

    if not result.get("success"):
        raise HTTPException(400, result.get("message", "导入失败"))

    return {"data": result}
