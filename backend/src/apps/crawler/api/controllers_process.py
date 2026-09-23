"""爬虫领域 - 进程管理路由 /api/v1/crawler/process/*

包含: config, status, stats, logs, start, stop, mooket auth, WebSocket, mini-program

注：原 cattle_global 脚本管理路由（start/stop/status/logs/ws）已于 2026-07-10
迁出至 DDD 模块（backend.src.apps.crawler.cattle_global.api.router）。
"""

import asyncio
import contextlib
import json
import logging
import time

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect

from backend.src.shared.core.auth import extract_ws_bearer_token, get_current_user, validate_websocket_token_or_raise
from backend.src.shared.core.permissions import require_perm

from ..domain.services import CrawlerProcessService, MooketAuthService
from .schemas import (
    VALID_CRAWLER_NAMES,
    ConfigUpdateRequest,
    MooketLoginVerifyRequest,
    MooketLoginVerifyResponse,
    MooketManualLoginRequest,
    MooketManualLoginResponse,
    MooketQrcodeImageResponse,
    MooketQrcodeLoginResponse,
    MooketQrcodeStatusResponse,
    MooketSmsRequest,
    MooketSmsResponse,
    StartCrawlerRequest,
)

logger = logging.getLogger(__name__)

from backend.src.apps import ROUTER_PREFIX

router = APIRouter(prefix=f"{ROUTER_PREFIX}/crawler", tags=["爬虫管理"])


def _check_name(name: str) -> None:
    """校验爬虫名称"""
    if name not in VALID_CRAWLER_NAMES:
        raise HTTPException(status_code=400, detail=f"未知爬虫名称: {name}")


# ==================== 配置 /api/crawler/process/config ====================


@router.get("/process/config")
def get_config(_: dict = Depends(get_current_user)):
    """获取爬虫配置"""
    return CrawlerProcessService.load_config()


@router.post("/process/config")
@require_perm("crawler:api:edit")
def update_config(body: ConfigUpdateRequest, user: dict = Depends(get_current_user)):
    """更新爬虫配置"""
    ok = CrawlerProcessService.save_config(body.config)
    return {"success": ok}


# ==================== 状态 /api/crawler/process/status ====================


@router.get("/process/status")
def get_all_status(_: dict = Depends(get_current_user)):
    """获取所有爬虫状态"""
    return {"data": CrawlerProcessService.get_all_status()}


@router.get("/process/status/{name}")
def get_status(name: str, _: dict = Depends(get_current_user)):
    """获取指定爬虫状态"""
    _check_name(name)
    return {"data": CrawlerProcessService.get_status(name)}


# ==================== 统计 /api/crawler/process/stats ====================


@router.get("/process/stats")
def get_all_stats(_: dict = Depends(get_current_user)):
    """获取所有爬虫统计"""
    return {"data": CrawlerProcessService.get_all_stats()}


@router.get("/process/stats/{name}")
def get_stats(name: str, _: dict = Depends(get_current_user)):
    """获取指定爬虫统计"""
    _check_name(name)
    return {"data": CrawlerProcessService.get_stats(name)}


# ==================== 日志 /api/crawler/process/logs ====================


@router.get("/process/logs/{name}")
def get_logs(name: str, limit: int = Query(200, ge=1, le=500), _: dict = Depends(get_current_user)):
    """获取爬虫日志"""
    _check_name(name)
    return {"data": CrawlerProcessService.get_logs(name, limit)}


@router.delete("/process/logs/{name}")
@require_perm("crawler:api:delete")
def clear_logs(name: str, user: dict = Depends(get_current_user)):
    """清空爬虫日志"""
    _check_name(name)
    CrawlerProcessService.clear_logs(name)
    return {"success": True}


# ==================== 启停 /api/crawler/process/start|stop ====================


@router.post("/process/start/{name}")
@require_perm("crawler:api:start")
def start_crawler(name: str, body: StartCrawlerRequest, user: dict = Depends(get_current_user)):
    """启动爬虫"""
    _check_name(name)
    from backend.src.apps.business_crawler.mooket_macro_data import MooketMacroAuthError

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
@require_perm("crawler:api:stop")
def stop_crawler(name: str, miniapp_id: str | None = None, user: dict = Depends(get_current_user)):
    """停止爬虫"""
    _check_name(name)
    CrawlerProcessService.stop_crawler(name, miniapp_id=miniapp_id)
    return {"success": True, "message": f"{name} 爬虫停止信号已发送"}


