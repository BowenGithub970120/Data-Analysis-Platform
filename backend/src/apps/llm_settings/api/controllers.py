"""大模型 Provider 配置 API 控制器"""

import json as _json
import logging
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.core.permissions import require_perm_async
from backend.db.engine import SessionLocal, get_db
from backend.db.models.llm_provider import LLMProvider
from backend.db.models.llm_usage_log import LLMUsageLog
from backend.src.shared.common import DECRYPT_FAILED_MSG as _DECRYPT_FAILED_MSG
from backend.src.shared.common import decrypt_api_key, encrypt_api_key

from .model_prices import DEFAULT_PRICE, MODEL_PRICES, estimate_cost
from .schemas import (
    BUILTIN_PROVIDER_TYPES,
    LLMProviderCreate,
    LLMProviderListResponse,
    LLMProviderResponse,
    LLMProviderUpdate,
    PromptCreate,
    PromptUpdate,
    TestConnectionRequest,
    TestConnectionResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/llm", tags=["LLM Providers"])

_SENTINEL_KEEP = "__KEEP__"


# ── URL 智能拼接（兼容非标准版本路径） ──────────────

import re as _re


def _api_url(base: str, path: str) -> str:
    """智能拼接 API URL。如果 base 已含 /v1 /v2 /v3 /v1beta /api/v3 等版本路径，直接加 path；否则补 /v1。"""
    base = base.rstrip("/")
    if _re.search(r"/(?:api/)?v\d+[a-z]*/?(?:$|/)", base):
        return f"{base}/{path.lstrip('/')}"
    return f"{base}/v1/{path.lstrip('/')}"


# ── 工具函数 ──────────────────────────────────────────


def _mask_key(plain: str) -> str:
    """脱敏 API Key: sk-****abcd"""
    if not plain:
        return ""
    if len(plain) <= 8:
        return "****"
    return plain[:4] + "****" + plain[-4:]


def _orm_to_response(p: LLMProvider, decrypted_key: str = "", key_needs_reset: bool = False) -> LLMProviderResponse:
    """ORM → Response DTO"""
    return LLMProviderResponse(
        id=p.id,
        name=p.name,
        slug=p.slug,
        provider_type=p.provider_type,
        base_url=p.base_url,
        apiKeyMasked=_mask_key(decrypted_key) if decrypted_key else "",
        apiKeyNeedsReset=key_needs_reset,
        defaultModel=p.default_model or "",
        extraHeaders=p.extra_headers or "{}",
        isEnabled=bool(p.is_enabled),
        sortOrder=p.sort_order or 0,
        createdAt=p.created_at,
        updatedAt=p.updated_at,
    )


# ── Provider Types ────────────────────────────────────


@router.get("/provider-types", summary="获取可用的 Provider 协议类型")
async def list_provider_types():
    """返回内置 Provider 类型定义（ollama / openai_compat / anthropic）"""
    return {"types": [t.model_dump(by_alias=True) for t in BUILTIN_PROVIDER_TYPES]}


# ── CRUD ──────────────────────────────────────────────


@router.get("/providers", response_model=LLMProviderListResponse, summary="获取所有 Provider")
async def list_providers(db: Session = Depends(get_db)):
    """返回所有已配置的 Provider（API Key 脱敏）"""
    result = db.execute(select(LLMProvider).order_by(LLMProvider.sort_order))
    providers = result.scalars().all()

    items = []
    for p in providers:
        dek = decrypt_api_key(p.api_key_encrypted or "") if p.api_key_encrypted else ""
        # 解密失败 → 标记需要重新输入 Key
        needs_reset = False
        if dek == _DECRYPT_FAILED_MSG:
            dek = ""
            needs_reset = True
            logger.warning(f"Provider '{p.name}' API Key 解密失败，需重新配置")
        items.append(_orm_to_response(p, dek, key_needs_reset=needs_reset))

    return LLMProviderListResponse(providers=items)


@router.post("/providers", response_model=LLMProviderResponse, status_code=201, summary="创建 Provider")
@require_perm_async("llm_settings:api:add")
async def create_provider(req: LLMProviderCreate, db: Session = Depends(get_db)):
    """新增 Provider 配置"""
    # slug 唯一性检查
    existing = db.execute(select(LLMProvider).where(LLMProvider.slug == req.slug))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"Provider slug '{req.slug}' 已存在")

    now = datetime.now(timezone.utc).isoformat()
    encrypted = encrypt_api_key(req.api_key) if req.api_key else ""

    p = LLMProvider(
        id=str(uuid.uuid4()),
        name=req.name,
        slug=req.slug,
        provider_type=req.provider_type,
        base_url=req.base_url,
        api_key_encrypted=encrypted,
        default_model=req.default_model,
        extra_headers=req.extra_headers,
        is_enabled=1 if req.is_enabled else 0,
        sort_order=req.sort_order,
        created_at=now,
        updated_at=now,
    )
    db.add(p)
    db.commit()
    db.refresh(p)

    return _orm_to_response(p, req.api_key)


