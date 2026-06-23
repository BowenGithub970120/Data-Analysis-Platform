"""CRM 客户管理上下文 - 查询处理器"""

from typing import Any

from ..domain.repositories import (
    ContactRepository,
    CustomerCategoryRepository,
    CustomerRepository,
)
from .queries import (
    GetCategoryByIdQuery,
    GetContactByIdQuery,
    GetContactsByCustomerQuery,
    GetCustomerByIdQuery,
    GetCustomersByCategoryQuery,
    ListCategoriesQuery,
    ListContactsQuery,
    ListCustomersQuery,
)


class CustomerQueryHandler:
    """客户查询处理器"""

    def __init__(self, customer_repo: CustomerRepository):
        self._customer_repo = customer_repo

    def handle_list(self, query: ListCustomersQuery) -> dict[str, Any]:
        """处理查询客户列表"""
        customers, total = self._customer_repo.list_customers(
            keyword=query.keyword,
            category_id=query.category_id,
            status=query.status,
            page=query.page,
            page_size=query.page_size,
        )
        return {
            "data": [c.to_dict() for c in customers],
            "total": total,
            "success": True,
        }

    def handle_get(self, query: GetCustomerByIdQuery) -> dict[str, Any]:
        """处理获取单个客户"""
        customer = self._customer_repo.get_customer(query.customer_id)
        if not customer:
            return {"success": False, "error": "客户不存在", "code": 404}
        return {"data": customer.to_dict(), "success": True}

    def handle_get_by_category(self, query: GetCustomersByCategoryQuery) -> dict[str, Any]:
        """处理根据分类获取客户列表"""
        customers = self._customer_repo.get_customers_by_category(query.category_id)
        return {
            "data": [c.to_dict() for c in customers],
            "total": len(customers),
            "success": True,
        }


class ContactQueryHandler:
    """联系人查询处理器"""

    def __init__(
        self,
        contact_repo: ContactRepository,
        customer_repo: CustomerRepository,
    ):
        self._contact_repo = contact_repo
        self._customer_repo = customer_repo

    def handle_list(self, query: ListContactsQuery) -> dict[str, Any]:
        """处理查询联系人列表"""
        contacts = self._contact_repo.list_contacts(
            customer_id=query.customer_id,
            keyword=query.keyword,
        )
        return {
            "data": [c.to_dict() for c in contacts],
            "total": len(contacts),
            "success": True,
        }

    def handle_get(self, query: GetContactByIdQuery) -> dict[str, Any]:
        """处理获取单个联系人"""
        contact = self._contact_repo.get_contact(query.contact_id)
        if not contact:
            return {"success": False, "error": "联系人不存在", "code": 404}
        return {"data": contact.to_dict(), "success": True}

    def handle_get_by_customer(self, query: GetContactsByCustomerQuery) -> dict[str, Any]:
        """处理根据客户获取联系人列表"""
        # 验证客户存在
        customer = self._customer_repo.get_customer(query.customer_id)
        if not customer:
            return {"success": False, "error": "客户不存在", "code": 404}

        contacts = self._contact_repo.list_contacts(customer_id=query.customer_id)
        return {
            "data": [c.to_dict() for c in contacts],
            "total": len(contacts),
            "success": True,
        }


class CategoryQueryHandler:
    """客户分类查询处理器"""

    def __init__(self, category_repo: CustomerCategoryRepository):
        self._category_repo = category_repo

    def handle_list(self, query: ListCategoriesQuery) -> dict[str, Any]:
        """处理查询分类列表"""
        categories = self._category_repo.list_categories()
        return {
            "data": [c.to_dict() for c in categories],
            "total": len(categories),
            "success": True,
        }

    def handle_get(self, query: GetCategoryByIdQuery) -> dict[str, Any]:
        """处理获取单个分类"""
        category = self._category_repo.get_category(query.category_id)
        if not category:
            return {"success": False, "error": "分类不存在", "code": 404}
        return {"data": category.to_dict(), "success": True}
