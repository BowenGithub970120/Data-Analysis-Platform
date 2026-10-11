"""交易上下文 - CQRS 命令"""

from dataclasses import dataclass, field


@dataclass
class CreateOrderCommand:
    """创建订单命令"""

    symbol: str
    side: str
    order_type: str
    quantity: int
    price: float = 0.0


@dataclass
class SubmitOrderCommand:
    """提交订单命令"""

    order_id: int


@dataclass
class CancelOrderCommand:
    """取消订单命令"""

    order_id: int


# ── 交易所账户命令 ──────────────────────────────────


@dataclass
class AddExchangeAccountCommand:
    """添加交易所账户命令"""

    user_id: str
    exchange_id: str
    api_key: str
    secret: str
    passphrase: str = ""
    label: str = ""
    is_testnet: bool = False
    config_json: str = "{}"


@dataclass
class DeleteExchangeAccountCommand:
    """删除交易所账户命令"""

    user_id: str
    account_id: str


@dataclass
class TestExchangeConnectionCommand:
    """测试交易所连接命令"""

    user_id: str
    account_id: str


@dataclass
class PlaceExchangeOrderCommand:
    """交易所下单命令"""

    user_id: str
    payload: dict = field(default_factory=dict)
