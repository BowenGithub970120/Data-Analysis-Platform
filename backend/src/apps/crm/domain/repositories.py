"""CRM 客户管理上下文 - 仓储接口"""

from abc import ABC, abstractmethod
from typing import Any

from ..domain.entities import Contact, Customer, CustomerCategory


class CustomerRepository(ABC):
    """客户仓储接口"""

    @abstractmethod
    def list_customers(
        self,
        keyword: str | None = None,
        category_id: int | None = None,
        status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Customer], int]:
        """获取客户列表"""
        ...

    @abstractmethod
    def get_customer(self, customer_id: int) -> Customer | None:
        """获取单个客户"""
        ...

    @abstractmethod
    def create_customer(self, customer: Customer) -> int:
        """创建客户"""
        ...

    @abstractmethod
    def update_customer(self, customer_id: int, data: dict[str, Any]) -> None:
        """更新客户"""
        ...

    @abstractmethod
    def delete_customer(self, customer_id: int) -> None:
        """删除客户"""
        ...

    @abstractmethod
    def get_customers_by_category(self, category_id: int) -> list[Customer]:
        """根据分类获取客户列表"""
        ...


class ContactRepository(ABC):
    """联系人仓储接口"""

    @abstractmethod
    def list_contacts(
        self,
        customer_id: int | None = None,
        keyword: str | None = None,
    ) -> list[Contact]:
        """获取联系人列表"""
        ...

    @abstractmethod
    def get_contact(self, contact_id: int) -> Contact | None:
        """获取单个联系人"""
        ...

    @abstractmethod
    def create_contact(self, contact: Contact) -> int:
        """创建联系人"""
        ...

    @abstractmethod
    def update_contact(self, contact_id: int, data: dict[str, Any]) -> None:
        """更新联系人"""
        ...

    @abstractmethod
    def delete_contact(self, contact_id: int) -> None:
        """删除联系人"""
        ...

    @abstractmethod
    def delete_contacts_by_customer(self, customer_id: int) -> None:
        """删除客户下的所有联系人"""
        ...


class CustomerCategoryRepository(ABC):
    """客户分类仓储接口"""

    @abstractmethod
    def list_categories(self) -> list[CustomerCategory]:
        """获取分类列表"""
        ...

    @abstractmethod
    def get_category(self, category_id: int) -> CustomerCategory | None:
        """获取单个分类"""
        ...

    @abstractmethod
    def create_category(self, category: CustomerCategory) -> int:
        """创建分类"""
        ...

    @abstractmethod
    def update_category(self, category_id: int, data: dict[str, Any]) -> None:
        """更新分类"""
        ...

    @abstractmethod
    def delete_category(self, category_id: int) -> None:
        """删除分类"""
        ...
