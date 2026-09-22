"""
Alert 分层架构测试
==================
覆盖 Model / Repository / Service 三层。

运行: python -m pytest backend/tests/test_alert_layers.py -v
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from backend.src.shared.schemas.alert import (
    AlertEventCreate,
    AlertRuleCreate,
    AlertRuleResponse,
    AlertRuleUpdate,
    ChannelSettings,
    ChannelSettingsUpdate,
    ChannelTestRequest,
    RuleTestPayload,
)

# ── Model 层测试 ─────────────────────────────────────────────────────────────


class TestAlertModels:
    """Alert Pydantic Model 层测试。"""

    def test_alert_rule_create(self):
        """AlertRuleCreate 必填字段校验。"""
        rule = AlertRuleCreate(
            name="测试规则",
            metric="max_drawdown",
            operator=">",
            threshold=-0.1,
        )
        assert rule.name == "测试规则"
        assert rule.metric == "max_drawdown"
        assert rule.operator == ">"
        assert rule.threshold == -0.1
        assert rule.frequency == "realtime"
        assert rule.channels == ["email"]
        assert rule.enabled is True
        assert rule.description is None

    def test_alert_rule_create_all_fields(self):
        """AlertRuleCreate 全字段创建。"""
        rule = AlertRuleCreate(
            name="完整规则",
            metric="sharpe_ratio",
            operator="<",
            threshold=1.0,
            frequency="daily",
            channels=["email", "wechat"],
            channel_config={"smtp_to": "test@example.com"},
            enabled=False,
            description="描述文字",
        )
        assert rule.frequency == "daily"
        assert rule.channels == ["email", "wechat"]
        assert rule.enabled is False
        assert rule.channel_config == {"smtp_to": "test@example.com"}

    def test_alert_rule_update_partial(self):
        """AlertRuleUpdate 部分字段更新。"""
        update = AlertRuleUpdate(threshold=-0.05, enabled=False)
        assert update.name is None
        assert update.threshold == -0.05
        assert update.enabled is False

    def test_alert_rule_response(self):
        """AlertRuleResponse 响应模型。"""
        resp = AlertRuleResponse(
            id="rule-001",
            name="响应规则",
            metric="total_return",
            operator=">",
            threshold=0.1,
            frequency="daily",
            channels=["email"],
            channel_config={},
            enabled=True,
            description="",
            trigger_count=5,
            last_triggered="2026-05-15T10:00:00",
            created_at="2026-05-01T00:00:00",
            updated_at="2026-05-15T00:00:00",
        )
        assert resp.id == "rule-001"
        assert resp.trigger_count == 5

    def test_alert_event_create(self):
        """AlertEventCreate 事件创建。"""
        event = AlertEventCreate(
            rule_id="rule-001",
            severity="warning",
            message="测试告警",
            payload={"current_value": -0.15, "threshold": -0.1},
        )
        assert event.rule_id == "rule-001"
        assert event.severity == "warning"
        assert event.payload["current_value"] == -0.15

    def test_channel_settings(self):
        """ChannelSettings 渠道配置模型。"""
        settings = ChannelSettings(
            smtp_host="smtp.qq.com",
            smtp_port=587,
            smtp_user="test@qq.com",
            smtp_pass_set=True,
            wechat_webhook="https://qyapi.weixin.qq.com/...",
        )
        assert settings.smtp_host == "smtp.qq.com"
        assert settings.smtp_pass_set is True

    def test_channel_settings_update(self):
        """ChannelSettingsUpdate 部分更新。"""
        update = ChannelSettingsUpdate(smtp_host="smtp.gmail.com")
        assert update.smtp_host == "smtp.gmail.com"
        assert update.smtp_port is None

    def test_rule_test_payload(self):
        """RuleTestPayload 测试载荷。"""
        payload = RuleTestPayload(current_value=-0.2)
        assert payload.current_value == -0.2

    def test_channel_test_request(self):
        """ChannelTestRequest 渠道测试请求。"""
        req = ChannelTestRequest(
            channel="email",
            smtp_host="smtp.qq.com",
            smtp_port=587,
            smtp_user="test@qq.com",
            smtp_pass="password",
        )
        assert req.channel == "email"


# ── Repository 层测试 ────────────────────────────────────────────────────────


class TestAlertRepository:
    """AlertRepository 层测试（mock SessionLocal）。"""

    @pytest.fixture
    def mock_session(self):
        """Mock SQLAlchemy SessionLocal。"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock:
            session = MagicMock()
            mock.return_value.__enter__ = MagicMock(return_value=session)
            mock.return_value.__exit__ = MagicMock(return_value=False)
            yield session

    def test_normalize_rule_from_dict_condition_string(self):
        """normalize_rule 处理 condition JSON 字符串。"""
        import json

        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        # Mock ORM-like object with attributes
        class MockRule:
            def __init__(self):
                self.id = "rule-test"
                self.name = "测试"
                self.condition = json.dumps({"metric": "sharpe_ratio", "operator": "<", "threshold": 1.0})
                self.rule_type = "sharpe_ratio"
                self.is_active = 1
                self.trigger_count = 3
                self.last_triggered = "2026-05-15"
                self.created_at = "2026-05-01"
                self.updated_at = "2026-05-15"

        result = normalize_rule(MockRule())
        assert result["id"] == "rule-test"
        assert result["metric"] == "sharpe_ratio"
        assert result["operator"] == "<"
        assert result["threshold"] == 1.0
        assert result["enabled"] is True
        assert result["trigger_count"] == 3

    def test_normalize_rule_with_invalid_condition(self):
        """normalize_rule 处理无效 JSON。"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        rule_dict = {
            "id": "rule-invalid",
            "name": "无效",
            "condition": "not-json",
            "rule_type": "test",
            "is_active": 0,
        }
        result = normalize_rule(rule_dict)
        # 无效JSON时，metric 回退到 rule_type，threshold 回退到 0.0
        assert result["metric"] == "test"
        assert result["threshold"] == 0.0


# ── Service 层测试 ───────────────────────────────────────────────────────────


class TestAlertService:
    """AlertService 层测试。"""

    @pytest.fixture
    def service(self):
        """创建 AlertService（mock repository）。"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        svc = AlertService()
        svc._repo = MagicMock()
        return svc

    def test_list_rules(self, service):
        """list_rules 返回正确结构。"""
        service._repo.list_rules.return_value = [
            {"id": "r1", "name": "规则1", "metric": "sharpe", "enabled": True},
            {"id": "r2", "name": "规则2", "metric": "dd", "enabled": False},
        ]
        result = service.list_rules("user-001")
        assert result["ok"] is True
        assert result["total"] == 2
        assert len(result["data"]) == 2

    def test_create_rule_invalid_operator(self, service):
        """create_rule 拒绝无效运算符。"""
        result = service.create_rule(
            "user-001",
            {
                "name": "无效",
                "metric": "sharpe",
                "operator": "invalid",
                "threshold": 1.0,
            },
        )
        assert result["ok"] is False
        assert "不支持的运算符" in result["error"]

    def test_create_rule_success(self, service):
        """create_rule 成功创建。"""
        service._repo.create_rule.return_value = {
            "id": "new-rule",
            "name": "新规则",
            "metric": "sharpe",
            "enabled": True,
        }
        result = service.create_rule(
            "user-001",
            {
                "name": "新规则",
                "metric": "sharpe",
                "operator": ">",
                "threshold": 1.0,
            },
        )
        assert result["ok"] is True
        assert result["data"]["id"] == "new-rule"

    def test_delete_rule_not_found(self, service):
        """delete_rule 规则不存在。"""
        service._repo.delete_rule.return_value = False
        result = service.delete_rule("user-001", "nonexistent")
        assert result["ok"] is False
        assert "不存在" in result["error"]

    def test_delete_rule_success(self, service):
        """delete_rule 成功删除。"""
        service._repo.delete_rule.return_value = True
        result = service.delete_rule("user-001", "rule-001")
        assert result["ok"] is True
        assert result["deleted_id"] == "rule-001"

    def test_toggle_rule_success(self, service):
        """toggle_rule 切换状态。"""
        mock_rule = MagicMock()
        mock_rule.is_active = 0
        service._repo.toggle_rule.return_value = mock_rule
        result = service.toggle_rule("user-001", "rule-001")
        assert result["ok"] is True
        assert result["enabled"] is False

    def test_get_history_empty(self, service):
        """get_history 空结果。"""
        service._repo.get_history.return_value = ([], 0)
        result = service.get_history("user-001")
        assert result["ok"] is True
        assert result["data"] == []
        assert result["total"] == 0

    def test_get_supported_metrics(self, service):
        """get_supported_metrics 返回指标列表。"""
        with patch("backend.src.apps.monitor.infrastructure.alert_service.RuleEvaluator") as mock_evaluator:
            mock_evaluator.get_supported_metrics.return_value = [
                {"key": "sharpe_ratio", "label": "夏普比率"},
            ]
            result = service.get_supported_metrics()
            assert result["ok"] is True
            assert len(result["data"]) > 0

    def test_update_channel_settings_no_fields(self, service):
        """update_channel_settings 空请求。"""
        result = service.update_channel_settings({})
        assert result["ok"] is False
        assert "没有需要更新的字段" in result["error"]

    def test_test_channel_settings_email_missing(self, service):
        """test_channel_settings 邮件缺少凭证。"""
        result = service.test_channel_settings({"channel": "email"})
        assert result["ok"] is True
        assert result["results"][0]["channel"] == "email"
        assert result["results"][0]["ok"] is False
        assert "请配置" in result["results"][0]["message"]

    def test_test_channel_settings_wechat_missing(self, service):
        """test_channel_settings 企业微信缺少 webhook。"""
        result = service.test_channel_settings({"channel": "wechat"})
        assert result["ok"] is True
        assert result["results"][0]["channel"] == "wechat"
        assert result["results"][0]["ok"] is False

    def test_test_channel_settings_sms_not_implemented(self, service):
        """test_channel_settings SMS 未实现。"""
        result = service.test_channel_settings({"channel": "sms", "sms_api_url": "http://test.com"})
        assert result["ok"] is True
        assert result["results"][0]["channel"] == "sms"
        assert result["results"][0]["ok"] is False
        assert "暂未实现" in result["results"][0]["message"]
