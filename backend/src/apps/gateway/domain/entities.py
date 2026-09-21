"""Gateway 领域层 — 过渡骨架（跑通后可清理）。

真实网关连接逻辑在 trading app 的 infrastructure.gateway_service，
此处仅声明轻量实体以补全 standard 四层结构。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class GatewayConnection:
    """网关连接快照（过渡骨架，无业务副作用）。"""

    host: str
    port: int
    status: str = "unknown"
    connected_at: datetime | None = field(default=None)

    def __post_init__(self) -> None:
        if self.connected_at is None:
            self.connected_at = datetime.now()

    def is_connected(self) -> bool:
        """连接是否处于活跃状态。"""
        return self.status == "connected"
