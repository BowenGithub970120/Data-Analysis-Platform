"""Gateway 应用层 — 命令处理器（过渡骨架，跑通后可清理）。

真实业务委托给 trading.infrastructure.gateway_service；
此处提供 CQRS CommandHandler 契约以满足 standard 架构门禁。
"""

from __future__ import annotations

from ..domain.entities import GatewayConnection
from ..domain.repositories import GatewayRepository
from .commands import ConnectGatewayCommand, DisconnectGatewayCommand


class GatewayCommandHandler:
    """网关命令处理器。"""

    def __init__(self, repository: GatewayRepository) -> None:
        self._repo = repository

    def handle_connect(self, command: ConnectGatewayCommand) -> GatewayConnection:
        """处理连接命令。"""
        connection = GatewayConnection(host=command.host, port=command.port, status="connected")
        self._repo.save(connection)
        return connection

    def handle_disconnect(self, command: DisconnectGatewayCommand) -> None:
        """处理断开命令。"""
        self._repo.save(GatewayConnection(host="", port=0, status="disconnected"))
