"""
微信公众号相关路由
从 Flask routes/wechat.py 迁移至 FastAPI
"""

# legacy: permanent — 永久保留，不迁移 DDD（ADR-005/028）

import base64
import logging

from fastapi import APIRouter, Depends, Request

from backend.src.apps.trading.infrastructure.exchange_service import ExchangeService
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.responses import bad_request, success

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/wechat", tags=["beef-wechat"])

_exchange_svc = ExchangeService()


def _encrypt_value(plaintext: str) -> str:
    """Encrypt a string value and return base64-encoded ciphertext."""
    return base64.b64encode(_exchange_svc.encrypt_value(plaintext)).decode("utf-8")


def _decrypt_value(ciphertext_b64: str) -> str:
    """Decrypt a base64-encoded ciphertext. Falls back to plaintext if decryption fails (backward compat)."""
    if not ciphertext_b64:
        return ""
    try:
        return _exchange_svc.decrypt_value(base64.b64decode(ciphertext_b64))
    except Exception as _exc:
        logger.exception("Suppressed error in wechat")
        return ciphertext_b64


@router.get("/config")
def get_wechat_config(user: dict = Depends(get_current_user)):
    """获取微信公众平台 Cookie/Token 配置（Cookie 内容脱敏返回）"""
    from backend.src.apps.beef_crawler.db_modules.wechat_db import get_wechat_config as _get_config

    config = _get_config()
    raw_cookie = config.get("cookie", "")
    cookie_preview = ""
    if raw_cookie:
        cookie_preview = raw_cookie[:50] + ("..." if len(raw_cookie) > 50 else "")
    return success(
        data={
            "configured": config["configured"],
            "token": config.get("token", ""),
            "cookie_preview": cookie_preview,
            "updated_at": config.get("updated_at", ""),
            "note": config.get("note", ""),
        }
    )


@router.post("/config")
async def save_wechat_config(request: Request, user: dict = Depends(get_current_user)):
    """保存微信公众平台 Cookie/Token 配置（明文存储，爬虫需要直接使用）"""
    from backend.src.apps.beef_crawler.db_modules.wechat_db import save_wechat_config as _save_config

    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in wechat")
        body = {}
    cookie = body.get("cookie", "").strip()
    token = body.get("token", "").strip()
    if not cookie or not token:
        return bad_request("cookie 和 token 均不能为空")
    # 明文存储：爬虫子进程无法直接解密 Fernet 密文，需要原始值
    _save_config(cookie, token)
    return success(data={"saved": True, "msg": "微信配置已保存"})


@router.post("/test")
async def test_wechat_config(request: Request, user: dict = Depends(get_current_user)):
    """测试微信 Cookie/Token 是否有效"""
    from backend.src.apps.beef_crawler.db_modules.wechat_db import get_wechat_config as _get_config

    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in wechat")
        body = {}
    cookie = (body.get("cookie") or "").strip()
    token = (body.get("token") or "").strip()
    if not cookie or not token:
        config = _get_config()
        cookie = config.get("cookie", "")
        token = config.get("token", "")
    if not cookie or not token:
        return bad_request("Cookie 或 Token 未配置")

    import requests as req_lib

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Cookie": cookie,
        "Referer": "https://mp.weixin.qq.com/",
        "Accept": "application/json, */*",
    }
    url = "https://mp.weixin.qq.com/cgi-bin/searchbiz"
    params = {
        "action": "search_biz",
        "begin": "0",
        "count": "1",
        "query": "领鲜云冻品",
        "token": token,
        "lang": "zh_CN",
        "f": "json",
        "ajax": "1",
    }
    try:
        r = req_lib.get(url, params=params, headers=headers, timeout=15)
        data = r.json()
        ret = data.get("base_resp", {}).get("ret", -1)
        if ret == 0:
            return success(data={"valid": True, "msg": "Cookie 和 Token 有效！"})
        elif ret == 200003:
            return success(data={"valid": False, "msg": "Cookie 或 Token 已失效，请重新登录微信公众平台并更新"})
        else:
            return success(data={"valid": False, "msg": f"验证失败，返回码：{ret}"})
    except Exception as e:
        return bad_request(f"测试请求失败：{str(e)}")


@router.get("/accounts")
def get_wechat_accounts(user: dict = Depends(get_current_user)):
    """获取所有监控的公众号账号列表"""
    from backend.src.apps.beef_crawler.db_modules.wechat_db import get_wechat_accounts as _get_accounts

    return success(data=_get_accounts())


@router.post("/accounts")
async def add_wechat_account(request: Request, user: dict = Depends(get_current_user)):
    """新增监控公众号"""
    from backend.src.apps.beef_crawler.db_modules.wechat_db import add_wechat_account as _add_account

    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in wechat")
        body = {}
    name = body.get("name", "").strip()
    gh_id = body.get("gh_id", "").strip()
    if not name or not gh_id:
        return bad_request("name 和 gh_id 均不能为空")
    try:
        account = _add_account(name, gh_id)
        return success(data=account)
    except ValueError as e:
        return bad_request(str(e))


@router.delete("/accounts/{account_id}")
def delete_wechat_account(account_id: int, user: dict = Depends(get_current_user)):
    """删除监控公众号"""
    from backend.src.apps.beef_crawler.db_modules.wechat_db import delete_wechat_account as _delete_account

    deleted = _delete_account(account_id)
    if deleted:
        return success(data={"deleted": True})
    return bad_request("账号不存在")


@router.post("/accounts/{account_id}/toggle")
async def toggle_wechat_account(account_id: int, request: Request, user: dict = Depends(get_current_user)):
    """启用 / 禁用监控公众号"""
    from backend.src.apps.beef_crawler.db_modules.wechat_db import update_wechat_account_enabled as _toggle

    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in wechat")
        body = {}
    enabled = bool(body.get("enabled", True))
    updated = _toggle(account_id, enabled)
    if updated:
        return success(data={"enabled": enabled})
    return bad_request("账号不存在")