@router.put("/providers/{provider_id}", response_model=LLMProviderResponse, summary="更新 Provider")
@require_perm_async("llm_settings:api:edit")
async def update_provider(provider_id: str, req: LLMProviderUpdate, db: Session = Depends(get_db)):
    """全量更新 Provider 配置。api_key 传 '' 表示清空，传 '__KEEP__' 保持原值。"""
    result = db.execute(select(LLMProvider).where(LLMProvider.id == provider_id))
    p = result.scalar_one_or_none()
    if not p:
        raise HTTPException(status_code=404, detail="Provider 不存在")

    # slug 改名前检查唯一性
    if req.slug != p.slug:
        dup = db.execute(select(LLMProvider).where(LLMProvider.slug == req.slug))
        if dup.scalar_one_or_none():
            raise HTTPException(status_code=409, detail=f"Provider slug '{req.slug}' 已存在")

    p.name = req.name
    p.slug = req.slug
    p.provider_type = req.provider_type
    p.base_url = req.base_url
    p.default_model = req.default_model
    p.extra_headers = req.extra_headers
    p.is_enabled = 1 if req.is_enabled else 0
    p.sort_order = req.sort_order
    p.updated_at = datetime.now(timezone.utc).isoformat()

    # API Key 处理
    plain_key = ""
    if req.api_key == _SENTINEL_KEEP:
        plain_key = decrypt_api_key(p.api_key_encrypted or "")
        if plain_key == _DECRYPT_FAILED_MSG:
            plain_key = ""
            logger.warning(f"Provider '{p.name}' KEEP 解密失败，原 Key 已不可恢复，需重新输入")
    elif req.api_key:
        p.api_key_encrypted = encrypt_api_key(req.api_key)
        plain_key = req.api_key
    elif req.api_key == "":
        p.api_key_encrypted = ""
        plain_key = ""

    db.commit()
    db.refresh(p)

    return _orm_to_response(p, plain_key)


@router.delete("/providers/{provider_id}", summary="删除 Provider")
@require_perm_async("llm_settings:api:delete")
async def delete_provider(provider_id: str, db: Session = Depends(get_db)):
    """删除指定 Provider"""
    result = db.execute(select(LLMProvider).where(LLMProvider.id == provider_id))
    p = result.scalar_one_or_none()
    if not p:
        raise HTTPException(status_code=404, detail="Provider 不存在")
    db.delete(p)
    db.commit()

    return {"status": "deleted", "id": provider_id}


# ── 测试连接 ─────────────────────────────────────────


