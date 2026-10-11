"""LLM Provider 管理路由（CRUD + 测试连接 + Key 查看）

架构：API → Application(Command/Query Handler) → Domain → Infrastructure
本文件仅负责：参数解析 → 构造 Command/Query → 调用 Handler → 返回响应
"""

import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.src.apps import ROUTER_PREFIX
from backend.src.db.engine import get_db
from backend.src.shared.common import DECRYPT_FAILED_MSG as _DECRYPT_FAILED_MSG
from backend.src.shared.common import decrypt_api_key
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..application.command_handlers import ProviderCommandHandler
from ..application.commands import (
    CreateProviderCommand,
    DeleteProviderCommand,
    TestConnectionCommand,
    UpdateProviderCommand,
)
from ..application.queries import (
    GetProviderQuery,
    ListProvidersQuery,
)
from ..application.query_handlers import ProviderQueryHandler
from ..domain.entities import Provider
from ..infrastructure.repositories import SQLProviderRepository
from ._shared import _SENTINEL_KEEP, _mask_key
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


def _get_provider_handlers(db: Session) -> tuple[ProviderCommandHandler, ProviderQueryHandler]:
    """构造 Provider 命令/查询处理器"""
    repo = SQLProviderRepository(db)
    return ProviderCommandHandler(repo), ProviderQueryHandler(repo)


def _provider_to_response(p: Provider, decrypted_key: str = "", key_needs_reset: bool = False) -> LLMProviderResponse:
    """Domain Provider → Response DTO"""
    extra_headers_str = json.dumps(p.extra_headers) if p.extra_headers else "{}"
    return LLMProviderResponse(
        id=p.id or "",
        name=p.name,
        slug=p.slug,
        provider_type=p.provider_type,
        base_url=p.base_url,
        apiKeyMasked=_mask_key(decrypted_key) if decrypted_key else "",
        apiKeyNeedsReset=key_needs_reset,
        defaultModel=p.default_model or "",
        extraHeaders=extra_headers_str,
        isEnabled=p.is_enabled,
        sortOrder=p.sort_order or 0,
        createdAt=p.created_at.isoformat() if p.created_at else None,
        updatedAt=p.updated_at.isoformat() if p.updated_at else None,
    )


# 向后兼容：导出 _orm_to_response（供外部引用）
# 注意：现已基于 domain entity，不再依赖 ORM model
def _orm_to_response(p, decrypted_key: str = "", key_needs_reset: bool = False) -> LLMProviderResponse:
    """兼容旧接口：ORM/Entity → Response DTO"""
    # 如果是 domain entity（有 extra_headers dict 属性）
    if hasattr(p, "extra_headers") and isinstance(p.extra_headers, dict):
        return _provider_to_response(p, decrypted_key, key_needs_reset)
    # 如果是 ORM model（保留旧逻辑兼容）
    extra_headers_val = getattr(p, "extra_headers", "{}") or "{}"
    return LLMProviderResponse(
        id=getattr(p, "id", ""),
        name=getattr(p, "name", ""),
        slug=getattr(p, "slug", ""),
        provider_type=getattr(p, "provider_type", ""),
        base_url=getattr(p, "base_url", ""),
        apiKeyMasked=_mask_key(decrypted_key) if decrypted_key else "",
        apiKeyNeedsReset=key_needs_reset,
        defaultModel=getattr(p, "default_model", "") or "",
        extraHeaders=extra_headers_val,
        isEnabled=bool(getattr(p, "is_enabled", False)),
        sortOrder=getattr(p, "sort_order", 0) or 0,
        createdAt=getattr(p, "created_at", None),
        updatedAt=getattr(p, "updated_at", None),
    )


# ── Provider Types ────────────────────────────────────


@router.get("/provider-types", summary="获取可用的 Provider 协议类型")
async def list_provider_types():
    """返回内置 Provider 类型定义（ollama / openai_compat / anthropic）"""
    # 静态数据，直接返回（通过 Handler 保持架构一致）
    _, query_handler = _get_provider_handlers(None)  # type: ignore[arg-type]
    # provider_types 不依赖 DB，直接使用 domain 层静态数据

    return {"types": [t.model_dump(by_alias=True) for t in BUILTIN_PROVIDER_TYPES]}


# ── CRUD ──────────────────────────────────────────────


@router.get("/providers", response_model=LLMProviderListResponse, summary="获取所有 Provider")
async def list_providers(db: Session = Depends(get_db)):
    """返回所有已配置的 Provider（API Key 脱敏）"""
    _, query_handler = _get_provider_handlers(db)
    providers = query_handler.handle_list(ListProvidersQuery(enabled_only=False))

    items = []
    for p in providers:
        dek = decrypt_api_key(p.api_key_encrypted or "") if p.api_key_encrypted else ""
        needs_reset = False
        if dek == _DECRYPT_FAILED_MSG:
            dek = ""
            needs_reset = True
            logger.warning(f"Provider '{p.name}' API Key 解密失败，需重新配置")
        items.append(_provider_to_response(p, dek, key_needs_reset=needs_reset))

    return LLMProviderListResponse(providers=items)


