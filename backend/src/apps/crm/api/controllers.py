"""CRM 客户管理上下文 - API 控制器"""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

# 创建路由器
from backend.src.apps import ROUTER_PREFIX
from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.permissions import require_perm

from ..application.command_handlers import (
    CategoryCommandHandler,
    ContactCommandHandler,
    CustomerCommandHandler,
)
from ..application.commands import (
    CreateCategoryCommand,
    CreateContactCommand,
    CreateCustomerCommand,
    DeleteCategoryCommand,
    DeleteContactCommand,
    DeleteCustomerCommand,
    DisableCustomerCommand,
    EnableCustomerCommand,
    SetPrimaryContactCommand,
    UpdateCategoryCommand,
    UpdateContactCommand,
    UpdateCustomerCommand,
)
from ..application.queries import (
    GetCategoryByIdQuery,
    GetContactByIdQuery,
    GetCustomerByIdQuery,
    ListCategoriesQuery,
    ListContactsQuery,
    ListCustomersQuery,
)
from ..application.query_handlers import (
    CategoryQueryHandler,
    ContactQueryHandler,
    CustomerQueryHandler,
)
from ..infrastructure.repositories import (
    SQLiteContactRepository,
    SQLiteCustomerCategoryRepository,
    SQLiteCustomerRepository,
)
from .schemas import (
    CategoryCreate,
    CategoryUpdate,
    ContactCreate,
    ContactUpdate,
    CustomerCreate,
    CustomerUpdate,
)

router = APIRouter(prefix=f"{ROUTER_PREFIX}/crm", tags=["CRM 客户管理"])


# ── 依赖注入 ──────────────────────────────────────────────────────


def get_customer_repos():
    """获取客户仓储"""
    return (
        SQLiteCustomerRepository(),
        SQLiteCustomerCategoryRepository(),
    )


def get_contact_repos():
    """获取联系人仓储"""
    return (
        SQLiteContactRepository(),
        SQLiteCustomerRepository(),
    )


def get_category_repos():
    """获取分类仓储"""
    return (
        SQLiteCustomerCategoryRepository(),
        SQLiteCustomerRepository(),
    )


# ── 客户路由 ──────────────────────────────────────────────────────


@router.get("/customers")
def list_customers(
    keyword: str | None = Query(default=None, description="搜索关键词"),
    categoryId: int | None = Query(default=None, description="分类ID"),
    category_id: int | None = Query(default=None, description="分类ID（蛇形命名）"),
    status: str | None = Query(default=None, description="状态"),
    page: int = Query(default=1, description="页码"),
    pageSize: int = Query(default=20, description="每页数量"),
):
    """获取客户列表"""
    cat_id = categoryId if categoryId is not None else category_id

    customer_repo, _ = get_customer_repos()
    handler = CustomerQueryHandler(customer_repo)

    query = ListCustomersQuery(
        keyword=keyword,
        category_id=cat_id,
        status=status,
        page=page,
        page_size=pageSize,
    )
    return handler.handle_list(query)


@router.post("/customers")
@require_perm("crm:api:add")
def create_customer(
    data: CustomerCreate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """创建客户"""
    customer_repo, _ = get_customer_repos()
    handler = CustomerCommandHandler(customer_repo)

    # 处理分类ID（支持驼峰和蛇形）
    cat_id = data.categoryId if data.categoryId is not None else data.category_id

    command = CreateCustomerCommand(
        name=data.name,
        email=data.email or "",
        phone=data.phone or "",
        company=data.company or "",
        category_id=cat_id,
        status=data.status or "active",
        notes=data.notes or "",
    )
    return handler.handle_create(command)


@router.get("/customers/{customer_id}")
def get_customer(customer_id: int):
    """获取单个客户"""
    customer_repo, _ = get_customer_repos()
    handler = CustomerQueryHandler(customer_repo)

    query = GetCustomerByIdQuery(customer_id=customer_id)
    result = handler.handle_get(query)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="客户不存在")
    return result


@router.put("/customers/{customer_id}")
@require_perm("crm:api:edit")
def update_customer(
    customer_id: int,
    data: CustomerUpdate,
):
    """更新客户"""
    customer_repo, _ = get_customer_repos()
    handler = CustomerCommandHandler(customer_repo)

    # 处理分类ID（支持驼峰和蛇形）
    cat_id = data.categoryId if data.categoryId is not None else data.category_id

    command = UpdateCustomerCommand(
        customer_id=customer_id,
        name=data.name,
        email=data.email,
        phone=data.phone,
        company=data.company,
        category_id=cat_id,
        status=data.status,
        notes=data.notes,
    )
    result = handler.handle_update(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail=result["error"])
    if result.get("code") == 400:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.delete("/customers/{customer_id}")
