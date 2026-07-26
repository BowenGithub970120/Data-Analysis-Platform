"""
量化告警规则评估引擎
====================
支持 10+ 种指标的阈值条件评估。

Author: AI Assistant
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# ── 支持的指标说明 ──────────────────────────────────────────────────────────────
SUPPORTED_METRICS = {
    "total_return": {"label": "总收益率", "unit": "%"},
    "annual_return": {"label": "年化收益率", "unit": "%"},
    "max_drawdown": {"label": "最大回撤", "unit": "%"},
    "sharpe_ratio": {"label": "夏普比率", "unit": ""},
    "calmar_ratio": {"label": "卡玛比率", "unit": ""},
    "sortino_ratio": {"label": "索提诺比率", "unit": ""},
    "volatility": {"label": "年化波动率", "unit": "%"},
    "win_rate": {"label": "胜率", "unit": "%"},
    "daily_return": {"label": "单日收益率", "unit": "%"},
    "drawdown_duration": {"label": "回撤持续天数", "unit": "天"},
    "var_95": {"label": "95% VaR", "unit": "%"},
    "cvar_95": {"label": "95% CVaR", "unit": "%"},
    "alpha": {"label": "Alpha", "unit": "%"},
    "beta": {"label": "Beta", "unit": ""},
    "information_ratio": {"label": "信息比率", "unit": ""},
}

# ── 支持的运算符 ────────────────────────────────────────────────────────────────
OPERATORS = {
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
}


class RuleEvaluator:
    """告警规则评估器。"""

    @staticmethod
    def evaluate(rule: dict, current_value: float) -> bool:
        """
        评估一条规则是否被触发。

        :param rule: 规则字典，包含 operator 和 threshold 字段
        :param current_value: 当前指标值
        :return: 是否触发
        """
        operator = rule.get("operator", ">")
        threshold = float(rule.get("threshold", 0))

        op_fn = OPERATORS.get(operator)
        if op_fn is None:
            logger.warning("未知运算符: %s", operator)
            return False

        try:
            return op_fn(current_value, threshold)
        except (TypeError, ValueError) as e:
            logger.warning("规则评估失败: %s", e)
            return False

    @staticmethod
    def build_alert_message(rule: dict, current_value: float) -> str:
        """生成告警通知消息。"""
        metric_info = SUPPORTED_METRICS.get(rule.get("metric", ""), {})
        metric_label = metric_info.get("label", rule.get("metric", "未知指标"))
        unit = metric_info.get("unit", "")
        operator = rule.get("operator", ">")
        threshold = rule.get("threshold", 0)

        return (
            f"【量化告警】{rule.get('name', '告警规则')} 已触发\n"
            f"指标: {metric_label}\n"
            f"当前值: {current_value:.4f}{unit}\n"
            f"触发条件: {operator} {threshold}{unit}"
        )

    @staticmethod
    def get_supported_metrics() -> list[dict]:
        """返回所有支持的指标列表（用于前端下拉）。"""
        return [{"key": k, "label": v["label"], "unit": v["unit"]} for k, v in SUPPORTED_METRICS.items()]
