"""策略研究上下文 - 领域实体"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class StrategyStatus(Enum):
    """
    策略生命周期状态机

    状态转换图:
        DRAFT → BACKTESTING → PASS → PAPER → LIVE_READY
                  ↓ FAIL       ↓       ↓
                DRAFT       DRAFT   DRAFT
          ↑__________________|

        ACTIVE ↔ PAUSED → ARCHIVED
    """

    DRAFT = "draft"  # 草稿（初始状态）
    BACKTESTING = "backtesting"  # 回测中
    PASS = "pass"  # 回测通过
    FAIL = "fail"  # 回测失败
    PAPER = "paper"  # 模拟交易
    LIVE_READY = "live_ready"  # 实盘就绪
    ACTIVE = "active"  # 实盘运行中
    PAUSED = "paused"  # 实盘暂停
    ARCHIVED = "archived"  # 已归档

    @classmethod
    def from_raw(cls, value: str | None) -> "StrategyStatus":
        """把任意来源的状态字符串归一到本状态机（**宽松**：未知值降级为 DRAFT）。

        背景（2026-11-02）
        ------------------
        历史上前端自造过三个状态词并写进了 DB（``import_library_strategies.py``
        的 ``SYSTEM_STATUS = "ready_for_backtest"`` 造成 121 条存量脏数据），
        它们**不在本状态机内**，落在任何迁移表的允许来源之外 → 策略被永久
        锁死，``/promote`` 必然 400。

        这里做一次显式归一，把历史词折叠到语义等价的后端状态：

        - ``ready_for_backtest`` / ``ready`` → ``DRAFT``（尚未回测的草稿）
        - ``backtest_passed`` → ``PASS``
        - ``backtest_failed`` → ``FAIL``
        - ``testing`` → ``BACKTESTING``

        未知值一律降级为 ``DRAFT``（宁可当作草稿重新走一遍，也不让策略卡死）。

        ⚠️ 本方法用于**读取**路径。写入路径请用 :meth:`parse_strict` ——
        写入时把未知值静默降级为 DRAFT 会**篡改**策略的真实生命周期
        （例如一个正在实盘的策略被无声地打回草稿）。
        """
        parsed = cls.parse_strict(value)
        return parsed if parsed is not None else cls.DRAFT

    @classmethod
    def parse_strict(cls, value: str | None) -> "StrategyStatus | None":
        """严格解析：未知值返回 ``None``（而不是降级为 DRAFT）。

        用于**写入**路径：非法状态应当被拒绝（422），而不是悄悄改写。
        """
        if not value:
            return None
        raw = str(value).strip()
        for member in cls:
            if member.value == raw:
                return member
        return _STATUS_ALIASES.get(raw)

    @property
    def can_backtest(self) -> bool:
        """是否可以发起回测"""
        return self in (StrategyStatus.DRAFT, StrategyStatus.FAIL)

    @property
    def can_paper(self) -> bool:
        """是否可以进入模拟交易"""
        return self == StrategyStatus.PASS

    @property
    def can_live(self) -> bool:
        """是否可以进入实盘"""
        return self == StrategyStatus.LIVE_READY

    @property
    def is_live(self) -> bool:
        """是否处于实盘状态"""
        return self in (StrategyStatus.ACTIVE, StrategyStatus.PAUSED)

    @property
    def is_terminal(self) -> bool:
        """是否为终态"""
        return self == StrategyStatus.ARCHIVED

    @property
    def is_mature(self) -> bool:
        """是否达到实盘成熟度（可用于实盘门槛校验）"""
        return self in (StrategyStatus.ACTIVE, StrategyStatus.LIVE_READY, StrategyStatus.PAPER)


#: 历史状态词 → 本状态机的等价状态（见 ``StrategyStatus.from_raw`` 的说明）。
#: 在类定义之后填充，因为值需要引用类成员。
_STATUS_ALIASES: dict[str, StrategyStatus] = {
    "ready_for_backtest": StrategyStatus.DRAFT,
    "ready": StrategyStatus.DRAFT,
    "backtest_passed": StrategyStatus.PASS,
    "backtest_failed": StrategyStatus.FAIL,
    "testing": StrategyStatus.BACKTESTING,
}

#: 公开别名表（供 schema 层的校验错误信息使用）。
LEGACY_STATUS_ALIASES: dict[str, StrategyStatus] = dict(_STATUS_ALIASES)


class StrategyType(Enum):
    """策略类型"""

    TREND_FOLLOWING = "trend_following"  # 趋势跟踪
    MEAN_REVERSION = "mean_reversion"  # 均值回归
    ARBITRAGE = "arbitrage"  # 套利
    SCALPING = "scalping"  # 高频
    COMPOSITE = "composite"  # 复合


@dataclass
class Strategy:
    """
    策略实体 (Aggregate Root)

    Attributes:
        id: 策略唯一标识
        name: 策略名称
        code: 策略代码/内容
        strategy_type: 策略类型
        market_type: 市场类型 (stock/future/option)
        parameters: 策略参数配置
        status: 策略状态
        created_at: 创建时间
        updated_at: 更新时间
        created_by: 创建人
    """

    id: int | None = None
    name: str = ""
    code: str = ""
    strategy_type: StrategyType = StrategyType.TREND_FOLLOWING
    market_type: str = "stock"
    parameters: dict[str, Any] = field(default_factory=dict)
    status: StrategyStatus = StrategyStatus.DRAFT
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    created_by: int | None = None

    def start_backtest(self) -> None:
        """开始回测"""
        if not self.status.can_backtest:
            raise ValueError(f"当前状态 {self.status.value} 不允许开始回测")
        self.status = StrategyStatus.BACKTESTING
        self.updated_at = datetime.now()

    def pass_backtest(self, metrics: dict[str, Any] | None = None) -> None:
        """回测通过"""
        if self.status != StrategyStatus.BACKTESTING:
            raise ValueError(f"当前状态 {self.status.value} 不允许标记为通过")
        self.status = StrategyStatus.PASS
        if metrics:
            self.parameters = {**self.parameters, "backtest_metrics": metrics}
        self.updated_at = datetime.now()

    def fail_backtest(self, reason: str = "") -> None:
        """回测失败"""
        if self.status != StrategyStatus.BACKTESTING:
            raise ValueError(f"当前状态 {self.status.value} 不允许标记为失败")
        self.status = StrategyStatus.FAIL
        self.parameters = {**self.parameters, "fail_reason": reason}
        self.updated_at = datetime.now()

    def start_paper(self) -> None:
        """开始模拟交易"""
        if not self.status.can_paper:
            raise ValueError(f"当前状态 {self.status.value} 不允许开始模拟交易")
        self.status = StrategyStatus.PAPER
        self.updated_at = datetime.now()

    def ready_for_live(self) -> None:
        """标记为实盘就绪"""
        if self.status != StrategyStatus.PAPER:
            raise ValueError(f"当前状态 {self.status.value} 不允许标记为实盘就绪")
        self.status = StrategyStatus.LIVE_READY
        self.updated_at = datetime.now()

    def activate(self) -> None:
        """激活策略（进入实盘）"""
        if not self.status.can_live:
            raise ValueError(f"当前状态 {self.status.value} 不允许激活实盘")
        self.status = StrategyStatus.ACTIVE
        self.updated_at = datetime.now()

    def pause(self) -> None:
        """暂停策略"""
        if self.status != StrategyStatus.ACTIVE:
            raise ValueError(f"当前状态 {self.status.value} 不允许暂停")
        self.status = StrategyStatus.PAUSED
        self.updated_at = datetime.now()

    def resume(self) -> None:
        """恢复策略"""
        if self.status != StrategyStatus.PAUSED:
            raise ValueError(f"当前状态 {self.status.value} 不允许恢复")
        self.status = StrategyStatus.ACTIVE
        self.updated_at = datetime.now()

    def archive(self) -> None:
        """归档策略"""
        if not self.status.is_terminal:
            self.status = StrategyStatus.ARCHIVED
            self.updated_at = datetime.now()

    def update_parameters(self, parameters: dict[str, Any]) -> None:
        """更新策略参数"""
        self.parameters = parameters
        self.updated_at = datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "code": self.code,
            "strategy_type": self.strategy_type.value,
            "market_type": self.market_type,
            "parameters": self.parameters,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "created_by": self.created_by,
        }


@dataclass
class Factor:
    """
    因子实体

    Attributes:
        id: 因子唯一标识
        name: 因子名称
        category: 因子类别 (alpha/market/risk)
        expression: 因子表达式
        description: 因子描述
    """

    id: int | None = None
    name: str = ""
    category: str = "alpha"
    expression: str = ""
    description: str = ""
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "expression": self.expression,
            "description": self.description,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class Signal:
    """
    信号实体

    Attributes:
        id: 信号唯一标识
        strategy_id: 关联策略ID
        stock_code: 股票代码
        signal_type: 信号类型 (buy/sell/hold)
        strength: 信号强度 (0-1)
        price: 参考价格
        timestamp: 信号时间
    """

    id: int | None = None
    strategy_id: int = 0
    stock_code: str = ""
    signal_type: str = "hold"  # buy, sell, hold
    strength: float = 0.5
    price: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "strategy_id": self.strategy_id,
            "stock_code": self.stock_code,
            "signal_type": self.signal_type,
            "strength": self.strength,
            "price": self.price,
            "timestamp": self.timestamp.isoformat(),
        }