@router.post("/providers/test", response_model=TestConnectionResponse, summary="测试 Provider 连接")
@require_perm_async("llm_settings:api:test")
async def test_connection(req: TestConnectionRequest, db: Session = Depends(get_db)):
    """发送 /models 请求测试 Provider 连通性，并返回可用模型列表。
    当 apiKey 为空且 providerId 有值时，从 DB 解密该 provider 的 Key 作为 fallback。"""
    models: list[str] = []

    # ── API Key fallback：前端刷新后 apiKey 为空，从 DB 解密 ──
    api_key = req.api_key
    if not api_key and req.provider_id:
        result = db.execute(select(LLMProvider).where(LLMProvider.id == req.provider_id))
        p = result.scalar_one_or_none()
        if p and p.api_key_encrypted:
            dek = decrypt_api_key(p.api_key_encrypted)
            if dek and dek != _DECRYPT_FAILED_MSG:
                api_key = dek

    if req.provider_type == "ollama":
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(f"{req.base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
                models = [m["name"] for m in data.get("models", [])]
            return TestConnectionResponse(success=True, message="连接成功", models=models)
        except Exception as e:
            return TestConnectionResponse(success=False, message=f"连接失败: {e}")

    base_url = req.base_url.rstrip("/")

    if req.provider_type == "openai_compat":
        endpoint = _api_url(base_url, "models")
        headers = {"Authorization": f"Bearer {api_key}"}
    elif req.provider_type == "anthropic":
        endpoint = _api_url(base_url, "models")
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
    else:
        return TestConnectionResponse(success=False, message=f"不支持的协议类型: {req.provider_type}")

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(endpoint, headers=headers)
            if resp.status_code == 404:
                return TestConnectionResponse(
                    success=False,
                    message=f"连接失败: HTTP 404，请求地址 {endpoint}（可能 Base URL 或模型路径不正确）",
                )
            resp.raise_for_status()
            data = resp.json()

        if req.provider_type in ("openai_compat", "anthropic"):
            models = [m["id"] for m in data.get("data", [])]

        return TestConnectionResponse(
            success=True,
            message=f"连接成功，检测到 {len(models)} 个模型",
            models=models[:50],
        )
    except Exception as e:
        logger.warning(f"测试连接失败 (type={req.provider_type}, url={endpoint}): {e}")
        return TestConnectionResponse(success=False, message=f"连接失败: {e}")


# ── 查看真实 API Key（需确认） ────────────────────────


@router.get("/providers/{provider_id}/key", summary="获取 Provider 真实 API Key（需确认）")
async def get_provider_key(provider_id: str, confirm: bool = False, db: Session = Depends(get_db)):
    """获取解密后的 API Key。前端须先展示脱敏值 + confirm 确认后才返回明文。"""
    if not confirm:
        raise HTTPException(status_code=400, detail="需要 confirm=true 确认查看真实 Key")

    result = db.execute(select(LLMProvider).where(LLMProvider.id == provider_id))
    p = result.scalar_one_or_none()
    if not p:
        raise HTTPException(status_code=404, detail="Provider 不存在")

    plain = decrypt_api_key(p.api_key_encrypted or "")
    if plain == _DECRYPT_FAILED_MSG:
        raise HTTPException(status_code=400, detail="API Key 解密失败（加密密钥已更换），请重新输入 API Key")
    return {"plain_key": plain, "provider_id": provider_id}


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

    # 按模型分组计算费用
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


from backend.db.models.prompt_template import PromptTemplate

# 内置模板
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
        name=req.name, category=req.category, content=req.content, sort_order=9999, created_at=now, updated_at=now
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
        # 解密失败 → 跳过该 Provider（需重新配置 Key）
        if api_key == _DECRYPT_FAILED_MSG:
            logger.warning(f"Provider '{p.name}' API Key 解密失败，all-models 跳过")
            api_key = ""

        if p.provider_type == "ollama":
            # Ollama 本地
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(f"{p.base_url}/api/tags")
                    resp.raise_for_status()
                    models = [m["name"] for m in resp.json().get("models", [])]
            except Exception as e:
                logger.exception("Unexpected error in controllers")

                pass
        elif p.provider_type in ("openai_compat", "anthropic"):
            # OpenAI 兼容 / Anthropic — 跳过未配置 Key 的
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
            except Exception as e:
                logger.exception("Unexpected error in controllers")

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

    # 合并为扁平列表（模型选择器用）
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


# ── 统一聊天路由（给 Art Bot 用） ──────────────────

_OLLAMA_BASE = "http://127.0.0.1:11434"


class UnifiedChatRequest(BaseModel):
    messages: list[dict]
    stream: bool = True
    temperature: float = 0.7
    max_tokens: int = 4096
    think: bool | None = None
    enable_search: bool = False
    enable_rag: bool = False
    provider_slug: str = ""
    model: str = ""


@router.post("/chat/stream", summary="统一流式聊天（自动路由到对应 Provider）")
@require_perm_async("llm_settings:api:unified")
async def unified_chat_stream(req: UnifiedChatRequest):
    """根据 provider_slug 查 DB 配置，自动路由到 Ollama/OpenAI/Anthropic"""

    # 查 Provider
    db = SessionLocal()
    try:
        p = db.execute(
            select(LLMProvider).where(LLMProvider.slug == req.provider_slug, LLMProvider.is_enabled == 1)
        ).scalar_one_or_none()
    finally:
        db.close()

    if not p:

        async def _err():
            yield f"data: {_json.dumps({'error': f'Provider {req.provider_slug} 不存在或未启用'})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(_err(), media_type="text/event-stream")

    api_key = decrypt_api_key(p.api_key_encrypted or "")
    # 解密失败 → 返回错误提示
    if api_key == _DECRYPT_FAILED_MSG:
        api_key = ""
        logger.warning(f"Provider '{p.name}' chat/stream API Key 解密失败")
    base = p.base_url.rstrip("/")

    if p.provider_type != "ollama" and not api_key:

        async def _err():
            yield f"data: {_json.dumps({'error': '该 Provider 未配置 API Key（可能加密密钥已更换，需重新输入）'})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(_err(), media_type="text/event-stream")

    if p.provider_type == "ollama":
        return await _ollama_stream(base, req, api_key)
    elif p.provider_type == "openai_compat":
        return await _openai_compat_stream(base, req, api_key, p.extra_headers)
    else:

        async def _err():
            yield f"data: {_json.dumps({'error': f'不支持的协议类型: {p.provider_type}'})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(_err(), media_type="text/event-stream")


async def _ollama_stream(base: str, req: UnifiedChatRequest, _api_key: str):
    """直接调 Ollama"""
    payload = {
        "model": req.model,
        "messages": req.messages,
        "stream": True,
        "keep_alive": "0m",
        "options": {"temperature": req.temperature, "num_predict": req.max_tokens},
    }
    if req.think is not None:
        payload["think"] = req.think

    async def _generate():
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, read=120.0)) as client:
                async with client.stream("POST", f"{base}/api/chat", json=payload) as resp:
                    if resp.status_code != 200:
                        yield f"data: {_json.dumps({'error': f'Ollama 返回 {resp.status_code}'})}\n\n"
                        yield "data: [DONE]\n\n"
                        return
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            chunk = _json.loads(line)
                        except _json.JSONDecodeError:
                            continue
                        if chunk.get("done"):
                            yield "data: [DONE]\n\n"
                            break
                        msg = chunk.get("message", {})
                        thinking = msg.get("thinking", "")
                        if thinking:
                            yield f"data: {_json.dumps({'content': thinking, 'thinking': True})}\n\n"
                        content = msg.get("content", "")
                        if content:
                            yield f"data: {_json.dumps({'content': content})}\n\n"
        except Exception as e:
            yield f"data: {_json.dumps({'error': str(e)})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(_generate(), media_type="text/event-stream")


