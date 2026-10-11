"""交易上下文 - CQRS 查询"""

from dataclasses import dataclass


@dataclass
class GetOrderQuery:
    """获取订单查询"""

    order_id: int


@dataclass
class ListOrdersQuery:
    """获取订单列表查询"""

    symbol: str | None = None
    status: str | None = None


@dataclass
class GetPositionQuery:
    """获取持仓查询"""

    symbol: str


@dataclass
class ListPositionsQuery:
    """获取持仓列表查询"""

    pass


# ── 交易所账户查询 ──────────────────────────────────


@dataclass
class ListExchangeAccountsQuery:
    """查询交易所账户列表"""

    user_id: str


@dataclass
class GetExchangePositionsQuery:
    """查询交易所持仓"""

    user_id: str
    account_id: str