# ==================== 牧集认证 /api/crawler/process/mooket/* ====================


@router.get("/process/mooket/auth-status")
def get_mooket_auth_status(_: dict = Depends(get_current_user)):
    """获取牧集登录认证状态"""
    return CrawlerProcessService.get_mooket_auth_status()


@router.delete("/process/mooket/auth")
@require_perm("crawler:api:delete")
def delete_mooket_auth(user: dict = Depends(get_current_user)):
    """清除牧集登录认证数据"""
    from pathlib import Path

    from backend.src.shared.common.db_path import get_db_path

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
@require_perm("crawler:api:openBrowser")
def open_mooket_browser(user: dict = Depends(get_current_user)):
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
@require_perm("crawler:api:capture")
def capture_after_scan(user: dict = Depends(get_current_user)):
    """获取扫码后的认证数据"""
    return MooketAuthService.get_auth_after_scan()


@router.post("/process/mooket/login-confirm")
@require_perm("crawler:api:login")
def login_confirm(user: dict = Depends(get_current_user)):
    """确认扫码登录"""
    return MooketAuthService.login_confirm()


@router.post("/process/mooket/request-sms", response_model=MooketSmsResponse)
@require_perm("crawler:api:request")
def request_sms(body: MooketSmsRequest, user: dict = Depends(get_current_user)):
    """请求发送短信验证码"""
    result = MooketAuthService.request_sms(body.phone)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message"))
    return result


@router.post("/process/mooket/qrcode-login", response_model=MooketQrcodeLoginResponse)
@require_perm("crawler:api:qrcode")
def qrcode_login(user: dict = Depends(get_current_user)):
    """DOM 监听模式扫码登录"""
    return MooketAuthService.qrcode_login(phone="")


@router.post("/process/mooket/manual-login", response_model=MooketManualLoginResponse)
@require_perm("crawler:api:manual")
def manual_login(body: MooketManualLoginRequest, user: dict = Depends(get_current_user)):
    """手动浏览器+短信验证码登录"""
    result = MooketAuthService.manual_sms_login(body.phone, "")
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message"))
    return result


@router.post("/process/mooket/login-verify", response_model=MooketLoginVerifyResponse)
@require_perm("crawler:api:login")
def login_verify(body: MooketLoginVerifyRequest, user: dict = Depends(get_current_user)):
    """验证 SMS 登录"""
    result = MooketAuthService.verify_sms_login(body.session_id, body.sms_code)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message"))
    return result


# ==================== WebSocket 实时日志 /api/crawler/process/ws/logs ====================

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
        logger.debug("ws_logs client disconnected: %s", name)
    except Exception:
        logger.exception("Unexpected error in controllers_process")

        logger.exception("Unhandled error in ws_logs for %s", name)
    finally:
        with contextlib.suppress(Exception):
            await websocket.close()


# ==================== 小程序爬虫列表 /api/crawler/process/mini-program/list ====================


@router.get("/process/mini-program/list")
def list_mini_programs(_: dict = Depends(get_current_user)):
    """获取已注册的小程序爬虫列表"""
    try:
        # 显式导入所有爬虫子类以触发 __init_subclass__ 注册
        import backend.src.apps.business_crawler.miniapp  # noqa: F401 — eager import 触发所有爬虫注册
        from backend.src.apps.business_crawler.miniapp.base_crawler import snapshot_registry_items

        items = []
        for miniapp_id, crawler_cls in snapshot_registry_items():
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
        logger.exception("Unexpected error in controllers_process")

        return {"data": []}


# ━━━ Cattle Global 老端点已删除（2026-07-10）━━━
# 原 /api/v1/crawler/cattle_global/* 路由（start/stop/status/logs/clear/ws）
# 已全部移除。前端 [crawler-manage.ts] 已迁移至 DDD 端点
# /api/v1/cattle-global/*（含新补的 GET/DELETE /logs/{source_name}）。
# 详见 cattle-global-端到端审计报告.md P0-1 处置记录。
