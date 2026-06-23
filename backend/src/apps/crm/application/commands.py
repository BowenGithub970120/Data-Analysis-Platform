"""CRM 客户管理上下文 - CQRS 命令"""

from dataclasses import dataclass

# ── 客户命令 ──────────────────────────────────────────────────────────────


@dataclass
class CreateCustomerCommand:
    """创建客户命令"""

    name: str
    email: str = ""
    phone: str = ""
    company: str = ""
    category_id: int | None = None
    status: str = "active"
    notes: str = ""


@dataclass
class UpdateCustomerCommand:
    """更新客户命令"""

    customer_id: int
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    company: str | None = None
    category_id: int | None = None
    status: str | None = None
    notes: str | None = None


@dataclass
class DeleteCustomerCommand:
    """删除客户命令"""

    customer_id: int


@dataclass
class EnableCustomerCommand:
    """启用客户命令"""

    customer_id: int


@dataclass
class DisableCustomerCommand:
    """禁用客户命令"""

    customer_id: int


# ── 联系人命令 ────────────────────────────────────────────────────────────


@dataclass
class CreateContactCommand:
    """创建联系人命令"""

    customer_id: int
    name: str
    position: str = ""
    email: str = ""
    phone: str = ""
    is_primary: bool = False


@dataclass
class UpdateContactCommand:
    """更新联系人命令"""

    contact_id: int
    name: str | None = None
    position: str | None = None
    email: str | None = None
    phone: str | None = None
    is_primary: bool | None = None


@dataclass
class DeleteContactCommand:
    """删除联系人命令"""

    contact_id: int


@dataclass
class SetPrimaryContactCommand:
    """设置主要联系人命令"""

    contact_id: int
    customer_id: int


# ── 客户分类命令 ──────────────────────────────────────────────────────────


@dataclass
class CreateCategoryCommand:
    """创建客户分类命令"""

    name: str
    description: str = ""
    color: str = "#000000"


@dataclass
class UpdateCategoryCommand:
    """更新客户分类命令"""

    category_id: int
    name: str | None = None
    description: str | None = None
    color: str | None = None


@dataclass
class DeleteCategoryCommand:
    """删除客户分类命令"""

    category_id: int
