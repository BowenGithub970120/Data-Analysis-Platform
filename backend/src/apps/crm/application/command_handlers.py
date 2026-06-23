"""CRM 客户管理上下文 - 命令处理器"""

from typing import Any

from ..domain.entities import Contact, Customer, CustomerCategory
from ..domain.repositories import (
    ContactRepository,
    CustomerCategoryRepository,
    CustomerRepository,
)
from ..domain.services import CustomerDomainService, CustomerValidationService
from .commands import (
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


class CustomerCommandHandler:
    """客户命令处理器"""

    def __init__(self, customer_repo: CustomerRepository):
        self._customer_repo = customer_repo

    def handle_create(self, command: CreateCustomerCommand) -> dict[str, Any]:
        """处理创建客户"""
        customer = Customer(
            name=command.name,
            email=command.email,
            phone=command.phone,
            company=command.company,
            category_id=command.category_id,
            status=command.status,
            notes=command.notes,
        )

        # 验证
        errors = CustomerValidationService.validate_customer(customer)
        if errors:
            return {"success": False, "error": errors[0], "code": 400}

        customer_id = self._customer_repo.create_customer(customer)
        return {"data": {"id": customer_id}, "message": "客户创建成功", "success": True}

    def handle_update(self, command: UpdateCustomerCommand) -> dict[str, Any]:
        """处理更新客户"""
        # 检查客户存在
        existing = self._customer_repo.get_customer(command.customer_id)
        if not existing:
            return {"success": False, "error": "客户不存在", "code": 404}

        # 构建更新数据
        data: dict[str, Any] = {}
        if command.name is not None:
            data["name"] = command.name
        if command.email is not None:
            data["email"] = command.email
        if command.phone is not None:
            data["phone"] = command.phone
        if command.company is not None:
            data["company"] = command.company
        if command.category_id is not None:
            data["category_id"] = command.category_id
        if command.status is not None:
            data["status"] = command.status
        if command.notes is not None:
            data["notes"] = command.notes

        # 验证更新后的数据
        updated = Customer(
            id=existing.id,
            name=data.get("name", existing.name),
            email=data.get("email", existing.email),
            phone=data.get("phone", existing.phone),
            company=data.get("company", existing.company),
            category_id=data.get("category_id", existing.category_id),
            status=data.get("status", existing.status),
            notes=data.get("notes", existing.notes),
            created_at=existing.created_at,
        )
        errors = CustomerValidationService.validate_customer(updated)
        if errors:
            return {"success": False, "error": errors[0], "code": 400}

        self._customer_repo.update_customer(command.customer_id, data)
        return {"message": "客户更新成功", "success": True}

    def handle_delete(self, command: DeleteCustomerCommand) -> dict[str, Any]:
        """处理删除客户"""
        existing = self._customer_repo.get_customer(command.customer_id)
        if not existing:
            return {"success": False, "error": "客户不存在", "code": 404}

        self._customer_repo.delete_customer(command.customer_id)
        return {"message": "客户删除成功", "success": True}

    def handle_enable(self, command: EnableCustomerCommand) -> dict[str, Any]:
        """处理启用客户"""
        existing = self._customer_repo.get_customer(command.customer_id)
        if not existing:
            return {"success": False, "error": "客户不存在", "code": 404}

        existing.enable()
        self._customer_repo.update_customer(command.customer_id, {"status": "active"})
        return {"message": "客户已启用", "success": True}

    def handle_disable(self, command: DisableCustomerCommand) -> dict[str, Any]:
        """处理禁用客户"""
        existing = self._customer_repo.get_customer(command.customer_id)
        if not existing:
            return {"success": False, "error": "客户不存在", "code": 404}

        existing.disable()
        self._customer_repo.update_customer(command.customer_id, {"status": "inactive"})
        return {"message": "客户已禁用", "success": True}


class ContactCommandHandler:
    """联系人命令处理器"""

    def __init__(
        self,
        contact_repo: ContactRepository,
        customer_repo: CustomerRepository,
    ):
        self._contact_repo = contact_repo
        self._customer_repo = customer_repo

    def handle_create(self, command: CreateContactCommand) -> dict[str, Any]:
        """处理创建联系人"""
        # 验证客户存在
        customer = self._customer_repo.get_customer(command.customer_id)
        if not customer:
            return {"success": False, "error": "客户不存在", "code": 404}

        contact = Contact(
            customer_id=command.customer_id,
            name=command.name,
            position=command.position,
            email=command.email,
            phone=command.phone,
            is_primary=command.is_primary,
        )

        # 验证
        errors = CustomerValidationService.validate_contact(contact)
        if errors:
            return {"success": False, "error": errors[0], "code": 400}

        contact_id = self._contact_repo.create_contact(contact)

        # 如果是主要联系人，取消其他联系人的主要状态
        if contact.is_primary:
            self._update_other_primary_status(contact_id, command.customer_id)

        return {"data": {"id": contact_id}, "message": "联系人创建成功", "success": True}

    def handle_update(self, command: UpdateContactCommand) -> dict[str, Any]:
        """处理更新联系人"""
        existing = self._contact_repo.get_contact(command.contact_id)
        if not existing:
            return {"success": False, "error": "联系人不存在", "code": 404}

        # 构建更新数据
        data: dict[str, Any] = {}
        if command.name is not None:
            data["name"] = command.name
        if command.position is not None:
            data["position"] = command.position
        if command.email is not None:
            data["email"] = command.email
        if command.phone is not None:
            data["phone"] = command.phone
        if command.is_primary is not None:
            data["is_primary"] = command.is_primary

        self._contact_repo.update_contact(command.contact_id, data)

        # 如果设置为主要联系人，取消其他联系人的主要状态
        if data.get("is_primary"):
            self._update_other_primary_status(command.contact_id, existing.customer_id)

        return {"message": "联系人更新成功", "success": True}

    def handle_delete(self, command: DeleteContactCommand) -> dict[str, Any]:
        """处理删除联系人"""
        existing = self._contact_repo.get_contact(command.contact_id)
        if not existing:
            return {"success": False, "error": "联系人不存在", "code": 404}

        self._contact_repo.delete_contact(command.contact_id)
        return {"message": "联系人删除成功", "success": True}

    def handle_set_primary(self, command: SetPrimaryContactCommand) -> dict[str, Any]:
        """处理设置主要联系人"""
        contact = self._contact_repo.get_contact(command.contact_id)
        if not contact:
            return {"success": False, "error": "联系人不存在", "code": 404}

        if contact.customer_id != command.customer_id:
            return {"success": False, "error": "联系人不属于该客户", "code": 400}

        # 取消其他联系人的主要状态
        self._update_other_primary_status(command.contact_id, command.customer_id)

        # 设置当前联系人为主要联系人
        self._contact_repo.update_contact(command.contact_id, {"is_primary": True})
        return {"message": "已设置为主要联系人", "success": True}

    def _update_other_primary_status(self, current_contact_id: int, customer_id: int) -> None:
        """取消其他联系人的主要状态"""
        contacts = self._contact_repo.list_contacts(customer_id=customer_id)
        for contact in contacts:
            if contact.id != current_contact_id and contact.is_primary:
                self._contact_repo.update_contact(contact.id, {"is_primary": False})


class CategoryCommandHandler:
    """客户分类命令处理器"""

    def __init__(
        self,
        category_repo: CustomerCategoryRepository,
        customer_repo: CustomerRepository,
    ):
        self._category_repo = category_repo
        self._customer_repo = customer_repo

    def handle_create(self, command: CreateCategoryCommand) -> dict[str, Any]:
        """处理创建分类"""
        category = CustomerCategory(
            name=command.name,
            description=command.description,
            color=command.color,
        )

        # 验证
        errors = CustomerValidationService.validate_category(category)
        if errors:
            return {"success": False, "error": errors[0], "code": 400}

        category_id = self._category_repo.create_category(category)
        return {"data": {"id": category_id}, "message": "分类创建成功", "success": True}

    def handle_update(self, command: UpdateCategoryCommand) -> dict[str, Any]:
        """处理更新分类"""
        existing = self._category_repo.get_category(command.category_id)
        if not existing:
            return {"success": False, "error": "分类不存在", "code": 404}

        # 构建更新数据
        data: dict[str, Any] = {}
        if command.name is not None:
            data["name"] = command.name
        if command.description is not None:
            data["description"] = command.description
        if command.color is not None:
            data["color"] = command.color

        # 验证更新后的数据
        updated = CustomerCategory(
            id=existing.id,
            name=data.get("name", existing.name),
            description=data.get("description", existing.description),
            color=data.get("color", existing.color),
            created_at=existing.created_at,
        )
        errors = CustomerValidationService.validate_category(updated)
        if errors:
            return {"success": False, "error": errors[0], "code": 400}

        self._category_repo.update_category(command.category_id, data)
        return {"message": "分类更新成功", "success": True}

    def handle_delete(self, command: DeleteCategoryCommand) -> dict[str, Any]:
        """处理删除分类"""
        existing = self._category_repo.get_category(command.category_id)
        if not existing:
            return {"success": False, "error": "分类不存在", "code": 404}

        # 检查是否有客户使用此分类
        customers = self._customer_repo.get_customers_by_category(command.category_id)
        can_delete, message = CustomerDomainService.can_delete_category(command.category_id, customers)
        if not can_delete:
            return {"success": False, "error": message, "code": 400}

        self._category_repo.delete_category(command.category_id)
        return {"message": "分类删除成功", "success": True}
