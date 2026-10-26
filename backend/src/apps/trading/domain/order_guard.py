"""
下单守门（ADR-056 决策 1/3/5 的纯领域逻辑）
============================================

把"能不能下这一单"的所有判定集中到一处，**不依赖数据库、不依赖交易所**——
便于单测，也便于将来把守门复用到其它执行通道。

设计原则：**fail-closed**。任何"不确定"（限额未配置、确认位缺失、规则拒绝）
一律拒绝，而不是放行。理由：实盘请求的代价不对称——误拦一单只是错过机会，
误放一单是真金白银。

检查顺序（短路，先便宜后昂贵）：
1. 幂等键 ``biz_req_no`` 必填（决策 4）
2. 数量必须为正
3. **实盘账户**必须携带显式确认位 ``live_ack``（决策 1）
4. **实盘账户**必须配置限额：``max_order_amount`` 与 ``max_daily_amount``
   缺失或 ≤0 → 拒绝（决策 3；"未配置"不等于"不限制"）
5. 下单时风控规则（决策 2，由 risk_rule_store 提供判定结果）
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GuardDecision:
    """守门判定结果"""

    allowed: bool
    code: str = ""
    reason: str = ""

    def __bool__(self) -> bool:  # pragma: no cover - 便利方法
        return self.allowed


def guard_order(
    *,
    is_live: bool,
    payload: dict,
    amount: float,
    account_limits: dict | None = None,
    today_order_count: int = 0,
    today_order_amount: float = 0.0,
    risk_blocked: bool = False,
    risk_reason: str = "",
    risk_rule_id: str | None = None,
) -> GuardDecision:
    """执行下单前置检查（fail-closed）。"""
    limits = account_limits or {}

    biz_req_no = str(payload.get("biz_req_no") or "").strip()
    if not biz_req_no:
        return GuardDecision(
            False,
            "missing_biz_req_no",
            "缺少幂等键 biz_req_no：实盘下单必须携带业务请求号（重复提交将被拒绝，不会重复下单）",
        )

    if amount <= 0:
        return GuardDecision(False, "invalid_amount", f"下单数量必须为正，当前 {amount}")

    if is_live:
        if payload.get("live_ack") is not True:
            return GuardDecision(
                False,
                "live_ack_required",
                "实盘下单必须显式确认（live_ack=true）；测试网下单不受此限制",
            )

        max_order_amount = limits.get("max_order_amount")
        if not isinstance(max_order_amount, (int, float)) or max_order_amount <= 0:
            return GuardDecision(
                False,
                "limit_not_configured",
                "实盘账户未配置单笔限额（max_order_amount）：限额必填，缺失即拒单",
            )
        if amount > float(max_order_amount):
            return GuardDecision(
                False,
                "exceeds_max_order_amount",
                f"单笔下单数量 {amount} 超过账户限额 {max_order_amount}",
            )

        max_daily_amount = limits.get("max_daily_amount")
        if not isinstance(max_daily_amount, (int, float)) or max_daily_amount <= 0:
            return GuardDecision(
                False,
                "limit_not_configured",
                "实盘账户未配置日累计限额（max_daily_amount）：限额必填，缺失即拒单",
            )
        if (today_order_amount + amount) > float(max_daily_amount):
            return GuardDecision(
                False,
                "exceeds_max_daily_amount",
                f"今日累计下单数量 {today_order_amount + amount} 超过日限额 {max_daily_amount}",
            )

    if risk_blocked:
        return GuardDecision(
            False,
            "risk_rule_blocked",
            f"风控规则拦截（{risk_rule_id or 'unknown'}）：{risk_reason}",
        )

    return GuardDecision(True)


def guard_gateway_order(
    *,
    order_value: float | None,
    max_single_order_value: float | None,
    max_daily_order_value: float | None,
    today_order_value: float = 0.0,
) -> GuardDecision:
    """Gateway（QMT / A股）委托守门（ADR-056 决策 7）。

    与 ``guard_order`` 同源的 fail-closed 判定，但适用于**第二条真钱路径**：
    Gateway 走 ``TradeAPI._place_order`` → ``xtquant.order_stock``（真实券商委托），
    历史实现**完全没有任何限额校验**——风控参数（``max_single_order_value`` 等）
    只在 ``AdvancedTradeAPI`` 里定义，而 gateway 走的是 ``TradeAPI``，
    两者互不相干（TradeAPI 不引用 advanced），于是"配了风控也拦不住单"。

    与交易所路径的差异：Gateway 的限额是**系统级参数**（``EasyXT.set_risk_params``），
    不是账户级配置，故由系统预置保守默认值（见 ``_default_risk_params``），
    用户可在界面上调低；这里只要求"限额必须存在且为正"。

    参数
    ----
    order_value:
        本笔委托金额。``None`` 表示**无法确定**（市价单取不到实时价）→ 拒绝。
    max_single_order_value / max_daily_order_value:
        限额。缺失或 ≤0 视为"未配置"→ 拒绝（未配置 ≠ 不限制）。
    today_order_value:
        当日已累计委托金额。
    """
    if order_value is None:
        return GuardDecision(
            False,
            "order_value_unknown",
            "无法确定委托金额（缺少限价且取不到实时价），拒绝下单",
        )

    value = float(order_value)
    if value <= 0:
        return GuardDecision(False, "invalid_order_value", f"委托金额必须为正，当前 {value}")

    if not isinstance(max_single_order_value, (int, float)) or max_single_order_value <= 0:
        return GuardDecision(
            False,
            "limit_not_configured",
            "未配置单笔委托限额（max_single_order_value）：限额必填，缺失即拒单",
        )
    if value > float(max_single_order_value):
        return GuardDecision(
            False,
            "exceeds_max_single_order_value",
            f"单笔委托金额 {value} 超过限额 {max_single_order_value}",
        )

    if not isinstance(max_daily_order_value, (int, float)) or max_daily_order_value <= 0:
        return GuardDecision(
            False,
            "limit_not_configured",
            "未配置日累计委托限额（max_daily_order_value）：限额必填，缺失即拒单",
        )
    if (float(today_order_value) + value) > float(max_daily_order_value):
        return GuardDecision(
            False,
            "exceeds_max_daily_order_value",
            f"当日累计委托金额 {float(today_order_value) + value} 超过日限额 {max_daily_order_value}",
        )

    return GuardDecision(True)
