"""CRM 客户管理上下文 - CQRS 查询"""

from dataclasses import dataclass

# ── 客户查询 ──────────────────────────────────────────────────────────


@dataclass
class ListCustomersQuery:
    """查询客户列表"""

    keyword: str | None = None
    category_id: int | None = None
    status: str | None = None
    page: int = 1
    page_size: int = 20


@dataclass
class GetCustomerByIdQuery:
    """根据ID获取客户"""

    customer_id: int


@dataclass
class GetCustomersByCategoryQuery:
    """根据分类获取客户列表"""

    category_id: int


# ── 联系人查询 ─────────────────────────────────────────────────────────


@dataclass
class ListContactsQuery:
    """查询联系人列表"""

    customer_id: int | None = None
    keyword: str | None = None


@dataclass
class GetContactByIdQuery:
    """根据ID获取联系人"""

    contact_id: int


@dataclass
class GetContactsByCustomerQuery:
    """根据客户获取联系人列表"""

    customer_id: int


# ── 客户分类查询 ───────────────────────────────────────────────────────


@dataclass
class ListCategoriesQuery:
    """查询客户分类列表"""

    pass


@dataclass
class GetCategoryByIdQuery:
    """根据ID获取客户分类"""

    category_id: int
