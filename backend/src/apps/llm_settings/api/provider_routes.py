"""LLM Provider 管理路由（CRUD + 测试连接 + Key 查看）"""

import logging
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.src.apps import ROUTER_PREFIX
from backend.src.db.engine import get_db
from backend.src.db.models.llm_provider import LLMProvider
from backend.src.shared.common import DECRYPT_FAILED_MSG as _DECRYPT_FAILED_MSG
from backend.src.shared.common import decrypt_api_key, encrypt_api_key
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ._shared import _SENTINEL_KEEP, _api_url, _mask_key
from .schemas import (
    BUILTIN_PROVIDER_TYPES,
    LLMProviderCreate,
    LLMProviderListResponse,
    LLMProviderResponse,
    LLMProviderUpdate,
    TestConnectionRequest,
    TestConnectionResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/llm", tags=["LLM Providers"], dependencies=[Depends(get_current_user)])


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
    """发送 /models 请求测试 Provider 连通性，并返回可用模型列表。"""
    models: list[str] = []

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