@router.post("/providers", response_model=LLMProviderResponse, status_code=201, summary="创建 Provider")
@require_perm_async("llm_settings:api:add")
async def create_provider(req: LLMProviderCreate, db: Session = Depends(get_db)):
    """新增 Provider 配置"""
    cmd_handler, _ = _get_provider_handlers(db)

    cmd = CreateProviderCommand(
        name=req.name,
        slug=req.slug,
        provider_type=req.provider_type,
        base_url=req.base_url,
        api_key=req.api_key,
        default_model=req.default_model,
        extra_headers=req.extra_headers,
        is_enabled=req.is_enabled,
        sort_order=req.sort_order,
    )

    try:
        provider = cmd_handler.handle_create(cmd)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    return _provider_to_response(provider, req.api_key)


@router.put("/providers/{provider_id}", response_model=LLMProviderResponse, summary="更新 Provider")
@require_perm_async("llm_settings:api:edit")
async def update_provider(provider_id: str, req: LLMProviderUpdate, db: Session = Depends(get_db)):
    """全量更新 Provider 配置。api_key 传 '' 表示清空，传 '__KEEP__' 保持原值。"""
    cmd_handler, _ = _get_provider_handlers(db)

    cmd = UpdateProviderCommand(
        provider_id=provider_id,
        name=req.name,
        slug=req.slug,
        provider_type=req.provider_type,
        base_url=req.base_url,
        api_key=req.api_key,
        default_model=req.default_model,
        extra_headers=req.extra_headers,
        is_enabled=req.is_enabled,
        sort_order=req.sort_order,
    )

    try:
        provider = cmd_handler.handle_update(cmd)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    if not provider:
        raise HTTPException(status_code=404, detail="Provider 不存在")

    # 计算返回用的明文 key
    plain_key = ""
    if req.api_key == _SENTINEL_KEEP:
        dek = decrypt_api_key(provider.api_key_encrypted or "")
        if dek == _DECRYPT_FAILED_MSG:
            plain_key = ""
            logger.warning(f"Provider '{provider.name}' KEEP 解密失败，原 Key 已不可恢复，需重新输入")
        else:
            plain_key = dek
    elif req.api_key:
        plain_key = req.api_key
    else:
        plain_key = ""

    return _provider_to_response(provider, plain_key)


@router.delete("/providers/{provider_id}", summary="删除 Provider")
@require_perm_async("llm_settings:api:delete")
async def delete_provider(provider_id: str, db: Session = Depends(get_db)):
    """删除指定 Provider"""
    cmd_handler, _ = _get_provider_handlers(db)

    success = cmd_handler.handle_delete(DeleteProviderCommand(provider_id=provider_id))
    if not success:
        raise HTTPException(status_code=404, detail="Provider 不存在")

    return {"status": "deleted", "id": provider_id}


# ── 测试连接 ─────────────────────────────────────────


@router.post("/providers/test", response_model=TestConnectionResponse, summary="测试 Provider 连接")
@require_perm_async("llm_settings:api:test")
async def test_connection(req: TestConnectionRequest, db: Session = Depends(get_db)):
    """发送 /models 请求测试 Provider 连通性，并返回可用模型列表。"""
    cmd_handler, _ = _get_provider_handlers(db)

    cmd = TestConnectionCommand(
        provider_type=req.provider_type,
        base_url=req.base_url,
        provider_id=req.provider_id or "",
        api_key=req.api_key or "",
    )

    success, message, models = await cmd_handler.handle_test_connection(cmd)
    return TestConnectionResponse(success=success, message=message, models=models)


# ── 查看真实 API Key（需确认） ────────────────────────


@router.get("/providers/{provider_id}/key", summary="获取 Provider 真实 API Key（需确认）")
async def get_provider_key(provider_id: str, confirm: bool = False, db: Session = Depends(get_db)):
    """获取解密后的 API Key。前端须先展示脱敏值 + confirm 确认后才返回明文。"""
    if not confirm:
        raise HTTPException(status_code=400, detail="需要 confirm=true 确认查看真实 Key")

    cmd_handler, _ = _get_provider_handlers(db)

    plain_key = cmd_handler.handle_get_key(provider_id)
    if plain_key is None:
        # 区分不存在 vs 解密失败
        _, query_handler = _get_provider_handlers(db)
        provider = query_handler.handle_get(GetProviderQuery(provider_id=provider_id))
        if not provider:
            raise HTTPException(status_code=404, detail="Provider 不存在")
        raise HTTPException(status_code=400, detail="API Key 解密失败（加密密钥已更换），请重新输入 API Key")

    return {"plain_key": plain_key, "provider_id": provider_id}
