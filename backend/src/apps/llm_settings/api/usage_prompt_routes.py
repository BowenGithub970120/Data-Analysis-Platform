"""LLM 消耗统计 + Prompt 模板 + 日志 + 模型价格 路由

架构：API → Application(Command/Query Handler) → Domain → Infrastructure
本文件仅负责：参数解析 → 构造 Command/Query → 调用 Handler → 返回响应
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.src.apps import ROUTER_PREFIX
from backend.src.db.engine import get_db
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm_async

from ..application.command_handlers import PromptCommandHandler
from ..application.commands import (
    CreatePromptCommand,
    DeletePromptCommand,
    UpdatePromptCommand,
)
from ..application.queries import (
    ListAllUnifiedModelsQuery,
    ListModelPricesQuery,
    ListPromptsQuery,
    UsageByModelQuery,
    UsageByProviderQuery,
    UsageLogsQuery,
    UsageSummaryQuery,
)
from ..application.query_handlers import (
    PromptQueryHandler,
    UnifiedModelsQueryHandler,
    UsageQueryHandler,
)
from ..infrastructure.repositories import (
    SQLLLMUsageRepository,
    SQLPromptRepository,
    SQLProviderRepository,
)
from .schemas import PromptCreate, PromptUpdate

logger = logging.getLogger(__name__)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/llm", tags=["LLM Providers"], dependencies=[Depends(get_current_user)])


def _get_prompt_handlers(db: Session) -> tuple[PromptCommandHandler, PromptQueryHandler]:
    """构造 Prompt 命令/查询处理器"""
    repo = SQLPromptRepository(db)
    return PromptCommandHandler(repo), PromptQueryHandler(repo)


def _get_usage_handlers(db: Session) -> UsageQueryHandler:
    """构造 Usage 查询处理器"""
    repo = SQLLLMUsageRepository(db)
    return UsageQueryHandler(repo)


# ── 消耗统计 ────────────────────────────────────────


@router.get("/usage/summary", summary="今日消耗概览")
async def usage_summary(db: Session = Depends(get_db)):
    """返回今日请求数、Token 消耗、平均耗时、预估费用"""
    query_handler = _get_usage_handlers(db)
    return query_handler.handle_summary(UsageSummaryQuery())


@router.get("/usage/by-provider", summary="按 Provider 统计（近 7 天）")
async def usage_by_provider(db: Session = Depends(get_db)):
    """返回各 Provider 近 7 天使用统计（含费用估算）"""
    query_handler = _get_usage_handlers(db)
    providers = query_handler.handle_by_provider(UsageByProviderQuery(days=7))
    return {"providers": providers}


# ── Prompt 模板 CRUD ─────────────────────────────────


@router.get("/prompts", summary="获取所有 Prompt 模板")
async def list_prompts(db: Session = Depends(get_db)):
    """返回所有 Prompt 模板列表"""
    cmd_handler, query_handler = _get_prompt_handlers(db)
    # 首次启动时注入内置模板（幂等）
    cmd_handler.handle_seed_builtin()
    templates = query_handler.handle_list(ListPromptsQuery())
    return {"templates": templates}


@router.post("/prompts", status_code=201, summary="创建 Prompt 模板")
@require_perm_async("llm_settings:api:add")
async def create_prompt(req: PromptCreate, db: Session = Depends(get_db)):
    """创建新的 Prompt 模板"""
    cmd_handler, _ = _get_prompt_handlers(db)

    cmd = CreatePromptCommand(
        name=req.name,
        category=req.category,
        content=req.content,
        sort_order=9999,
    )
    prompt = cmd_handler.handle_create(cmd)

    return {
        "id": prompt.id,
        "name": prompt.name,
        "category": prompt.category,
        "content": prompt.content,
        "isBuiltin": False,
        "sortOrder": prompt.sort_order,
        "createdAt": prompt.created_at,
    }


@router.put("/prompts/{prompt_id}", summary="更新 Prompt 模板")
@require_perm_async("llm_settings:api:edit")
async def update_prompt(prompt_id: int, req: PromptUpdate, db: Session = Depends(get_db)):
    """更新 Prompt 模板（内置模板不可修改）"""
    cmd_handler, _ = _get_prompt_handlers(db)

    cmd = UpdatePromptCommand(
        prompt_id=prompt_id,
        name=req.name or "",
        category=req.category or "",
        content=req.content or "",
    )

    try:
        prompt = cmd_handler.handle_update(cmd)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    if not prompt:
        raise HTTPException(status_code=404, detail="模板不存在")

    return {
        "id": prompt.id,
        "name": prompt.name,
        "category": prompt.category,
        "content": prompt.content,
        "isBuiltin": prompt.is_builtin,
        "sortOrder": prompt.sort_order,
        "createdAt": prompt.created_at,
        "updatedAt": prompt.updated_at,
    }


@router.delete("/prompts/{prompt_id}", summary="删除 Prompt 模板")
@require_perm_async("llm_settings:api:delete")
async def delete_prompt(prompt_id: int, db: Session = Depends(get_db)):
    """删除 Prompt 模板（内置模板不可删除）"""
    cmd_handler, _ = _get_prompt_handlers(db)

    try:
        success = cmd_handler.handle_delete(DeletePromptCommand(prompt_id=prompt_id))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    if not success:
        raise HTTPException(status_code=404, detail="模板不存在")

    return {"status": "deleted", "id": prompt_id}


# ── 请求日志明细 ────────────────────────────────────


@router.get("/usage/logs", summary="请求日志明细（分页）")
async def usage_logs(
    db: Session = Depends(get_db),
    page: int = 1,
    page_size: int = 20,
    provider: str = "",
    model: str = "",
):
    """分页查询使用日志"""
    query_handler = _get_usage_handlers(db)
    total, logs = query_handler.handle_logs(
        UsageLogsQuery(
            page=page,
            page_size=page_size,
            provider=provider,
            model=model,
        )
    )
    return {
        "total": total,
        "page": page,
        "pageSize": page_size,
        "logs": logs,
    }


# ── 按模型统计（近 7 天） ───────────────────────────


@router.get("/usage/by-model", summary="按模型统计（近 7 天）")
async def usage_by_model(db: Session = Depends(get_db)):
    """按模型统计近 7 天使用量"""
    query_handler = _get_usage_handlers(db)
    models = query_handler.handle_by_model(UsageByModelQuery(days=7))
    return {"models": models}


# ── 模型价格信息 ──────────────────────────────────


@router.get("/model-prices", summary="获取模型价格配置")
async def list_model_prices(db: Session = Depends(get_db)):
    """返回模型价格配置"""
    query_handler = _get_usage_handlers(db)
    return query_handler.handle_list_prices(ListModelPricesQuery())


# ── 统一模型列表（给 Art Bot 用）───────────────────


@router.get("/all-models", summary="所有 Provider 的可用模型")
async def list_all_unified_models(db: Session = Depends(get_db)):
    """返回所有启用 Provider 的模型列表，供 Art Bot 模型选择器使用"""
    provider_repo = SQLProviderRepository(db)
    handler = UnifiedModelsQueryHandler(provider_repo)
    return await handler.handle_list_all(ListAllUnifiedModelsQuery())


# ── 向后兼容：导出 _seed_builtin_prompts ────────────


def _seed_builtin_prompts(db: Session) -> None:
    """首次启动时注入内置 Prompt 模板（向后兼容导出）"""
    repo = SQLPromptRepository(db)
    repo.seed_builtin()
