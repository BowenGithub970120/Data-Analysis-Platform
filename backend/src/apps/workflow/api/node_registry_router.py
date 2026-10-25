"""
插件节点发现 API 路由
======================

所有接口挂载于 /api/v1/workflow/nodes/*
认证：使用 get_current_user 依赖注入。
"""

import logging

from fastapi import APIRouter, Depends

from backend.src.apps import ROUTER_PREFIX
from backend.src.apps.workflow.infrastructure.workflow_service import WorkflowService
from backend.src.shared.core.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix=f"{ROUTER_PREFIX}/workflow/nodes",
    tags=["插件节点发现"],
    dependencies=[Depends(get_current_user)],
)

_svc = WorkflowService()


@router.get("")
async def list_nodes():
    """列出所有已注册的工作流节点"""
    return await _svc.list_registered_nodes()


@router.get("/{node_name}")
async def get_node_detail(node_name: str):
    """获取节点详情（含 input/output JSON Schema）"""
    return await _svc.get_node_schema(node_name)
