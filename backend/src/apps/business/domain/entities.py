"""经营分析上下文 - 领域实体"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class BusinessRecord:
    """
    业务记录聚合根

    代表一笔完整的利润分析业务记录。

    Attributes:
        id: 记录ID
        user_id: 用户ID
        user_email: 用户邮箱
        user_name: 用户名称
        business_data: 业务数据（包含采购、销售、税费等）
        create_time: 创建时间
        update_time: 更新时间
    """

    id: int | None = None
    user_id: str = ""
    user_email: str = ""
    user_name: str = ""
    business_data: dict[str, Any] = field(default_factory=dict)
    create_time: datetime = field(default_factory=datetime.now)
    update_time: datetime = field(default_factory=datetime.now)

    def update_data(self, data: dict[str, Any]) -> None:
        """更新业务数据"""
        self.business_data = data
        self.update_time = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "userId": self.user_id,
            "userEmail": self.user_email,
            "userName": self.user_name,
            "businessData": self.business_data,
            "createTime": self.create_time.isoformat(),
            "updateTime": self.update_time.isoformat(),
        }


@dataclass
class Draft:
    """
    草稿值对象

    存储用户未提交的利润分析草稿。
    """

    user_id: str
    email: str
    draft_data: dict[str, Any]
    current_step: int = 0
    update_time: datetime = field(default_factory=datetime.now)

    def update(self, data: dict[str, Any], step: int) -> None:
        """更新草稿"""
        self.draft_data = data
        self.current_step = step
        self.update_time = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "userId": self.user_id,
            "email": self.email,
            "draftData": self.draft_data,
            "currentStep": self.current_step,
            "updateTime": self.update_time.isoformat(),
        }


@dataclass
class BreakEvenScenario:
    """
    盈亏平衡方案聚合根

    代表一组盈亏平衡计算参数及其结果。
    """

    id: str = ""
    user_id: str = ""
    name: str = ""
    params: dict[str, Any] = field(default_factory=dict)
    results: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def update_params(self, params: dict[str, Any]) -> None:
        """更新参数"""
        self.params = params
        self.updated_at = datetime.now()

    def save_results(self, results: dict[str, Any]) -> None:
        """保存计算结果"""
        self.results = results
        self.updated_at = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "userId": self.user_id,
            "name": self.name,
            "params": self.params,
            "results": self.results,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }
