"""LLM 消耗统计 + Prompt 模板 + 日志 + 模型价格 路由"""

import logging
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.src.apps import ROUTER_PREFIX
from backend.src.db.engine import get_db
from backend.src.db.models.llm_provider import LLMProvider
from backend.src.db.models.llm_usage_log import LLMUsageLog
from backend.src.db.models.prompt_template import PromptTemplate
from backend.src.shared.common import DECRYPT_FAILED_MSG as _DECRYPT_FAILED_MSG
from backend.src.shared.common import decrypt_api_key
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ._shared import _api_url
from .model_prices import DEFAULT_PRICE, MODEL_PRICES, estimate_cost
from .schemas import PromptCreate, PromptUpdate

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/llm", tags=["LLM Providers"], dependencies=[Depends(get_current_user)])


# ── 消耗统计 ────────────────────────────────────────


@router.get("/usage/summary", summary="今日消耗概览")
async def usage_summary(db: Session = Depends(get_db)):
    """返回今日请求数、Token 消耗、平均耗时、预估费用"""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    result = db.execute(
        select(
            func.count().label("requests"),
            func.coalesce(func.sum(LLMUsageLog.prompt_tokens), 0).label("prompt_tokens"),
            func.coalesce(func.sum(LLMUsageLog.completion_tokens), 0).label("completion_tokens"),
            func.coalesce(func.avg(LLMUsageLog.latency_ms), 0).label("avg_latency"),
        ).where(
            LLMUsageLog.created_at >= today,
            LLMUsageLog.status == "success",
        )
    ).one()

    cost_rows = db.execute(
        select(
            LLMUsageLog.model,
            func.coalesce(func.sum(LLMUsageLog.prompt_tokens), 0).label("pt"),
            func.coalesce(func.sum(LLMUsageLog.completion_tokens), 0).label("ct"),
        )
        .where(LLMUsageLog.created_at >= today, LLMUsageLog.status == "success")
        .group_by(LLMUsageLog.model)
    ).all()

    total_cost = sum(estimate_cost(r.model, int(r.pt), int(r.ct)) for r in cost_rows)

    return {
        "requests": result.requests,
        "promptTokens": int(result.prompt_tokens),
        "completionTokens": int(result.completion_tokens),
        "avgLatency": round(float(result.avg_latency)),
        "estimatedCost": round(total_cost, 4),
    }


@router.get("/usage/by-provider", summary="按 Provider 统计（近 7 天）")
async def usage_by_provider(db: Session = Depends(get_db)):
    """返回各 Provider 近 7 天使用统计（含费用估算）"""
    since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")

    rows = db.execute(
        select(
            LLMUsageLog.provider_slug,
            LLMUsageLog.provider_name,
            func.count().label("requests"),
            func.coalesce(func.sum(LLMUsageLog.prompt_tokens), 0).label("prompt_tokens"),
            func.coalesce(func.sum(LLMUsageLog.completion_tokens), 0).label("completion_tokens"),
            func.coalesce(func.avg(LLMUsageLog.latency_ms), 0).label("avg_latency"),
            func.count().filter(LLMUsageLog.status == "error").label("errors"),
        )
        .where(LLMUsageLog.created_at >= since)
        .group_by(LLMUsageLog.provider_slug)
        .order_by(func.count().desc())
    ).all()

    providers = []
    for r in rows:
        cost_rows = db.execute(
            select(
                LLMUsageLog.model,
                func.coalesce(func.sum(LLMUsageLog.prompt_tokens), 0).label("pt"),
                func.coalesce(func.sum(LLMUsageLog.completion_tokens), 0).label("ct"),
            )
            .where(LLMUsageLog.created_at >= since, LLMUsageLog.provider_slug == r.provider_slug)
            .group_by(LLMUsageLog.model)
        ).all()
        cost = sum(estimate_cost(cr.model, int(cr.pt), int(cr.ct)) for cr in cost_rows)

        providers.append(
            {
                "slug": r.provider_slug,
                "name": r.provider_name,
                "requests": r.requests,
                "promptTokens": int(r.prompt_tokens),
                "completionTokens": int(r.completion_tokens),
                "avgLatency": round(float(r.avg_latency)),
                "errors": r.errors,
                "estimatedCost": round(cost, 4),
            }
        )

    return {"providers": providers}


# ── Prompt 模板 CRUD ─────────────────────────────────

_BUILTIN_PROMPTS = [
    {
        "name": "量化回测分析",
        "category": "量化",
        "content": "你是量化交易策略专家。请基于提供的回测数据/代码，分析策略的夏普比率、最大回撤、胜率等指标，并给出优化建议。回答应包含具体的代码示例。",
        "sort_order": 1,
    },
    {
        "name": "Python 代码审查",
        "category": "代码",
        "content": "你是资深 Python 后端工程师。请审查以下代码的质量：关注类型安全、异常处理、性能瓶颈、SQL注入风险。用中文回复，按严重度排序，每条附修复建议。",
        "sort_order": 2,
    },
    {
        "name": "数据分析助手",
        "category": "通用",
        "content": "你是数据分析专家。请用 pandas/numpy 思维分析用户提供的数据问题，提供代码示例和解释。优先使用项目中已有的数据源和工具函数。",
        "sort_order": 3,
    },
    {
        "name": "API 设计顾问",
        "category": "代码",
        "content": "你是 RESTful API 设计专家。请审查API端点设计：关注 RESTful 规范、错误码一致性、分页标准化、版本管理。给出具体改造建议。",
        "sort_order": 4,
    },
    {
        "name": "因子研究助手",
        "category": "量化",
        "content": "你是量化因子研究专家。请协助分析因子IC值、分层回测结果、因子正交化效果。优先引用项目中的 Alpha101/Alpha191 因子库和 factor_engine 模块。",
        "sort_order": 5,
    },
    {
        "name": "SQL 优化顾问",
        "category": "代码",
        "content": "你是数据库优化专家。请审查SQL查询：关注索引使用、N+1问题、JOIN优化、子查询改写。针对SQLite和PostgreSQL给出不同的优化方案。",
        "sort_order": 6,
    },
]


def _seed_builtin_prompts(db: Session) -> None:
    """首次启动时注入内置 Prompt 模板"""
    existing = db.execute(select(PromptTemplate).where(PromptTemplate.is_builtin == 1)).scalars().first()
    if existing:
        return
    now = datetime.now(timezone.utc).isoformat()
    for p in _BUILTIN_PROMPTS:
        db.add(
            PromptTemplate(
                name=p["name"],
                category=p["category"],
                content=p["content"],
                is_builtin=1,
                sort_order=p["sort_order"],
                created_at=now,
                updated_at=now,
            )
        )
    db.commit()
    logger.info(f"[LLM] 已注入 {len(_BUILTIN_PROMPTS)} 个内置 Prompt 模板")


@router.get("/prompts", summary="获取所有 Prompt 模板")
async def list_prompts(db: Session = Depends(get_db)):
    _seed_builtin_prompts(db)
    rows = db.execute(select(PromptTemplate).order_by(PromptTemplate.sort_order)).scalars().all()
    return {
        "templates": [
            {
                "id": r.id,
                "name": r.name,
                "category": r.category,
                "content": r.content,
                "isBuiltin": bool(r.is_builtin),
                "sortOrder": r.sort_order,
                "createdAt": r.created_at,
                "updatedAt": r.updated_at,
            }
            for r in rows
        ]
    }


