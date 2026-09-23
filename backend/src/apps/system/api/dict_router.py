"""
字典管理 Router
==============
层级：Router 层（依赖注入模式）
业务逻辑委托给 DictService 层。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from backend.src.apps.market_data.infrastructure.dict_service import DictService, get_dict_service
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.schemas.logs import (
    DictItemBatchDelete,
    DictItemCreate,
    DictItemUpdate,
    DictTypeCreate,
    DictTypeUpdate,
)

router = APIRouter(prefix="/api/v1/dict", tags=["dict"], dependencies=[Depends(get_current_user)])


# ── 字典类型（静态路由） ────────────────────────────────────────────────────


@router.get("/all")
def get_all_dicts(
    service: DictService = Depends(get_dict_service),
):
    """全量加载字典 types + items，供前端初始化缓存。
    返回格式：{ "types": [...], "items": [...] }
    """
    return service.load_all_dicts()


@router.get("/types")
def get_dict_types(
    name: str | None = Query(None),
    code: str | None = Query(None),
    status: str | None = Query(None),
    current: int = Query(1),
    size: int = Query(50),
    service: DictService = Depends(get_dict_service),
):
    """获取字典类型列表。"""
    return service.list_dict_types(name, code, status, current, size)


@router.post("/types")
def create_dict_type(data: DictTypeCreate, service: DictService = Depends(get_dict_service)):
    """创建字典类型。"""
    return service.create_dict_type(data.model_dump(exclude_none=True))


# ── 字典项（静态路由） ─────────────────────────────────────────────────────


@router.get("/items")
def get_dict_items(
    type_id: str | None = Query(None),
    status: str | None = Query(None),
    current: int = Query(1),
    size: int = Query(100),
    service: DictService = Depends(get_dict_service),
):
    """获取字典项列表。"""
    return service.list_dict_items(type_id, status, current, size)


@router.post("/items")
def create_dict_item(data: DictItemCreate, service: DictService = Depends(get_dict_service)):
    """创建字典项。"""
    return service.create_dict_item(data.model_dump(exclude_none=True))


@router.delete("/items/batch")
def batch_delete_dict_items(data: DictItemBatchDelete, service: DictService = Depends(get_dict_service)):
    """批量删除字典项。"""
    return service.batch_delete_dict_items(data.ids)


# ── 合并查询 ────────────────────────────────────────────────────────────────


@router.get("/dict-all")
def get_dict_all(service: DictService = Depends(get_dict_service)):
    """一次查询返回所有字典（登录优化）。"""
    return service.get_all_dicts()


# ── 字典类型（参数路由） ────────────────────────────────────────────────────


@router.put("/types/{type_id}")
def update_dict_type(type_id: str, data: DictTypeUpdate, service: DictService = Depends(get_dict_service)):
    """更新字典类型。"""
    return service.update_dict_type(type_id, data.model_dump(exclude_none=True))


@router.delete("/types/{type_id}")
def delete_dict_type(type_id: str, service: DictService = Depends(get_dict_service)):
    """删除字典类型。"""
    return service.delete_dict_type(type_id)


# ── 字典项（参数路由） ─────────────────────────────────────────────────────


@router.put("/items/{item_id}")
def update_dict_item(item_id: str, data: DictItemUpdate, service: DictService = Depends(get_dict_service)):
    """更新字典项。"""
    return service.update_dict_item(item_id, data.model_dump(exclude_none=True))


@router.delete("/items/{item_id}")
def delete_dict_item(item_id: str, service: DictService = Depends(get_dict_service)):
    """删除字典项。"""
    return service.delete_dict_item(item_id)
