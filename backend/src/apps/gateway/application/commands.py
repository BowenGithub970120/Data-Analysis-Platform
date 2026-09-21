"""Gateway 应用层 — CQRS 命令（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ConnectGatewayCommand:
    """连接网关命令。"""

    host: str
    port: int


@dataclass
class DisconnectGatewayCommand:
    """断开网关命令。"""
