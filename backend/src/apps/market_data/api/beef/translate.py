"""
翻译配置路由
从 system_router 迁出，独立为 /api/translate
"""

# legacy: permanent — 永久保留，不迁移 DDD（ADR-005/028）

import logging

from fastapi import APIRouter, Depends, Request

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.responses import bad_request, success

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/translate", tags=["beef-translate"], dependencies=[Depends(get_current_user)])


@router.get("/status")
def translate_status():
    """获取翻译引擎状态"""
    from backend.services.industry_news_facade import industry_translator as translator

    return success(data=translator.get_engine_status())


@router.get("/config")
def get_translate_config():
    """获取翻译配置（含密钥）"""
    from backend.src.apps.business_crawler.infrastructure.config import load_config

    cfg = load_config()
    trans = cfg.get("translation", {})
    return success(
        data={
            "engine": trans.get("engine", "baidu"),
            "baidu_app_id": trans.get("baidu_app_id", ""),
            "baidu_secret": trans.get("baidu_secret", ""),
            "tencent_secret_id": trans.get("tencent_secret_id", ""),
            "tencent_secret_key": trans.get("tencent_secret_key", ""),
        }
    )


@router.post("/config")
async def save_translate_config(request: Request):
    """保存翻译配置（写入 config.json，并热加载到翻译模块）"""
    import importlib

    from backend.src.apps.business_crawler.infrastructure.config import load_config, save_config

    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in translate")
        body = {}
    cfg = load_config()
    trans = cfg.setdefault("translation", {})
    trans["engine"] = str(body.get("engine", "baidu")).lower()
    trans["baidu_app_id"] = str(body.get("baidu_app_id", "")).strip()
    trans["baidu_secret"] = str(body.get("baidu_secret", "")).strip()
    trans["tencent_secret_id"] = str(body.get("tencent_secret_id", "")).strip()
    trans["tencent_secret_key"] = str(body.get("tencent_secret_key", "")).strip()

    if trans["engine"] not in ("baidu", "tencent"):
        return bad_request(message="engine 必须是 baidu 或 tencent")
    if trans["engine"] == "baidu" and (not trans["baidu_app_id"] or not trans["baidu_secret"]):
        return bad_request(message="选择百度翻译时必须填写 APP ID 和 Secret")
    if trans["engine"] == "tencent" and (not trans["tencent_secret_id"] or not trans["tencent_secret_key"]):
        return bad_request(message="选择腾讯翻译时必须填写 Secret ID 和 Secret Key")

    save_config(cfg)

    try:
        from backend.services.industry_news_facade import industry_config as _bc_cfg
        from backend.services.industry_news_facade import industry_translator as _bc_trans

        importlib.reload(_bc_cfg)
        importlib.reload(_bc_trans)
        logger.info("翻译配置热加载完成: config + translator 均已 reload")
    except Exception as _exc:
        logger.exception("翻译配置热加载失败")
        pass

    return success(data={"msg": "翻译配置已保存，即时生效", "engine": trans["engine"]})


@router.post("/test")
async def translate_test(request: Request):
    """测试翻译功能"""
    from backend.services.industry_news_facade import industry_translator as translator

    try:
        body = await request.json() or {}
    except Exception as _exc:
        logger.exception("Suppressed error in translate")
        body = {}
    text = body.get("text", "Beef cattle production in Kazakhstan")
    result = translator.translate_to_zh(text)
    status = translator.get_engine_status()
    return success(data={"original": text, "translated": result, "engine": status})