async def _openai_compat_stream(base: str, req: UnifiedChatRequest, api_key: str, extra_headers_str: str = ""):
    """OpenAI 兼容流式"""
    if not api_key:

        async def _err():
            yield f"data: {_json.dumps({'error': 'API Key 未配置，请在大模型API设置中填写'})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(_err(), media_type="text/event-stream")

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if extra_headers_str:
        try:
            headers.update(_json.loads(extra_headers_str))
        except Exception as e:
            logger.exception("Unexpected error in controllers")

            pass

    payload = {
        "model": req.model,
        "messages": req.messages,
        "stream": True,
        "temperature": req.temperature,
        "max_tokens": req.max_tokens,
    }

    endpoint_url = _api_url(base, "chat/completions")

    async def _generate():
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, read=120.0)) as client:
                async with client.stream("POST", endpoint_url, json=payload, headers=headers) as resp:
                    if resp.status_code != 200:
                        detail = (
                            f"API 返回 {resp.status_code}，请求地址: {endpoint_url}，model='{req.model}'，base='{base}'"
                        )
                        if resp.status_code == 404:
                            detail += "（可能 Base URL 或模型路径不正确；火山引擎 Ark 需使用 Endpoint ID 而非模型名）"
                        yield f"data: {_json.dumps({'error': detail})}\n\n"
                        yield "data: [DONE]\n\n"
                        return
                    async for line in resp.aiter_lines():
                        if not line.strip() or not line.startswith("data: "):
                            continue
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            yield "data: [DONE]\n\n"
                            break
                        try:
                            chunk = _json.loads(data_str)
                        except _json.JSONDecodeError:
                            continue
                        delta = chunk.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        reasoning = delta.get("reasoning_content", "") or delta.get("thinking", "")
                        if reasoning:
                            yield f"data: {_json.dumps({'content': reasoning, 'thinking': True})}\n\n"
                        if content:
                            yield f"data: {_json.dumps({'content': content})}\n\n"
        except Exception as e:
            yield f"data: {_json.dumps({'error': str(e)})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(_generate(), media_type="text/event-stream")


