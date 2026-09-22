"""
Unit tests for AlertService.

All external dependencies (AlertRepository, RuleEvaluator) are mocked.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from backend.src.apps.monitor.infrastructure.alert_service import _VALID_OPERATORS, AlertService, get_alert_service


@pytest.fixture()
def mock_repo():
    return MagicMock()


@pytest.fixture()
def svc(mock_repo):
    service = AlertService.__new__(AlertService)
    service._repo = mock_repo
    return service


# ── 规则操作 ──────────────────────────────────────────────────────────────


class TestListRules:
    def test_returns_rules_list(self, svc, mock_repo):
        mock_repo.list_rules.return_value = [{"id": "r1"}]
        result = svc.list_rules("user-1")
        assert result["ok"] is True
        assert result["total"] == 1
        assert result["data"][0]["id"] == "r1"

    def test_empty_rules(self, svc, mock_repo):
        mock_repo.list_rules.return_value = []
        result = svc.list_rules("user-x")
        assert result["total"] == 0


class TestCreateRule:
    def test_valid_operator_creates_rule(self, svc, mock_repo):
        mock_repo.create_rule.return_value = {"id": "new-r", "name": "test"}
        result = svc.create_rule("u1", {"name": "test", "operator": ">"})
        assert result["ok"] is True
        assert result["data"]["id"] == "new-r"

    def test_invalid_operator_returns_error(self, svc, mock_repo):
        result = svc.create_rule("u1", {"operator": "INVALID"})
        assert result["ok"] is False
        assert "不支持的运算符" in result["error"]
        mock_repo.create_rule.assert_not_called()

    @pytest.mark.parametrize("op", list(_VALID_OPERATORS))
    def test_all_valid_operators_pass(self, svc, mock_repo, op):
        mock_repo.create_rule.return_value = {"id": "x"}
        result = svc.create_rule("u1", {"operator": op})
        assert result["ok"] is True


class TestUpdateRule:
    def test_returns_updated_rule(self, svc, mock_repo):
        rule_orm = MagicMock()
        mock_repo.update_rule.return_value = rule_orm
        # normalize_rule is lazily imported inside the method; patch on the repo module
        with patch(
            "backend.src.apps.monitor.infrastructure.alert_repository.normalize_rule", return_value={"id": "r1"}
        ):
            result = svc.update_rule("u1", "r1", {"name": "updated"})
        assert result["ok"] is True

    def test_returns_error_when_not_found(self, svc, mock_repo):
        mock_repo.update_rule.return_value = None
        result = svc.update_rule("u1", "r99", {})
        assert result["ok"] is False
        assert "不存在" in result["error"]


class TestDeleteRule:
    def test_returns_deleted_id(self, svc, mock_repo):
        mock_repo.delete_rule.return_value = True
        result = svc.delete_rule("u1", "r1")
        assert result["ok"] is True
        assert result["deleted_id"] == "r1"

    def test_returns_error_when_not_found(self, svc, mock_repo):
        mock_repo.delete_rule.return_value = False
        result = svc.delete_rule("u1", "r99")
        assert result["ok"] is False


class TestToggleRule:
    def test_returns_new_active_state(self, svc, mock_repo):
        rule_orm = MagicMock()
        rule_orm.is_active = True
        mock_repo.toggle_rule.return_value = rule_orm
        result = svc.toggle_rule("u1", "r1")
        assert result["ok"] is True
        assert result["id"] == "r1"
        assert result["enabled"] is True

    def test_returns_error_when_not_found(self, svc, mock_repo):
        mock_repo.toggle_rule.return_value = None
        result = svc.toggle_rule("u1", "r99")
        assert result["ok"] is False


# ── 历史操作 ──────────────────────────────────────────────────────────────


class TestGetHistory:
    def test_returns_events_with_total(self, svc, mock_repo):
        mock_repo.get_history.return_value = ([{"id": "h1"}], 1)
        result = svc.get_history("u1", limit=10, offset=0)
        assert result["ok"] is True
        assert result["total"] == 1

    def test_default_params(self, svc, mock_repo):
        mock_repo.get_history.return_value = ([], 0)
        svc.get_history("u1")
        mock_repo.get_history.assert_called_once_with("u1", 100, 0)


class TestAddHistory:
    def test_delegates_to_repo(self, svc, mock_repo):
        mock_repo.add_history.return_value = {"id": "ev-1"}
        result = svc.add_history("u1", {"rule_id": "r1", "value": 100})
        assert result["ok"] is True


# ── 单规则测试 ────────────────────────────────────────────────────────────


class TestTestRule:
    def test_returns_error_when_rule_not_found(self, svc, mock_repo):
        mock_repo.get_rule.return_value = None
        result = svc.test_rule("u1", "r99", {"current_value": 100.0})
        assert result["ok"] is False
        assert "不存在" in result["error"]

    def test_evaluates_rule_without_trigger(self, svc, mock_repo):
        rule_orm = MagicMock()
        mock_repo.get_rule.return_value = rule_orm
        with patch(
            "backend.src.apps.monitor.infrastructure.alert_repository.normalize_rule",
            return_value={"id": "r1", "metric": "price", "operator": ">", "threshold": 500.0, "name": "test"},
        ):
            with patch(
                "backend.src.apps.monitor.infrastructure.alert_service.RuleEvaluator.evaluate", return_value=False
            ):
                result = svc.test_rule("u1", "r1", {"current_value": 10.0})
        assert result["ok"] is True
        assert result["triggered"] is False
        assert result["message"] is None


# ── 通知渠道 ──────────────────────────────────────────────────────────────


class TestGetChannelSettings:
    def test_returns_settings(self, svc, mock_repo):
        mock_repo.get_channel_settings.return_value = {"smtp_host": "smtp.qq.com"}
        result = svc.get_channel_settings()
        assert result["ok"] is True
        assert "data" in result


class TestUpdateChannelSettings:
    def test_updates_with_valid_fields(self, svc, mock_repo):
        mock_repo.update_channel_settings.return_value = {"smtp_host": "updated"}
        result = svc.update_channel_settings({"smtp_host": "new.smtp.com"})
        assert result["ok"] is True

    def test_empty_payload_returns_error(self, svc, mock_repo):
        # All fields not in allowed set => filtered dict is empty
        result = svc.update_channel_settings({"unknown_field": "x"})
        assert result["ok"] is False


class TestTestChannelSettings:
    def test_email_channel_no_credentials(self, svc, mock_repo):
        result = svc.test_channel_settings({"channel": "email"})
        assert result["ok"] is True
        assert len(result["results"]) == 1
        assert result["results"][0]["channel"] == "email"
        assert result["results"][0]["ok"] is False  # 没有配置用户名密码

    def test_wechat_no_webhook(self, svc, mock_repo):
        result = svc.test_channel_settings({"channel": "wechat"})
        assert result["results"][0]["channel"] == "wechat"
        assert result["results"][0]["ok"] is False

    def test_sms_no_url(self, svc, mock_repo):
        result = svc.test_channel_settings({"channel": "sms"})
        assert result["results"][0]["channel"] == "sms"
        assert result["results"][0]["ok"] is False

    def test_all_channel_triggers_all(self, svc, mock_repo):
        result = svc.test_channel_settings({"channel": "all"})
        channels = [r["channel"] for r in result["results"]]
        assert "email" in channels
        assert "wechat" in channels


# ── Singleton ─────────────────────────────────────────────────────────────


class TestGetAlertService:
    def test_returns_instance(self):
        import backend.src.apps.monitor.infrastructure.alert_service as mod

        mod._alert_service = None
        with patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository"):
            s = get_alert_service()
            assert isinstance(s, AlertService)
        mod._alert_service = None

    def test_singleton(self):
        import backend.src.apps.monitor.infrastructure.alert_service as mod

        mod._alert_service = None
        with patch("backend.src.apps.monitor.infrastructure.alert_service.AlertRepository"):
            s1 = get_alert_service()
            s2 = get_alert_service()
            assert s1 is s2
        mod._alert_service = None
