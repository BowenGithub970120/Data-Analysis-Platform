"""
Tests for AlertService
"""

from unittest.mock import MagicMock, patch

import pytest


class TestAlertServiceValidators:
    """Test AlertService validators"""

    def test_valid_operators(self):
        """Test valid operators constant"""
        from backend.src.apps.monitor.infrastructure.alert_service import _VALID_OPERATORS

        assert "<" in _VALID_OPERATORS
        assert "<=" in _VALID_OPERATORS
        assert ">" in _VALID_OPERATORS
        assert ">=" in _VALID_OPERATORS
        assert "==" in _VALID_OPERATORS
        assert "!=" in _VALID_OPERATORS


class TestAlertServiceWithMockedRepository:
    """Test AlertService with mocked repository"""

    @pytest.fixture
    def mock_repository(self):
        """Create a mock repository"""
        mock = MagicMock()
        mock.list_rules.return_value = []
        return mock

    def test_list_rules(self, mock_repository):
        """Test list_rules returns rules"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.list_rules.return_value = [{"id": "1", "name": "Rule 1"}, {"id": "2", "name": "Rule 2"}]
        service = AlertService()
        service._repo = mock_repository

        result = service.list_rules("user-1")

        assert result["ok"] is True
        assert result["total"] == 2

    def test_create_rule_success(self, mock_repository):
        """Test create_rule success"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.create_rule.return_value = {"id": "123", "name": "New Rule"}
        service = AlertService()
        service._repo = mock_repository

        result = service.create_rule("user-1", {"name": "New Rule", "operator": ">", "threshold": 100})

        assert result["ok"] is True
        assert "data" in result

    def test_create_rule_invalid_operator(self, mock_repository):
        """Test create_rule rejects invalid operator"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        service = AlertService()
        service._repo = mock_repository

        result = service.create_rule("user-1", {"name": "Bad Rule", "operator": "invalid"})

        assert result["ok"] is False
        assert "不支持的运算符" in result["error"]

    def test_update_rule_success(self, mock_repository):
        """Test update_rule success"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.update_rule.return_value = {"id": "123", "name": "Updated"}
        mock_repository.get_rule.return_value = {"id": "123", "name": "Original"}

        service = AlertService()
        service._repo = mock_repository

        with patch("backend.src.apps.monitor.infrastructure.alert_repository.normalize_rule") as mock_normalize:
            mock_normalize.return_value = {"id": "123", "name": "Updated"}

            result = service.update_rule("user-1", "123", {"name": "Updated"})

            assert result["ok"] is True

    def test_update_rule_not_found(self, mock_repository):
        """Test update_rule handles not found"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.update_rule.return_value = None
        service = AlertService()
        service._repo = mock_repository

        result = service.update_rule("user-1", "nonexistent", {})

        assert result["ok"] is False
        assert "规则不存在" in result["error"]

    def test_delete_rule_success(self, mock_repository):
        """Test delete_rule success"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.delete_rule.return_value = True
        service = AlertService()
        service._repo = mock_repository

        result = service.delete_rule("user-1", "123")

        assert result["ok"] is True
        assert result["deleted_id"] == "123"

    def test_delete_rule_not_found(self, mock_repository):
        """Test delete_rule handles not found"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.delete_rule.return_value = False
        service = AlertService()
        service._repo = mock_repository

        result = service.delete_rule("user-1", "nonexistent")

        assert result["ok"] is False
        assert "规则不存在" in result["error"]

    def test_toggle_rule_success(self, mock_repository):
        """Test toggle_rule success"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_rule = MagicMock()
        mock_rule.is_active = True
        mock_repository.toggle_rule.return_value = mock_rule
        service = AlertService()
        service._repo = mock_repository

        result = service.toggle_rule("user-1", "123")

        assert result["ok"] is True
        assert result["enabled"] is True

    def test_toggle_rule_not_found(self, mock_repository):
        """Test toggle_rule handles not found"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.toggle_rule.return_value = None
        service = AlertService()
        service._repo = mock_repository

        result = service.toggle_rule("user-1", "nonexistent")

        assert result["ok"] is False

    def test_get_history(self, mock_repository):
        """Test get_history returns events"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.get_history.return_value = ([{"id": "1", "event": "triggered"}], 10)
        service = AlertService()
        service._repo = mock_repository

        result = service.get_history("user-1")

        assert result["ok"] is True
        assert len(result["data"]) == 1
        assert result["total"] == 10

    def test_get_history_pagination(self, mock_repository):
        """Test get_history with pagination"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.get_history.return_value = ([], 0)
        service = AlertService()
        service._repo = mock_repository

        _ = service.get_history("user-1", limit=50, offset=10)

        mock_repository.get_history.assert_called_with("user-1", 50, 10)

    def test_add_history_success(self, mock_repository):
        """Test add_history success"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.add_history.return_value = {"id": "123", "event": "new"}
        service = AlertService()
        service._repo = mock_repository

        result = service.add_history("user-1", {"event": "new"})

        assert result["ok"] is True
        assert "data" in result

    def test_add_history_rule_not_found(self, mock_repository):
        """Test add_history handles rule not found"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.add_history.return_value = None
        service = AlertService()
        service._repo = mock_repository

        result = service.add_history("user-1", {})

        assert result["ok"] is False
        assert "规则不存在" in result["error"]

    def test_clear_history(self, mock_repository):
        """Test clear_history"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        service = AlertService()
        service._repo = mock_repository

        result = service.clear_history("user-1")

        assert result["ok"] is True
        assert "已清空" in result["message"]

    def test_get_supported_metrics(self):
        """Test get_supported_metrics"""
        from backend.src.apps.monitor.infrastructure.alert_engine.rule_evaluator import RuleEvaluator
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        with patch.object(RuleEvaluator, "get_supported_metrics", return_value=["cpu", "memory"]):
            service = AlertService()

            result = service.get_supported_metrics()

            assert result["ok"] is True
            assert "data" in result

    def test_test_rule_triggered(self):
        """Test test_rule when triggered"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_rule = MagicMock()
        mock_rule.is_active = True
        mock_repo = MagicMock()
        mock_repo.get_rule.return_value = mock_rule

        service = AlertService()
        service._repo = mock_repo

        with (
            patch("backend.src.apps.monitor.infrastructure.alert_repository.normalize_rule") as mock_normalize,
            patch(
                "backend.src.apps.monitor.infrastructure.alert_engine.rule_evaluator.RuleEvaluator.evaluate",
                return_value=True,
            ),
            patch(
                "backend.src.apps.monitor.infrastructure.alert_engine.rule_evaluator.RuleEvaluator.build_alert_message",
                return_value="Alert triggered",
            ),
        ):
            mock_normalize.return_value = {"name": "Test", "operator": ">", "threshold": 100}

            result = service.test_rule("user-1", "123", {"current_value": 150})

            assert result["ok"] is True
            assert result["triggered"] is True
            assert result["current_value"] == 150

    def test_test_rule_not_triggered(self):
        """Test test_rule when not triggered"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_rule = MagicMock()
        mock_repo = MagicMock()
        mock_repo.get_rule.return_value = mock_rule

        service = AlertService()
        service._repo = mock_repo

        with (
            patch("backend.src.apps.monitor.infrastructure.alert_repository.normalize_rule") as mock_normalize,
            patch(
                "backend.src.apps.monitor.infrastructure.alert_engine.rule_evaluator.RuleEvaluator.evaluate",
                return_value=False,
            ),
        ):
            mock_normalize.return_value = {"name": "Test"}

            result = service.test_rule("user-1", "123", {"current_value": 50})

            assert result["ok"] is True
            assert result["triggered"] is False
            assert result["message"] is None

    def test_test_rule_not_found(self, mock_repository):
        """Test test_rule handles rule not found"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.get_rule.return_value = None
        service = AlertService()
        service._repo = mock_repository

        result = service.test_rule("user-1", "nonexistent", {})

        assert result["ok"] is False
        assert "规则不存在" in result["error"]

    def test_get_channel_settings(self, mock_repository):
        """Test get_channel_settings"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.get_channel_settings.return_value = {"smtp_host": "smtp.example.com", "smtp_port": 587}
        service = AlertService()
        service._repo = mock_repository

        result = service.get_channel_settings()

        assert result["ok"] is True
        assert "data" in result

    def test_update_channel_settings_success(self, mock_repository):
        """Test update_channel_settings success"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        mock_repository.update_channel_settings.return_value = {"smtp_host": "new.host.com"}
        service = AlertService()
        service._repo = mock_repository

        result = service.update_channel_settings({"smtp_host": "new.host.com", "invalid_field": "ignored"})

        assert result["ok"] is True

    def test_update_channel_settings_empty(self, mock_repository):
        """Test update_channel_settings with no valid fields"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        service = AlertService()
        service._repo = mock_repository

        result = service.update_channel_settings({"invalid_field": "value"})

        assert result["ok"] is False
        assert "没有需要更新的字段" in result["error"]

    def test_test_channel_settings_email(self):
        """Test test_channel_settings with email"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        service = AlertService()

        # Test with missing credentials
        result = service.test_channel_settings({"channel": "email", "smtp_host": "smtp.example.com"})

        assert "ok" in str(result["results"][0])

    def test_test_channel_settings_wechat(self):
        """Test test_channel_settings with wechat"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        service = AlertService()

        # Test with missing webhook
        result = service.test_channel_settings({"channel": "wechat"})

        assert "ok" in str(result["results"][0])
        assert result["results"][0]["ok"] is False

    def test_test_channel_settings_sms(self):
        """Test test_channel_settings with sms"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        service = AlertService()

        # Test with missing URL - returns message asking to configure SMS API address
        result = service.test_channel_settings({"channel": "sms"})

        assert result["results"][0]["ok"] is False
        assert "请配置" in result["results"][0]["message"]

    def test_test_channel_settings_all(self):
        """Test test_channel_settings with all channels"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        service = AlertService()

        result = service.test_channel_settings({"channel": "all", "smtp_host": "smtp.example.com"})

        assert len(result["results"]) >= 2

    def test_test_email_missing_credentials(self):
        """Test _test_email with missing credentials"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        service = AlertService()

        result = service._test_email(
            {
                "smtp_host": "smtp.example.com",
                "smtp_port": 587,
                # missing smtp_user and smtp_pass
            }
        )

        assert result["ok"] is False
        assert "请配置" in result["message"]

    def test_test_wechat_missing_webhook(self):
        """Test _test_wechat with missing webhook"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        service = AlertService()

        result = service._test_wechat({})

        assert result["ok"] is False
        assert "请配置" in result["message"]

    def test_test_sms_missing_url(self):
        """Test _test_sms with missing URL"""
        from backend.src.apps.monitor.infrastructure.alert_service import AlertService

        service = AlertService()

        result = service._test_sms({})

        assert result["ok"] is False
        assert "请配置" in result["message"]


class TestAlertServiceSingleton:
    """Test singleton functionality"""

    def test_get_alert_service(self):
        """Test get_alert_service returns singleton"""
        # Reset singleton
        import backend.src.apps.monitor.infrastructure.alert_service as module
        from backend.src.apps.monitor.infrastructure.alert_service import get_alert_service

        module._alert_service = None

        service1 = get_alert_service()
        service2 = get_alert_service()

        assert service1 is service2
        assert isinstance(service1, module.AlertService)


class TestInitAlertDB:
    """Test init_alert_db function"""

    def test_init_alert_db(self):
        """Test init_alert_db is a no-op (migration already completed)"""
        from backend.src.apps.monitor.infrastructure.alert_service import init_alert_db

        # init_alert_db should not raise any error
        init_alert_db()
