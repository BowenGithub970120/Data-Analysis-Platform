"""
过滤规则配置路由
从 Flask routes/filter.py 迁移至 FastAPI
提供关键词组和爬虫过滤配置的 CRUD API
"""

# legacy: permanent — 永久保留，不迁移 DDD（ADR-005/028）

import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.responses import bad_request, success

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/filter", tags=["beef-filter"], dependencies=[Depends(get_current_user)])

# ── Pydantic Schemas ────────────────────────────────────────────────────────────


class AddGroupRequest(BaseModel):
    """新建关键词组请求"""

    name: str
    keywords: list[str]
    weight: int = 2
    is_exclude: bool = False
    description: str = ""


class PreviewFilterRequest(BaseModel):
    """过滤预览请求"""

    title: str
    spider_name: str = ""


class SaveAiConfigRequest(BaseModel):
    """保存 AI 配置请求"""

    enabled: bool = False
    engine: str = "gemini"
    GEMINI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    SILICONFLOW_API_KEY: str = ""


class TestAiClassifierRequest(BaseModel):
    """测试 AI 分类请求"""

    title: str


class EditGroupRequest(BaseModel):
    """更新关键词组请求"""

    name: str | None = None
    description: str | None = None
    keywords: list[str] | None = None
    weight: int | None = None
    is_exclude: bool | None = None
    enabled: bool | None = None


class EditSpiderConfigRequest(BaseModel):
    """更新爬虫过滤配置请求"""

    enabled: bool = True
    min_score: int = 1
    group_ids: list[int] = []


# ── 关键词组 ──────────────────────────────────────────────


@router.get("/groups")
def list_groups():
    """获取所有关键词组"""
    from backend.src.apps.beef_crawler.db_modules.filter_db import get_all_groups

    return success(data=get_all_groups())


@router.post("/groups")
def add_group(body: AddGroupRequest):
    """新建关键词组"""
    from backend.src.apps.beef_crawler.db_modules.filter_db import create_group

    if not body.name.strip():
        return bad_request(message="name 不能为空")
    try:
        group = create_group(
            body.name.strip(),
            body.description,
            body.keywords,
            body.weight,
            body.is_exclude,
        )
        return success(data=group)
    except Exception as e:
        if "UNIQUE" in str(e):
            return bad_request(message=f"关键词组名称已存在: {body.name}")
        return bad_request(message=str(e))


@router.get("/spiders")
def list_spider_configs():
    """获取所有爬虫的过滤配置（含关联的关键词组详情）"""
    from backend.src.apps.beef_crawler.db_modules.filter_db import get_all_groups, get_all_spider_configs

    configs = get_all_spider_configs()
    groups = {g["id"]: g for g in get_all_groups()}
    for cfg in configs:
        cfg["groups"] = [groups[gid] for gid in cfg["group_ids"] if gid in groups]
    return success(data={"configs": configs, "all_groups": list(groups.values())})


@router.post("/preview")
def preview_filter(body: PreviewFilterRequest):
    """测试标题在指定爬虫规则下的评分结果"""
    from backend.src.apps.beef_crawler.processors.content_filter import calc_relevance_for_spider, filter_article

    if not body.title.strip():
        return bad_request(message="title 不能为空")
    keep, reason = filter_article({"title": body.title.strip()}, spider_name=body.spider_name)
    score, details = calc_relevance_for_spider(body.title.strip(), body.spider_name or "__global__")
    return success(
        data={
            "title": body.title.strip(),
            "spider_name": body.spider_name,
            "keep": keep,
            "reason": reason,
            "score": score,
            "details": details,
        }
    )


# ── AI 分类配置 ────────────────────────────────────────────


@router.get("/ai/status")
def ai_classifier_status():
    """获取 AI 分类器的配置状态和各引擎是否已配置 Key"""
    from backend.src.apps.beef_crawler.ai_classifier import get_engine_status

    return success(data=get_engine_status())


@router.post("/ai/config")
def save_ai_config(body: SaveAiConfigRequest):
    """
    保存 AI 分类配置到 .env 文件。
    注意：修改后需重启服务才能从环境变量重新读取 Key。
    """
    import os
    from pathlib import Path

    env_path = Path(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))) / ".env"

    # 读取现有 .env 内容
    existing: dict = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                existing[k.strip()] = v.strip()

    # 更新 AI 相关字段
    update_map = {
        "AI_CLASSIFIER_ENABLED": str(body.enabled).lower(),
        "AI_CLASSIFIER_ENGINE": body.engine,
    }
    for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "SILICONFLOW_API_KEY"):
        val = getattr(body, key, "").strip()
        if val:
            update_map[key] = val

    existing.update(update_map)

    # 写回 .env
    lines = [f"{k}={v}" for k, v in existing.items()]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 同步更新当前进程的 os.environ 和 config（无需重启）
    for k, v in update_map.items():
        os.environ[k] = v
    try:
        import importlib

        import backend.src.apps.beef_crawler.config as cfg_mod

        importlib.reload(cfg_mod)
    except Exception as _exc:
        logger.exception("Suppressed error in filter")
        pass

    from backend.src.apps.beef_crawler.ai_classifier import get_engine_status

    return success(data={"saved": True, **get_engine_status()})


@router.post("/ai/test")
def test_ai_classifier(body: TestAiClassifierRequest):
    """用一个标题实测 AI 分类效果（不受 enabled 开关限制）"""
    from backend.src.apps.beef_crawler.ai_classifier import classify_title, get_engine_status

    if not body.title.strip():
        return bad_request(message="title 不能为空")

    status = get_engine_status()
    if not status.get("any_configured"):
        return bad_request(message="未配置 API Key，请先保存任一引擎的 Key")

    result = classify_title(body.title.strip())
    return success(data=result)


@router.put("/groups/{group_id}")
def edit_group(group_id: int, body: EditGroupRequest):
    """更新关键词组"""
    from backend.src.apps.beef_crawler.db_modules.filter_db import update_group

    kwargs = body.model_dump(exclude_unset=True)
    result = update_group(group_id, **kwargs)
    if result is None:
        return bad_request(message="关键词组不存在")
    return success(data=result)


@router.delete("/groups/{group_id}")
def remove_group(group_id: int):
    """删除关键词组"""
    from backend.src.apps.beef_crawler.db_modules.filter_db import delete_group

    ok = delete_group(group_id)
    if not ok:
        return bad_request(message="关键词组不存在")
    return success(data={"deleted": True})


# ── 爬虫过滤配置 ──────────────────────────────────────────


@router.put("/spiders/{spider_name}")
def edit_spider_config(spider_name: str, body: EditSpiderConfigRequest):
    """更新爬虫的过滤配置"""
    from backend.src.apps.beef_crawler.db_modules.filter_db import update_spider_config

    result = update_spider_config(spider_name, body.enabled, body.min_score, body.group_ids)
    if result is None:
        return bad_request(message="爬虫配置不存在")
    return success(data=result)


# ── 规则预览（测试用）────────────────────────────────────
