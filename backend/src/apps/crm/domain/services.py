"""CRM 客户管理上下文 - 领域服务"""

from ..domain.entities import Contact, Customer, CustomerCategory


class CustomerValidationService:
    """
    客户验证服务

    封装客户相关的业务规则验证逻辑。
    """

    @staticmethod
    def validate_customer(customer: Customer) -> list[str]:
        """
        验证客户实体

        Args:
            customer: 客户实体

        Returns:
            错误消息列表，空列表表示验证通过
        """
        errors = []

        if not customer.name or not customer.name.strip():
            errors.append("客户名称不能为空")

        if customer.email and "@" not in customer.email:
            errors.append("邮箱格式不正确")

        if customer.phone and not customer.phone.replace("-", "").replace(" ", "").isdigit():
            errors.append("电话格式不正确")

        valid_statuses = {"active", "inactive"}
        if customer.status not in valid_statuses:
            errors.append(f"状态必须是 {', '.join(valid_statuses)} 之一")

        return errors

    @staticmethod
    def validate_contact(contact: Contact) -> list[str]:
        """
        验证联系人实体

        Args:
            contact: 联系人实体

        Returns:
            错误消息列表，空列表表示验证通过
        """
        errors = []

        if not contact.name or not contact.name.strip():
            errors.append("联系人姓名不能为空")

        if contact.customer_id <= 0:
            errors.append("联系人必须关联有效的客户")

        if contact.email and "@" not in contact.email:
            errors.append("联系人邮箱格式不正确")

        return errors

    @staticmethod
    def validate_category(category: CustomerCategory) -> list[str]:
        """
        验证客户分类实体

        Args:
            category: 客户分类实体

        Returns:
            错误消息列表，空列表表示验证通过
        """
        errors = []

        if not category.name or not category.name.strip():
            errors.append("分类名称不能为空")

        if category.color and not category.color.startswith("#"):
            errors.append("颜色值必须以 # 开头")

        return errors


class CustomerDomainService:
    """
    客户领域服务

    处理跨实体的领域逻辑。
    """

    @staticmethod
    def can_delete_category(category_id: int, customers: list[Customer]) -> tuple[bool, str]:
        """
        检查分类是否可以被删除

        Args:
            category_id: 分类ID
            customers: 该分类下的客户列表

        Returns:
            (是否可以删除, 错误消息)
        """
        if customers:
            return False, f"分类下还有 {len(customers)} 个客户，无法删除"
        return True, ""

    @staticmethod
    def get_primary_contact(contacts: list[Contact]) -> Contact | None:
        """
        获取客户的主要联系人

        Args:
            contacts: 联系人列表

        Returns:
            主要联系人，如果没有则返回 None
        """
        for contact in contacts:
            if contact.is_primary:
                return contact
        return None

    @staticmethod
    def can_deactivate_customer(customer: Customer, contacts: list[Contact]) -> tuple[bool, str]:
        """
        检查客户是否可以被停用

        Args:
            customer: 客户实体
            contacts: 该客户的联系人列表

        Returns:
            (是否可以停用, 错误消息)
        """
        if not customer.is_active():
            return False, "客户已经是停用状态"

        # 可以在这里添加更多业务规则
        # 例如：检查是否有未完成的订单等

        return True, ""
