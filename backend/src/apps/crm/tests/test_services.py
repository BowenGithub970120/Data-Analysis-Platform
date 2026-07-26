"""CRM Domain Services Tests"""

from backend.src.apps.crm.domain.entities import Contact, Customer, CustomerCategory
from backend.src.apps.crm.domain.services import (
    CustomerDomainService,
    CustomerValidationService,
)


class TestCustomerValidationService:
    """CustomerValidationService 测试"""

    def test_validate_customer_valid(self):
        """测试验证有效的客户"""
        customer = Customer(
            name="张三",
            email="zhangsan@example.com",
            phone="13800138000",
            status="active",
        )

        errors = CustomerValidationService.validate_customer(customer)
        assert errors == []

    def test_validate_customer_empty_name(self):
        """测试验证客户名称为空"""
        customer = Customer(name="")

        errors = CustomerValidationService.validate_customer(customer)
        assert len(errors) > 0
        assert any("名称" in e for e in errors)

    def test_validate_customer_invalid_email(self):
        """测试验证客户邮箱格式不正确"""
        customer = Customer(
            name="张三",
            email="invalid-email",
        )

        errors = CustomerValidationService.validate_customer(customer)
        assert len(errors) > 0
        assert any("邮箱" in e for e in errors)

    def test_validate_customer_invalid_phone(self):
        """测试验证客户电话格式不正确"""
        customer = Customer(
            name="张三",
            phone="abc123",
        )

        errors = CustomerValidationService.validate_customer(customer)
        assert len(errors) > 0
        assert any("电话" in e for e in errors)

    def test_validate_customer_invalid_status(self):
        """测试验证客户状态不正确"""
        customer = Customer(
            name="张三",
            status="invalid",
        )

        errors = CustomerValidationService.validate_customer(customer)
        assert len(errors) > 0
        assert any("状态" in e for e in errors)

    def test_validate_customer_valid_status_inactive(self):
        """测试验证客户状态为 inactive 有效"""
        customer = Customer(
            name="张三",
            status="inactive",
        )

        errors = CustomerValidationService.validate_customer(customer)
        assert errors == []

    def test_validate_customer_multiple_errors(self):
        """测试验证客户多个错误"""
        customer = Customer(
            name="",
            email="invalid",
            phone="abc",
            status="unknown",
        )

        errors = CustomerValidationService.validate_customer(customer)
        assert len(errors) >= 3


class TestContactValidationService:
    """Contact 验证测试"""

    def test_validate_contact_valid(self):
        """测试验证有效的联系人"""
        contact = Contact(
            customer_id=1,
            name="李四",
            email="lisi@example.com",
        )

        errors = CustomerValidationService.validate_contact(contact)
        assert errors == []

    def test_validate_contact_empty_name(self):
        """测试验证联系人姓名为空"""
        contact = Contact(
            customer_id=1,
            name="",
        )

        errors = CustomerValidationService.validate_contact(contact)
        assert len(errors) > 0
        assert any("姓名" in e for e in errors)

    def test_validate_contact_invalid_customer_id(self):
        """测试验证联系人关联无效客户"""
        contact = Contact(
            customer_id=0,
            name="李四",
        )

        errors = CustomerValidationService.validate_contact(contact)
        assert len(errors) > 0
        assert any("客户" in e for e in errors)

    def test_validate_contact_negative_customer_id(self):
        """测试验证联系人关联负数客户ID"""
        contact = Contact(
            customer_id=-1,
            name="李四",
        )

        errors = CustomerValidationService.validate_contact(contact)
        assert len(errors) > 0
        assert any("客户" in e for e in errors)

    def test_validate_contact_invalid_email(self):
        """测试验证联系人邮箱格式不正确"""
        contact = Contact(
            customer_id=1,
            name="李四",
            email="no-at-sign",
        )

        errors = CustomerValidationService.validate_contact(contact)
        assert len(errors) > 0
        assert any("邮箱" in e for e in errors)


class TestCategoryValidationService:
    """CustomerCategory 验证测试"""

    def test_validate_category_valid(self):
        """测试验证有效的客户分类"""
        category = CustomerCategory(
            name="VIP客户",
            color="#FF0000",
        )

        errors = CustomerValidationService.validate_category(category)
        assert errors == []

    def test_validate_category_empty_name(self):
        """测试验证分类名称为空"""
        category = CustomerCategory(name="")

        errors = CustomerValidationService.validate_category(category)
        assert len(errors) > 0
        assert any("名称" in e for e in errors)

    def test_validate_category_invalid_color(self):
        """测试验证分类颜色格式不正确"""
        category = CustomerCategory(
            name="VIP客户",
            color="red",
        )

        errors = CustomerValidationService.validate_category(category)
        assert len(errors) > 0
        assert any("颜色" in e for e in errors)


class TestCustomerDomainService:
    """CustomerDomainService 测试"""

    def test_can_delete_category_empty(self):
        """测试分类下没有客户时可以删除"""
        can_delete, message = CustomerDomainService.can_delete_category(1, [])

        assert can_delete is True
        assert message == ""

    def test_can_delete_category_with_customers(self):
        """测试分类下有客户时不可删除"""
        customers = [
            Customer(id=1, name="客户1", category_id=1),
            Customer(id=2, name="客户2", category_id=1),
        ]

        can_delete, message = CustomerDomainService.can_delete_category(1, customers)

        assert can_delete is False
        assert "2" in message
        assert "无法删除" in message

    def test_get_primary_contact_with_primary(self):
        """测试获取主要联系人（存在时）"""
        contacts = [
            Contact(id=1, customer_id=1, name="联系人1", is_primary=False),
            Contact(id=2, customer_id=1, name="联系人2", is_primary=True),
            Contact(id=3, customer_id=1, name="联系人3", is_primary=False),
        ]

        primary = CustomerDomainService.get_primary_contact(contacts)

        assert primary is not None
        assert primary.id == 2
        assert primary.name == "联系人2"

    def test_get_primary_contact_without_primary(self):
        """测试获取主要联系人（不存在时）"""
        contacts = [
            Contact(id=1, customer_id=1, name="联系人1", is_primary=False),
            Contact(id=2, customer_id=1, name="联系人2", is_primary=False),
        ]

        primary = CustomerDomainService.get_primary_contact(contacts)

        assert primary is None

    def test_get_primary_contact_empty_list(self):
        """测试获取主要联系人（空列表）"""
        primary = CustomerDomainService.get_primary_contact([])

        assert primary is None

    def test_can_deactivate_customer_active(self):
        """测试可以停用活跃客户"""
        customer = Customer(id=1, name="张三", status="active")

        can_deactivate, message = CustomerDomainService.can_deactivate_customer(customer, [])

        assert can_deactivate is True
        assert message == ""

    def test_can_deactivate_customer_inactive(self):
        """测试已停用的客户无法再次停用"""
        customer = Customer(id=1, name="张三", status="inactive")

        can_deactivate, message = CustomerDomainService.can_deactivate_customer(customer, [])

        assert can_deactivate is False
        assert "已经" in message
