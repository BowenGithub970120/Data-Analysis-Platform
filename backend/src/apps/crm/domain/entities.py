"""CRM 客户管理上下文 - 领域实体"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class Customer:
    """
    客户聚合根

    代表一个客户实体，是 CRM 系统的核心聚合根。

    Attributes:
        id: 客户ID
        name: 客户名称
        email: 客户邮箱
        phone: 客户电话
        company: 公司名称
        category_id: 客户分类ID
        status: 状态（active/inactive）
        address: 地址值对象
        contact_info: 联系信息值对象
        notes: 备注
        created_at: 创建时间
        updated_at: 更新时间
    """

    id: int | None = None
    name: str = ""
    email: str = ""
    phone: str = ""
    company: str = ""
    category_id: int | None = None
    status: str = "active"
    notes: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def enable(self) -> None:
        """启用客户"""
        self.status = "active"
        self.updated_at = datetime.now()

    def disable(self) -> None:
        """禁用客户"""
        self.status = "inactive"
        self.updated_at = datetime.now()

    def is_active(self) -> bool:
        """检查客户是否启用"""
        return self.status == "active"

    def update_info(self, **kwargs: Any) -> None:
        """更新客户信息"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()

    def assign_category(self, category_id: int) -> None:
        """分配客户分类"""
        self.category_id = category_id
        self.updated_at = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "company": self.company,
            "categoryId": self.category_id,
            "status": self.status,
            "notes": self.notes,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }


@dataclass
class Contact:
    """
    联系人实体

    代表客户下的一个联系人。

    Attributes:
        id: 联系人ID
        customer_id: 所属客户ID
        name: 联系人姓名
        position: 职位
        email: 邮箱
        phone: 电话
        is_primary: 是否主要联系人
        created_at: 创建时间
        updated_at: 更新时间
    """

    id: int | None = None
    customer_id: int = 0
    name: str = ""
    position: str = ""
    email: str = ""
    phone: str = ""
    is_primary: bool = False
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def set_as_primary(self) -> None:
        """设置为主要联系人"""
        self.is_primary = True
        self.updated_at = datetime.now()

    def unset_primary(self) -> None:
        """取消主要联系人"""
        self.is_primary = False
        self.updated_at = datetime.now()

    def update_info(self, **kwargs: Any) -> None:
        """更新联系人信息"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "customerId": self.customer_id,
            "name": self.name,
            "position": self.position,
            "email": self.email,
            "phone": self.phone,
            "isPrimary": self.is_primary,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }


@dataclass
class CustomerCategory:
    """
    客户分类实体

    用于对客户进行分类管理。

    Attributes:
        id: 分类ID
        name: 分类名称
        description: 分类描述
        color: 分类颜色标识
        created_at: 创建时间
        updated_at: 更新时间
    """

    id: int | None = None
    name: str = ""
    description: str = ""
    color: str = "#000000"
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def update_info(self, **kwargs: Any) -> None:
        """更新分类信息"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "color": self.color,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }
