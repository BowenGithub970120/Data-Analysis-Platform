"""
Auto Strategy Deployment Pipeline
=================================
回测通过 → 模拟交易 → 实盘交易 的自动化流水线：
1. run_backtest: 单次回测（已有）
2. promote_to_paper: 写入模拟交易账户
3. promote_to_live: 写入实盘交易账户
4. rollback: 回滚到上一阶段

对标：Lean Cloud / QuantConnect Live
MVP 范围：策略 ID + 阶段状态机 + 审计日志
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class DeploymentStage(str, Enum):
    """策略部署阶段"""

    DRAFT = "draft"  # 草稿（仅回测）
    PAPER = "paper"  # 模拟交易
    LIVE = "live"  # 实盘
    RETIRED = "retired"  # 已退役


@dataclass
class DeploymentRecord:
    """部署记录"""

    strategy_id: str
    stage: DeploymentStage
    created_at: datetime
    updated_at: datetime
    backtest_metrics: dict[str, float] = field(default_factory=dict)
    paper_metrics: dict[str, float] = field(default_factory=dict)
    audit_log: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy_id": self.strategy_id,
            "stage": self.stage.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "backtest_metrics": self.backtest_metrics,
            "paper_metrics": self.paper_metrics,
            "audit_log": self.audit_log,
        }


# 阶段流转规则
ALLOWED_TRANSITIONS: dict[DeploymentStage, set[DeploymentStage]] = {
    DeploymentStage.DRAFT: {DeploymentStage.PAPER, DeploymentStage.RETIRED},
    DeploymentStage.PAPER: {DeploymentStage.LIVE, DeploymentStage.DRAFT, DeploymentStage.RETIRED},
    DeploymentStage.LIVE: {DeploymentStage.PAPER, DeploymentStage.RETIRED},
    DeploymentStage.RETIRED: set(),
}


# 晋级门槛（最小指标要求）
PROMOTION_CRITERIA = {
    DeploymentStage.PAPER: {"min_sharpe": 0.5, "min_total_return": 0.0, "max_drawdown": -0.3},
    DeploymentStage.LIVE: {"min_sharpe": 0.8, "min_total_return": 0.05, "max_drawdown": -0.2},
}


class DeploymentManager:
    """策略部署管理器（单例）"""

    def __init__(self) -> None:
        self._records: dict[str, DeploymentRecord] = {}

    def create(self, strategy_id: str, backtest_metrics: dict[str, float] | None = None) -> DeploymentRecord:
        """创建新部署记录（从 DRAFT 开始）"""
        if strategy_id in self._records:
            raise ValueError(f"Strategy {strategy_id} 已存在部署记录")

        now = datetime.now()
        record = DeploymentRecord(
            strategy_id=strategy_id,
            stage=DeploymentStage.DRAFT,
            created_at=now,
            updated_at=now,
            backtest_metrics=backtest_metrics or {},
        )
        record.audit_log.append(
            {
                "action": "create",
                "timestamp": now.isoformat(),
                "from_stage": None,
                "to_stage": DeploymentStage.DRAFT.value,
            }
        )
        self._records[strategy_id] = record
        logger.info("创建部署记录：%s @ %s", strategy_id, DeploymentStage.DRAFT.value)
        return record

    def get(self, strategy_id: str) -> DeploymentRecord | None:
        return self._records.get(strategy_id)

    def list_all(self) -> list[DeploymentRecord]:
        return list(self._records.values())

    def promote(
        self, strategy_id: str, target_stage: DeploymentStage, metrics: dict[str, float] | None = None
    ) -> DeploymentRecord:
        """
        晋级到目标阶段

        规则：
        1. 必须在 ALLOWED_TRANSITIONS 内
        2. 满足 PROMOTION_CRITERIA 指标门槛
        3. 记录审计日志
        """
        record = self.get(strategy_id)
        if record is None:
            raise ValueError(f"Strategy {strategy_id} 不存在")

        if target_stage not in ALLOWED_TRANSITIONS[record.stage]:
            raise ValueError(
                f"不允许从 {record.stage.value} 跳到 {target_stage.value}，"
                f"允许的转换: {[s.value for s in ALLOWED_TRANSITIONS[record.stage]]}"
            )

        if target_stage in PROMOTION_CRITERIA:
            check_metrics = metrics or (
                record.paper_metrics if record.stage == DeploymentStage.PAPER else record.backtest_metrics
            )
            criteria = PROMOTION_CRITERIA[target_stage]
            _check_promotion_criteria(check_metrics, criteria)

        from_stage = record.stage
        record.stage = target_stage
        record.updated_at = datetime.now()
        if metrics:
            if target_stage == DeploymentStage.PAPER:
                record.paper_metrics = metrics
            else:
                record.backtest_metrics.update(metrics)

        record.audit_log.append(
            {
                "action": "promote",
                "timestamp": record.updated_at.isoformat(),
                "from_stage": from_stage.value,
                "to_stage": target_stage.value,
                "metrics": metrics,
            }
        )

        logger.info("晋级：%s %s → %s", strategy_id, from_stage.value, target_stage.value)
        return record

    def rollback(self, strategy_id: str, reason: str = "") -> DeploymentRecord:
        """回滚到上一阶段"""
        record = self.get(strategy_id)
        if record is None:
            raise ValueError(f"Strategy {strategy_id} 不存在")

        if record.stage == DeploymentStage.DRAFT:
            raise ValueError("DRAFT 阶段无法回滚")

        # 找上一阶段
        previous = {
            DeploymentStage.PAPER: DeploymentStage.DRAFT,
            DeploymentStage.LIVE: DeploymentStage.PAPER,
            DeploymentStage.RETIRED: DeploymentStage.LIVE,
        }.get(record.stage)

        if previous is None:
            raise ValueError(f"无法从 {record.stage.value} 回滚")

        from_stage = record.stage
        record.stage = previous
        record.updated_at = datetime.now()
        record.audit_log.append(
            {
                "action": "rollback",
                "timestamp": record.updated_at.isoformat(),
                "from_stage": from_stage.value,
                "to_stage": previous.value,
                "reason": reason,
            }
        )

        logger.info("回滚：%s %s → %s（原因: %s）", strategy_id, from_stage.value, previous.value, reason)
        return record


def _check_promotion_criteria(metrics: dict[str, float], criteria: dict[str, float]) -> None:
    """检查是否满足晋级指标"""
    sharpe = metrics.get("sharpe", 0)
    total_return = metrics.get("total_return", 0)
    max_dd = metrics.get("max_drawdown", 0)

    if sharpe < criteria["min_sharpe"]:
        raise ValueError(f"夏普率 {sharpe} 低于门槛 {criteria['min_sharpe']}")
    if total_return < criteria["min_total_return"]:
        raise ValueError(f"总收益 {total_return} 低于门槛 {criteria['min_total_return']}")
    if max_dd < criteria["max_drawdown"]:
        raise ValueError(f"最大回撤 {max_dd} 超过门槛 {criteria['max_drawdown']}")


# 全局单例
_manager: DeploymentManager | None = None


def get_deployment_manager() -> DeploymentManager:
    global _manager
    if _manager is None:
        _manager = DeploymentManager()
    return _manager
