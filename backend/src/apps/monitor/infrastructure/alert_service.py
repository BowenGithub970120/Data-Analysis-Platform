"""
Alert Service Layer
====================
Alert 业务域的服务层（Service），封装所有业务逻辑，依赖 Repository 层。

层级：Service 层
依赖：AlertRepository, backend.src.apps.monitor.infrastructure.alert_engine
"""

from __future__ import annotations

import logging

from backend.src.apps.monitor.infrastructure.alert_engine.rule_evaluator import RuleEvaluator
from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

logger = logging.getLogger(__name__)

# ── 有效运算符 ────────────────────────────────────────────────────────────────

_VALID_OPERATORS = {"<", "<=", ">", ">=", "==", "!="}


# ── Service 类 ────────────────────────────────────────────────────────────────


class AlertService:
    """Alert 业务逻辑编排层，依赖 AlertRepository。"""

    def __init__(self) -> None:
        self._repo = AlertRepository()

    # ── 规则操作 ─────────────────────────────────────────────────────────────

    def list_rules(self, user_id: str) -> dict:
        """获取用户所有告警规则。"""
        rules = self._repo.list_rules(user_id)
        return {"ok": True, "data": rules, "total": len(rules)}

    def create_rule(self, user_id: str, data: dict) -> dict:
        """创建新告警规则。"""
        operator = data.get("operator", ">")
        if operator not in _VALID_OPERATORS:
            return {"ok": False, "error": f"不支持的运算符: {operator}"}

        created = self._repo.create_rule(user_id, data)
        logger.info("创建告警规则: %s", created.get("name"))
        return {"ok": True, "data": created}

    def update_rule(self, user_id: str, rule_id: str, data: dict) -> dict:
        """更新告警规则。"""
        rule = self._repo.update_rule(rule_id, user_id, data)
        if not rule:
            return {"ok": False, "error": "规则不存在"}
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        return {"ok": True, "data": normalize_rule(rule)}

    def delete_rule(self, user_id: str, rule_id: str) -> dict:
        """删除告警规则。"""
        success = self._repo.delete_rule(rule_id, user_id)
        if not success:
            return {"ok": False, "error": "规则不存在"}
        return {"ok": True, "deleted_id": rule_id}

    def toggle_rule(self, user_id: str, rule_id: str) -> dict:
        """启用/禁用告警规则。"""
        rule = self._repo.toggle_rule(rule_id, user_id)
        if not rule:
            return {"ok": False, "error": "规则不存在"}
        return {"ok": True, "id": rule_id, "enabled": bool(rule.is_active)}

    # ── 历史操作 ─────────────────────────────────────────────────────────────

    def get_history(self, user_id: str, limit: int = 100, offset: int = 0) -> dict:
        """获取告警触发历史。"""
        events, total = self._repo.get_history(user_id, limit, offset)
        return {"ok": True, "data": events, "total": total}

    def add_history(self, user_id: str, data: dict) -> dict:
        """手动写入一条告警历史。"""
        result = self._repo.add_history(user_id, data)
        if result is None:
            return {"ok": False, "error": "规则不存在"}
        return {"ok": True, "data": result}

    def clear_history(self, user_id: str) -> dict:
        """清空告警历史。"""
        self._repo.clear_history(user_id)
        return {"ok": True, "message": "告警历史已清空"}

    # ── 指标与测试 ───────────────────────────────────────────────────────────

    def get_supported_metrics(self) -> dict:
        """获取所有支持的告警指标列表。"""
        return {"ok": True, "data": RuleEvaluator.get_supported_metrics()}

    def test_rule(self, user_id: str, rule_id: str, payload: dict) -> dict:
        """测试告警规则。"""
        rule_orm = self._repo.get_rule(rule_id, user_id)
        if not rule_orm:
            return {"ok": False, "error": "规则不存在"}

        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        normalized = normalize_rule(rule_orm)
        current_value = float(payload.get("current_value", 0))
        triggered = RuleEvaluator.evaluate(normalized, current_value)
        message = RuleEvaluator.build_alert_message(normalized, current_value) if triggered else None

        return {"ok": True, "triggered": triggered, "current_value": current_value, "message": message}

    # ── 渠道配置 ─────────────────────────────────────────────────────────────

    def get_channel_settings(self) -> dict:
        """获取通知渠道配置。"""
        return {"ok": True, "data": self._repo.get_channel_settings()}

    def update_channel_settings(self, data: dict) -> dict:
        """更新通知渠道配置。"""
        allowed = ["smtp_host", "smtp_port", "smtp_user", "smtp_from", "wechat_webhook", "sms_api_url", "smtp_pass"]
        filtered = {k: v for k, v in data.items() if k in allowed}
        if not filtered:
            return {"ok": False, "error": "没有需要更新的字段"}
        updated = self._repo.update_channel_settings(filtered)
        return {"ok": True, "data": updated}

    def test_channel_settings(self, data: dict) -> dict:
        """测试通知渠道连通性。"""
        channel = data.get("channel", "")
        results = []

        if channel in ("email", "all"):
            results.append(self._test_email(data))
        if channel in ("wechat", "all"):
            results.append(self._test_wechat(data))
        if channel == "sms":
            results.append(self._test_sms(data))

        return {"ok": True, "channel": channel, "results": results}

    def _test_email(self, data: dict) -> dict:
        """测试邮件发送。"""
        smtp_host = data.get("smtp_host", "smtp.qq.com")
        smtp_port = int(data.get("smtp_port", 587))
        smtp_user = data.get("smtp_user", "")
        smtp_pass = data.get("smtp_pass", "")

        if not smtp_user or not smtp_pass:
            return {"channel": "email", "ok": False, "message": "请配置 SMTP 用户名和密码"}

        try:
            import smtplib
            from email.mime.multipart import MIMEMultipart
            from email.mime.text import MIMEText

            msg = MIMEMultipart()
            msg["From"] = smtp_user
            msg["To"] = smtp_user
            msg["Subject"] = "[测试] 牛肉信息系统告警通知"
            msg.attach(MIMEText("这是一封测试邮件，收到此邮件说明 SMTP 配置正常。", "plain", "utf-8"))
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            return {"channel": "email", "ok": True, "message": "邮件发送成功"}
        except Exception as e:
            return {"channel": "email", "ok": False, "message": f"邮件发送失败: {e}"}

    def _test_wechat(self, data: dict) -> dict:
        """测试企业微信 webhook。"""
        webhook = data.get("wechat_webhook", "")
        if not webhook:
            return {"channel": "wechat", "ok": False, "message": "请配置企业微信 webhook 地址"}

        try:
            import requests as _req

            r = _req.post(
                webhook,
                json={
                    "msgtype": "text",
                    "text": {"content": "这是一条测试消息，收到此消息说明企业微信 webhook 配置正常。"},
                },
                timeout=10,
            )
            if r.status_code == 200:
                return {"channel": "wechat", "ok": True, "message": "企业微信消息发送成功"}
            return {"channel": "wechat", "ok": False, "message": f"企业微信返回错误: {r.status_code}"}
        except Exception as e:
            return {"channel": "wechat", "ok": False, "message": f"企业微信发送失败: {e}"}

    def _test_sms(self, data: dict) -> dict:
        """测试 SMS（预留接口）。"""
        sms_url = data.get("sms_api_url", "")
        if not sms_url:
            return {"channel": "sms", "ok": False, "message": "请配置 SMS API 地址"}
        return {"channel": "sms", "ok": False, "message": "SMS 测试功能暂未实现，请联系管理员"}


# ── 全局 Service 实例（用于依赖注入）────────────────────────────────────────


_alert_service: AlertService | None = None


def get_alert_service() -> AlertService:
    """AlertService 单例（用于 FastAPI 依赖注入）。"""
    global _alert_service
    if _alert_service is None:
        _alert_service = AlertService()
    return _alert_service


# ── 迁移辅助（保留向后兼容）─────────────────────────────────────────────────


def init_alert_db() -> None:
    """初始化量化告警数据（供 db_init.py 调用）。"""
    pass