@router.post("/chat", summary="统一非流式聊天")
@require_perm_async("llm_settings:api:unified")
async def unified_chat(req: UnifiedChatRequest):
    """非流式统一路由"""
    db = SessionLocal()
    try:
        p = db.execute(
            select(LLMProvider).where(LLMProvider.slug == req.provider_slug, LLMProvider.is_enabled == 1)
        ).scalar_one_or_none()
    finally:
        db.close()

    if not p:
        raise HTTPException(status_code=400, detail=f"Provider {req.provider_slug} 不存在或未启用")

    api_key = decrypt_api_key(p.api_key_encrypted or "")
    # 解密失败 → 返回错误提示
    if api_key == _DECRYPT_FAILED_MSG:
        api_key = ""
        logger.warning(f"Provider '{p.name}' chat API Key 解密失败")
    base = p.base_url.rstrip("/")

    if p.provider_type != "ollama" and not api_key:
        raise HTTPException(status_code=400, detail="该 Provider 未配置 API Key（可能加密密钥已更换，需重新输入）")

    if p.provider_type == "ollama":
        payload = {
            "model": req.model,
            "messages": req.messages,
            "stream": False,
            "keep_alive": "0m",
            "options": {"temperature": req.temperature, "num_predict": req.max_tokens},
        }
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, read=120.0)) as client:
            resp = await client.post(f"{base}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
        content = data.get("message", {}).get("content", "") or data.get("message", {}).get("thinking", "")
        return {
            "content": content,
            "model": req.model,
            "promptTokens": data.get("prompt_eval_count", 0),
            "completionTokens": data.get("eval_count", 0),
        }

    # OpenAI 兼容
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": req.model,
        "messages": req.messages,
        "stream": False,
        "temperature": req.temperature,
        "max_tokens": req.max_tokens,
    }
    endpoint_url = _api_url(base, "chat/completions")
    async with httpx.AsyncClient(timeout=httpx.Timeout(15.0, read=120.0)) as client:
        resp = await client.post(endpoint_url, json=payload, headers=headers)
        if resp.status_code == 404:
            raise HTTPException(
                status_code=502,
                detail=(
                    f"上游 API 返回 404，请求地址: {endpoint_url}，model='{req.model}'，base='{base}'"
                    "（可能 Base URL 或模型路径不正确；火山引擎 Ark 需使用 Endpoint ID 而非模型名）"
                ),
            )
        resp.raise_for_status()
        data = resp.json()
    content = data["choices"][0]["message"]["content"]
    usage = data.get("usage", {})
    return {
        "content": content,
        "model": req.model,
        "promptTokens": usage.get("prompt_tokens", 0),
        "completionTokens": usage.get("completion_tokens", 0),
    }