@require_perm("crm:api:delete")
def delete_customer(customer_id: int):
    """删除客户"""
    customer_repo, _ = get_customer_repos()
    handler = CustomerCommandHandler(customer_repo)

    command = DeleteCustomerCommand(customer_id=customer_id)
    result = handler.handle_delete(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.post("/customers/{customer_id}/enable")
@require_perm("crm:api:enable")
def enable_customer(customer_id: int):
    """启用客户"""
    customer_repo, _ = get_customer_repos()
    handler = CustomerCommandHandler(customer_repo)

    command = EnableCustomerCommand(customer_id=customer_id)
    result = handler.handle_enable(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.post("/customers/{customer_id}/disable")
@require_perm("crm:api:disable")
def disable_customer(customer_id: int):
    """禁用客户"""
    customer_repo, _ = get_customer_repos()
    handler = CustomerCommandHandler(customer_repo)

    command = DisableCustomerCommand(customer_id=customer_id)
    result = handler.handle_disable(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# ── 联系人路由 ───────────────────────────────────────────────────


@router.get("/contacts")
def list_contacts(
    customerId: int | None = Query(default=None, description="客户ID"),
    customer_id: int | None = Query(default=None, description="客户ID（蛇形命名）"),
    keyword: str | None = Query(default=None, description="搜索关键词"),
):
    """获取联系人列表"""
    cust_id = customerId if customerId is not None else customer_id

    contact_repo, customer_repo = get_contact_repos()
    handler = ContactQueryHandler(contact_repo, customer_repo)

    query = ListContactsQuery(
        customer_id=cust_id,
        keyword=keyword,
    )
    return handler.handle_list(query)


@router.post("/contacts")
@require_perm("crm:api:add")
def create_contact(
    data: ContactCreate,
):
    """创建联系人"""
    contact_repo, customer_repo = get_contact_repos()
    handler = ContactCommandHandler(contact_repo, customer_repo)

    # 处理客户ID（支持驼峰和蛇形）
    cust_id = data.customerId if data.customerId else (data.customer_id or 0)

    # 处理主要联系人（支持驼峰和蛇形）
    is_primary = data.isPrimary if data.isPrimary is not None else (data.is_primary or False)

    command = CreateContactCommand(
        customer_id=cust_id,
        name=data.name,
        position=data.position or "",
        email=data.email or "",
        phone=data.phone or "",
        is_primary=is_primary,
    )
    return handler.handle_create(command)


@router.get("/contacts/{contact_id}")
def get_contact(contact_id: int):
    """获取单个联系人"""
    contact_repo, customer_repo = get_contact_repos()
    handler = ContactQueryHandler(contact_repo, customer_repo)

    query = GetContactByIdQuery(contact_id=contact_id)
    result = handler.handle_get(query)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="联系人不存在")
    return result


@router.put("/contacts/{contact_id}")
@require_perm("crm:api:edit")
def update_contact(
    contact_id: int,
    data: ContactUpdate,
):
    """更新联系人"""
    contact_repo, customer_repo = get_contact_repos()
    handler = ContactCommandHandler(contact_repo, customer_repo)

    # 处理主要联系人（支持驼峰和蛇形）
    is_primary = None
    if data.isPrimary is not None:
        is_primary = data.isPrimary
    elif data.is_primary is not None:
        is_primary = data.is_primary

    command = UpdateContactCommand(
        contact_id=contact_id,
        name=data.name,
        position=data.position,
        email=data.email,
        phone=data.phone,
        is_primary=is_primary,
    )
    result = handler.handle_update(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.delete("/contacts/{contact_id}")
@require_perm("crm:api:delete")
def delete_contact(contact_id: int):
    """删除联系人"""
    contact_repo, _ = get_contact_repos()
    handler = ContactCommandHandler(contact_repo, _)

    command = DeleteContactCommand(contact_id=contact_id)
    result = handler.handle_delete(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.post("/contacts/{contact_id}/set-primary")
@require_perm("crm:api:edit")
def set_primary_contact(
    contact_id: int,
    customer_id: int,
):
    """设置主要联系人"""
    contact_repo, customer_repo = get_contact_repos()
    handler = ContactCommandHandler(contact_repo, customer_repo)

    command = SetPrimaryContactCommand(
        contact_id=contact_id,
        customer_id=customer_id,
    )
    result = handler.handle_set_primary(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail=result["error"])
    if result.get("code") == 400:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


# ── 客户分类路由 ─────────────────────────────────────────────────


@router.get("/categories")
def list_categories():
    """获取分类列表"""
    category_repo, _ = get_category_repos()
    handler = CategoryQueryHandler(category_repo)

    query = ListCategoriesQuery()
    return handler.handle_list(query)


@router.post("/categories")
@require_perm("article:category:add")
def create_category(
    data: CategoryCreate,
):
    """创建分类"""
    category_repo, customer_repo = get_category_repos()
    handler = CategoryCommandHandler(category_repo, customer_repo)

    command = CreateCategoryCommand(
        name=data.name,
        description=data.description or "",
        color=data.color or "#000000",
    )
    return handler.handle_create(command)


@router.get("/categories/{category_id}")
def get_category(category_id: int):
    """获取单个分类"""
    category_repo, _ = get_category_repos()
    handler = CategoryQueryHandler(category_repo)

    query = GetCategoryByIdQuery(category_id=category_id)
    result = handler.handle_get(query)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail="分类不存在")
    return result


@router.put("/categories/{category_id}")
@require_perm("article:category:edit")
def update_category(
    category_id: int,
    data: CategoryUpdate,
):
    """更新分类"""
    category_repo, customer_repo = get_category_repos()
    handler = CategoryCommandHandler(category_repo, customer_repo)

    command = UpdateCategoryCommand(
        category_id=category_id,
        name=data.name,
        description=data.description,
        color=data.color,
    )
    result = handler.handle_update(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail=result["error"])
    if result.get("code") == 400:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.delete("/categories/{category_id}")
@require_perm("article:category:delete")
def delete_category(category_id: int):
    """删除分类"""
    category_repo, customer_repo = get_category_repos()
    handler = CategoryCommandHandler(category_repo, customer_repo)

    command = DeleteCategoryCommand(category_id=category_id)
    result = handler.handle_delete(command)

    if result.get("code") == 404:
        raise HTTPException(status_code=404, detail=result["error"])
    if result.get("code") == 400:
        raise HTTPException(status_code=400, detail=result["error"])
    return result
