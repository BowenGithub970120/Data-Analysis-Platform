"""CRM Domain Entity Tests"""

import pytest

from backend.src.apps.crm.domain.entities import Contact, Customer, CustomerCategory
from backend.src.apps.crm.domain.value_objects import ContactInfo, CustomerAddress


class TestCustomer:
    """Customer 聚合根测试"""

    def test_create_customer(self):
        """测试创建客户"""
        customer = Customer(
            name="张三",
            email="zhangsan@example.com",
            phone="13800138000",
            company="示例公司",
            category_id=1,
            status="active",
            notes="重要客户",
        )

        assert customer.name == "张三"
        assert customer.email == "zhangsan@example.com"
        assert customer.phone == "13800138000"
        assert customer.company == "示例公司"
        assert customer.category_id == 1
        assert customer.status == "active"
        assert customer.id is None

    def test_enable_customer(self):
        """测试启用客户"""
        customer = Customer(
            name="张三",
            status="inactive",
        )

        customer.enable()

        assert customer.status == "active"
        assert customer.is_active() is True

    def test_disable_customer(self):
        """测试禁用客户"""
        customer = Customer(
            name="张三",
            status="active",
        )

        customer.disable()

        assert customer.status == "inactive"
        assert customer.is_active() is False

    def test_is_active(self):
        """测试检查客户是否启用"""
        active_customer = Customer(name="客户1", status="active")
        inactive_customer = Customer(name="客户2", status="inactive")

        assert active_customer.is_active() is True
        assert inactive_customer.is_active() is False

    def test_update_info(self):
        """测试更新客户信息"""
        customer = Customer(
            name="张三",
            email="old@example.com",
            phone="13800138000",
        )

        original_time = customer.updated_at

        # 稍微等待一下确保时间不同
        import time

        time.sleep(0.01)

        customer.update_info(
            name="李四",
            email="new@example.com",
            company="新公司",
        )

        assert customer.name == "李四"
        assert customer.email == "new@example.com"
        assert customer.company == "新公司"
        assert customer.updated_at > original_time

    def test_assign_category(self):
        """测试分配客户分类"""
        customer = Customer(name="张三")

        customer.assign_category(2)

        assert customer.category_id == 2

    def test_to_dict(self):
        """测试转换为字典"""
        customer = Customer(
            id=1,
            name="张三",
            email="zhangsan@example.com",
            phone="13800138000",
            company="示例公司",
            category_id=1,
            status="active",
            notes="重要客户",
        )

        result = customer.to_dict()

        assert result["id"] == 1
        assert result["name"] == "张三"
        assert result["email"] == "zhangsan@example.com"
        assert result["phone"] == "13800138000"
        assert result["company"] == "示例公司"
        assert result["categoryId"] == 1
        assert result["status"] == "active"
        assert result["notes"] == "重要客户"
        assert "createdAt" in result
        assert "updatedAt" in result


class TestContact:
    """Contact 实体测试"""

    def test_create_contact(self):
        """测试创建联系人"""
        contact = Contact(
            customer_id=1,
            name="李四",
            position="经理",
            email="lisi@example.com",
            phone="13900139000",
            is_primary=True,
        )

        assert contact.customer_id == 1
        assert contact.name == "李四"
        assert contact.position == "经理"
        assert contact.email == "lisi@example.com"
        assert contact.is_primary is True
        assert contact.id is None

    def test_set_as_primary(self):
        """测试设置为主要联系人"""
        contact = Contact(
            customer_id=1,
            name="李四",
            is_primary=False,
        )

        contact.set_as_primary()

        assert contact.is_primary is True

    def test_unset_primary(self):
        """测试取消主要联系人"""
        contact = Contact(
            customer_id=1,
            name="李四",
            is_primary=True,
        )

        contact.unset_primary()

        assert contact.is_primary is False

    def test_update_info(self):
        """测试更新联系人信息"""
        contact = Contact(
            customer_id=1,
            name="李四",
            position="员工",
            email="old@example.com",
        )

        original_time = contact.updated_at

        import time

        time.sleep(0.01)

        contact.update_info(
            name="李四更新",
            position="经理",
            email="new@example.com",
        )

        assert contact.name == "李四更新"
        assert contact.position == "经理"
        assert contact.email == "new@example.com"
        assert contact.updated_at > original_time

    def test_to_dict(self):
        """测试转换为字典"""
        contact = Contact(
            id=1,
            customer_id=1,
            name="李四",
            position="经理",
            email="lisi@example.com",
            phone="13900139000",
            is_primary=True,
        )

        result = contact.to_dict()

        assert result["id"] == 1
        assert result["customerId"] == 1
        assert result["name"] == "李四"
        assert result["position"] == "经理"
        assert result["email"] == "lisi@example.com"
        assert result["isPrimary"] is True
        assert "createdAt" in result
        assert "updatedAt" in result


