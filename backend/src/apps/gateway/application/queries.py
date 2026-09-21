"""Gateway 应用层 — CQRS 查询（过渡骨架，跑通后可清理）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class GetGatewayQuery:
    """查询当前网关连接。"""


@dataclass
class ListGatewayQueries:
    """历史网关连接查询。"""
