"""CRM 客户管理上下文 - 值对象"""

from dataclasses import dataclass
from typing import Any

from backend.src.shared.core.masking import mask_email, mask_phone


@dataclass(frozen=True)
class ContactInfo:
    """
    联系信息值对象

    封装客户的联系信息，包括电话、邮箱、传真等。
    """

    phone: str = ""
    email: str = ""
    fax: str = ""
    website: str = ""

    def __post_init__(self) -> None:
        """验证联系信息"""
        if self.email and "@" not in self.email:
            raise ValueError("Invalid email format")

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "phone": self.phone,
            "email": self.email,
            "fax": self.fax,
            "website": self.website,
        }

    def __str__(self) -> str:
        """字符串表示（脱敏输出，防止 PII 泄露到日志）"""
        parts = []
        if self.phone:
            parts.append(f"Phone: {mask_phone(self.phone)}")
        if self.email:
            parts.append(f"Email: {mask_email(self.email)}")
        return ", ".join(parts) if parts else "No contact info"


@dataclass(frozen=True)
class CustomerAddress:
    """
    客户地址值对象

    封装客户的地址信息。
    """

    street: str = ""
    city: str = ""
    state: str = ""
    country: str = ""
    postal_code: str = ""
    address_type: str = "billing"  # billing, shipping, both

    def __post_init__(self) -> None:
        """验证地址信息"""
        valid_types = {"billing", "shipping", "both"}
        if self.address_type not in valid_types:
            raise ValueError(f"address_type must be one of {valid_types}")

    @property
    def full_address(self) -> str:
        """获取完整地址"""
        parts = [
            self.street,
            self.city,
            self.state,
            self.postal_code,
            self.country,
        ]
        return ", ".join(filter(None, parts))

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "street": self.street,
            "city": self.city,
            "state": self.state,
            "country": self.country,
            "postalCode": self.postal_code,
            "addressType": self.address_type,
            "fullAddress": self.full_address,
        }

    def __str__(self) -> str:
        """字符串表示"""
        return self.full_address