@router.post("/prompts", status_code=201, summary="创建 Prompt 模板")
@require_perm_async("llm_settings:api:add")
async def create_prompt(req: PromptCreate, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc).isoformat()
    p = PromptTemplate(
        name=req.name,
        category=req.category,
        content=req.content,
        sort_order=9999,
        created_at=now,
        updated_at=now,
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return {
        "id": p.id,
        "name": p.name,
        "category": p.category,
        "content": p.content,
        "isBuiltin": False,
        "sortOrder": p.sort_order,
        "createdAt": p.created_at,
    }


@router.put("/prompts/{prompt_id}", summary="更新 Prompt 模板")
@require_perm_async("llm_settings:api:edit")
async def update_prompt(prompt_id: int, req: PromptUpdate, db: Session = Depends(get_db)):
    p = db.get(PromptTemplate, prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail="模板不存在")
    if p.is_builtin:
        raise HTTPException(status_code=403, detail="内置模板不可修改")
    if req.name:
        p.name = req.name
    if req.category:
        p.category = req.category
    if req.content:
        p.content = req.content
    p.updated_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    return {
        "id": p.id,
        "name": p.name,
        "category": p.category,
        "content": p.content,
        "isBuiltin": bool(p.is_builtin),
        "sortOrder": p.sort_order,
        "createdAt": p.created_at,
        "updatedAt": p.updated_at,
    }


@router.delete("/prompts/{prompt_id}", summary="删除 Prompt 模板")
@require_perm_async("llm_settings:api:delete")
async def delete_prompt(prompt_id: int, db: Session = Depends(get_db)):
    p = db.get(PromptTemplate, prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail="模板不存在")
    if p.is_builtin:
        raise HTTPException(status_code=403, detail="内置模板不可删除")
    db.delete(p)
    db.commit()
    return {"status": "deleted", "id": prompt_id}


# ── 请求日志明细 ────────────────────────────────────


@router.get("/usage/logs", summary="请求日志明细（最近 200 条）")
async def usage_logs(
    db: Session = Depends(get_db),
    page: int = 1,
    page_size: int = 20,
    provider: str = "",
    model: str = "",
):
    q = select(LLMUsageLog).order_by(LLMUsageLog.id.desc())
    if provider:
        q = q.where(LLMUsageLog.provider_slug == provider)
    if model:
        q = q.where(LLMUsageLog.model == model)

    total = db.execute(select(func.count()).select_from(q.subquery())).scalar() or 0
    offset = (page - 1) * page_size
    rows = db.execute(q.offset(offset).limit(page_size)).scalars().all()

    return {
        "total": total,
        "page": page,
        "pageSize": page_size,
        "logs": [
            {
                "id": r.id,
                "providerName": r.provider_name,
                "providerSlug": r.provider_slug,
                "model": r.model,
                "requestType": r.request_type,
                "promptTokens": r.prompt_tokens,
                "completionTokens": r.completion_tokens,
                "latencyMs": r.latency_ms,
                "status": r.status,
                "errorMsg": r.error_msg,
                "estimatedCost": estimate_cost(r.model, r.prompt_tokens, r.completion_tokens),
                "createdAt": r.created_at,
            }
            for r in rows
        ],
    }


# ── 按模型统计（近 7 天） ───────────────────────────


@router.get("/usage/by-model", summary="按模型统计（近 7 天）")
async def usage_by_model(db: Session = Depends(get_db)):
    since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")

    rows = db.execute(
        select(
            LLMUsageLog.provider_name,
            LLMUsageLog.provider_slug,
            LLMUsageLog.model,
            func.count().label("requests"),
            func.coalesce(func.sum(LLMUsageLog.prompt_tokens), 0).label("prompt_tokens"),
            func.coalesce(func.sum(LLMUsageLog.completion_tokens), 0).label("completion_tokens"),
            func.coalesce(func.avg(LLMUsageLog.latency_ms), 0).label("avg_latency"),
            func.count().filter(LLMUsageLog.status == "error").label("errors"),
        )
        .where(LLMUsageLog.created_at >= since)
        .group_by(LLMUsageLog.provider_slug, LLMUsageLog.model)
        .order_by(func.count().desc())
    ).all()

    return {
        "models": [
            {
                "providerName": r.provider_name,
                "providerSlug": r.provider_slug,
                "model": r.model,
                "requests": r.requests,
                "promptTokens": int(r.prompt_tokens),
                "completionTokens": int(r.completion_tokens),
                "avgLatency": round(float(r.avg_latency)),
                "errors": r.errors,
                "estimatedCost": estimate_cost(r.model, int(r.prompt_tokens), int(r.completion_tokens)),
            }
            for r in rows
        ]
    }


# ── 模型价格信息 ──────────────────────────────────


@router.get("/model-prices", summary="获取模型价格配置")
async def list_model_prices():
    return {"prices": MODEL_PRICES, "defaultPrice": DEFAULT_PRICE}


# ── 统一模型列表（给 Art Bot 用）───────────────────


@router.get("/all-models", summary="所有 Provider 的可用模型")
async def list_all_unified_models(db: Session = Depends(get_db)):
    """返回所有启用 Provider 的模型列表，供 Art Bot 模型选择器使用"""
    providers = (
        db.execute(select(LLMProvider).where(LLMProvider.is_enabled == 1).order_by(LLMProvider.sort_order))
        .scalars()
        .all()
    )

    all_models: list[dict] = []

    for p in providers:
        models: list[str] = []
        api_key = decrypt_api_key(p.api_key_encrypted or "")
        if api_key == _DECRYPT_FAILED_MSG:
            logger.warning(f"Provider '{p.name}' API Key 解密失败，all-models 跳过")
            api_key = ""

        if p.provider_type == "ollama":
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(f"{p.base_url}/api/tags")
                    resp.raise_for_status()
                    models = [m["name"] for m in resp.json().get("models", [])]
            except Exception:
                pass
        elif p.provider_type in ("openai_compat", "anthropic"):
            if not api_key:
                continue
            base = p.base_url.rstrip("/")
            headers = {"Authorization": f"Bearer {api_key}"}
            if p.provider_type == "anthropic":
                headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(_api_url(base, "models"), headers=headers)
                    if resp.status_code == 200:
                        models = [m["id"] for m in resp.json().get("data", [])]
            except Exception:
                pass

        if models:
            all_models.append(
                {
                    "providerName": p.name,
                    "providerSlug": p.slug,
                    "providerType": p.provider_type,
                    "models": models,
                    "defaultModel": p.default_model or (models[0] if models else ""),
                }
            )

    flat = []
    for entry in all_models:
        for m in entry["models"]:
            flat.append(
                {
                    "name": m,
                    "providerSlug": entry["providerSlug"],
                    "providerName": entry["providerName"],
                    "providerType": entry["providerType"],
                    "label": f"{entry['providerName']} — {m}",
                }
            )

    return {"providers": all_models, "models": flat}