class TestCustomerCategory:
    """CustomerCategory 实体测试"""

    def test_create_category(self):
        """测试创建客户分类"""
        category = CustomerCategory(
            name="VIP客户",
            description="重要客户分类",
            color="#FF0000",
        )

        assert category.name == "VIP客户"
        assert category.description == "重要客户分类"
        assert category.color == "#FF0000"
        assert category.id is None

    def test_update_info(self):
        """测试更新分类信息"""
        category = CustomerCategory(
            name="普通客户",
            description="",
            color="#000000",
        )

        import time

        time.sleep(0.01)

        category.update_info(
            name="VIP客户",
            description="重要客户",
            color="#FF0000",
        )

        assert category.name == "VIP客户"
        assert category.description == "重要客户"
        assert category.color == "#FF0000"

    def test_to_dict(self):
        """测试转换为字典"""
        category = CustomerCategory(
            id=1,
            name="VIP客户",
            description="重要客户分类",
            color="#FF0000",
        )

        result = category.to_dict()

        assert result["id"] == 1
        assert result["name"] == "VIP客户"
        assert result["description"] == "重要客户分类"
        assert result["color"] == "#FF0000"
        assert "createdAt" in result
        assert "updatedAt" in result


class TestValueObjects:
    """值对象测试"""

    def test_contact_info_creation(self):
        """测试创建联系信息值对象"""
        contact_info = ContactInfo(
            phone="13800138000",
            email="test@example.com",
            fax="010-12345678",
            website="https://example.com",
        )

        assert contact_info.phone == "13800138000"
        assert contact_info.email == "test@example.com"
        assert contact_info.fax == "010-12345678"
        assert contact_info.website == "https://example.com"

    def test_contact_info_validation(self):
        """测试联系信息验证"""
        with pytest.raises(ValueError, match="Invalid email format"):
            ContactInfo(email="invalid-email")

    def test_contact_info_to_dict(self):
        """测试联系信息转换为字典"""
        contact_info = ContactInfo(
            phone="13800138000",
            email="test@example.com",
        )

        result = contact_info.to_dict()

        assert result["phone"] == "13800138000"
        assert result["email"] == "test@example.com"

    def test_contact_info_str(self):
        """测试联系信息字符串表示"""
        info1 = ContactInfo(phone="13800138000", email="test@example.com")
        info2 = ContactInfo()

        assert "Phone" in str(info1)
        assert "Email" in str(info1)
        assert str(info2) == "No contact info"

    def test_customer_address_creation(self):
        """测试创建客户地址值对象"""
        address = CustomerAddress(
            street="中山路100号",
            city="北京",
            state="北京市",
            country="中国",
            postal_code="100000",
            address_type="billing",
        )

        assert address.street == "中山路100号"
        assert address.city == "北京"
        assert address.country == "中国"
        assert address.address_type == "billing"

    def test_customer_address_validation(self):
        """测试客户地址验证"""
        with pytest.raises(ValueError):
            CustomerAddress(address_type="invalid")

    def test_customer_address_full_address(self):
        """测试获取完整地址"""
        address = CustomerAddress(
            street="中山路100号",
            city="北京",
            state="北京市",
            country="中国",
            postal_code="100000",
        )

        full_addr = address.full_address

        assert "中山路100号" in full_addr
        assert "北京" in full_addr
        assert "中国" in full_addr

    def test_customer_address_to_dict(self):
        """测试客户地址转换为字典"""
        address = CustomerAddress(
            street="中山路100号",
            city="北京",
            country="中国",
            address_type="shipping",
        )

        result = address.to_dict()

        assert result["street"] == "中山路100号"
        assert result["city"] == "北京"
        assert result["addressType"] == "shipping"
        assert "fullAddress" in result

    def test_customer_address_str(self):
        """测试客户地址字符串表示"""
        address = CustomerAddress(
            street="中山路100号",
            city="北京",
        )

        assert "中山路100号" in str(address)
        assert "北京" in str(address)
