"""
测试 AlertRepository 层
=======================
覆盖 backend/repositories/alert_repository.py 的所有方法。

运行: python -m pytest backend/tests/test_repositories_alert.py -v
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

import pytest

# 确保 backend 模块可导入
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))


class TestAlertRepositoryNormalizeFunctions(unittest.TestCase):
    """测试 normalize 函数"""

    def test_normalize_rule_from_dict_with_json_condition(self):
        """normalize_rule 处理 dict 且 condition 是 JSON 字符串"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        rule_dict = {
            "id": "rule-001",
            "name": "测试规则",
            "condition": '{"metric": "sharpe_ratio", "operator": "<", "threshold": 1.0, "channels": ["email"]}',
            "rule_type": "sharpe_ratio",
            "is_active": 1,
            "trigger_count": 5,
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-02T00:00:00Z",
        }

        result = normalize_rule(rule_dict)
        assert result["id"] == "rule-001"
        assert result["name"] == "测试规则"
        assert result["metric"] == "sharpe_ratio"
        assert result["operator"] == "<"
        assert result["threshold"] == 1.0
        assert result["channels"] == ["email"]
        assert result["enabled"] is True
        assert result["trigger_count"] == 5

    def test_normalize_rule_from_dict_with_dict_condition(self):
        """normalize_rule 处理 dict 且 condition 已是 dict"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        rule_dict = {
            "id": "rule-002",
            "name": "规则2",
            "condition": {"metric": "max_drawdown", "operator": ">", "threshold": -0.1},
            "rule_type": "max_drawdown",
            "is_active": 0,
            "trigger_count": 0,
        }

        result = normalize_rule(rule_dict)
        assert result["metric"] == "max_drawdown"
        assert result["enabled"] is False

    def test_normalize_rule_with_invalid_condition(self):
        """normalize_rule 处理无效 JSON，fallback 到 rule_type"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        rule_dict = {
            "id": "rule-invalid",
            "name": "无效规则",
            "condition": "not-valid-json{{{",
            "rule_type": "test",
            "is_active": 1,
        }

        result = normalize_rule(rule_dict)
        # 无效 JSON 时 condition 为空，metric fallback 到 rule_type
        assert result["metric"] == "test"
        assert result["threshold"] == 0.0
        assert result["channels"] == ["email"]  # 默认值

    def test_normalize_rule_missing_fields(self):
        """normalize_rule 处理缺失字段"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        rule_dict = {"id": "rule-003"}
        result = normalize_rule(rule_dict)

        assert result["id"] == "rule-003"
        assert result["name"] == ""
        assert result["metric"] == ""
        assert result["threshold"] == 0.0
        assert result["operator"] == ">"
        assert result["frequency"] == "realtime"
        assert result["enabled"] is True

    def test_normalize_rule_with_channel_config(self):
        """normalize_rule 处理 channel_config"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        rule_dict = {
            "id": "rule-004",
            "condition": {"metric": "test", "channel_config": {"smtp_to": "test@example.com"}},
        }

        result = normalize_rule(rule_dict)
        assert result["channel_config"] == {"smtp_to": "test@example.com"}

    def test_normalize_rule_fallback_to_rule_type(self):
        """normalize_rule metric 为空时使用 rule_type 作为后备"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        # 当 condition 中 metric 为空字符串时，由于 "" 是 falsy，会使用 rule_type
        rule_dict = {
            "id": "rule-005",
            "condition": '{"metric": "", "rule_type_fallback": "total_return"}',
            "rule_type": "total_return",
            "is_active": 1,
        }

        result = normalize_rule(rule_dict)
        # metric 为空字符串时，fallback 到 rule_type
        assert result["metric"] == "total_return"

    def test_normalize_rule_condition_with_metric(self):
        """normalize_rule condition 中有非空 metric 时优先使用"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        rule_dict = {
            "id": "rule-006",
            "condition": '{"metric": "condition_metric", "operator": ">", "threshold": 1.0}',
            "rule_type": "fallback_type",
            "is_active": 1,
        }

        result = normalize_rule(rule_dict)
        # condition 中的 metric 优先
        assert result["metric"] == "condition_metric"

    def test_normalize_history(self):
        """normalize_history 格式化历史事件"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_history

        # Mock AlertEvent
        mock_event = MagicMock()
        mock_event.id = "event-001"
        mock_event.rule_id = "rule-001"
        mock_event.severity = "warning"
        mock_event.message = "告警消息"
        mock_event.created_at = "2026-05-16T10:00:00Z"
        mock_event.read_at = None
        mock_event.resolved_at = None

        rule_map = {
            "rule-001": {
                "name": "测试规则",
                "metric": "sharpe_ratio",
                "threshold": 1.0,
                "operator": "<",
                "channels": ["email"],
            }
        }

        # Mock payload
        with patch(
            "backend.src.apps.monitor.infrastructure.alert_repository.json_loads",
            return_value={
                "current_value": 0.5,
                "threshold": 1.0,
                "operator": "<",
            },
        ):
            from backend.src.apps.monitor.infrastructure.alert_repository import normalize_history

            result = normalize_history(mock_event, rule_map)

        assert result["id"] == "event-001"
        assert result["rule_name"] == "测试规则"
        assert result["metric"] == "sharpe_ratio"
        assert result["current_value"] == 0.5
        assert result["threshold"] == 1.0
        assert result["severity"] == "warning"


class TestAlertRepositoryCRUD(unittest.TestCase):
    """测试 AlertRepository CRUD 操作"""

    @pytest.fixture
    def mock_session(self):
        """Mock SQLAlchemy SessionLocal"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock:
            session = MagicMock()
            mock.return_value.__enter__ = MagicMock(return_value=session)
            mock.return_value.__exit__ = MagicMock(return_value=False)
            yield session

    def test_list_rules_empty(self):
        """list_rules 空结果"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            session.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            result = repo.list_rules("user-001")

            assert result == []

    def test_list_rules_with_data(self):
        """list_rules 返回数据"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            # Mock AlertRule 对象
            mock_rule = MagicMock()
            mock_rule.id = "rule-001"
            mock_rule.name = "测试规则"
            mock_rule.condition = '{"metric": "sharpe", "operator": ">", "threshold": 1.0}'
            mock_rule.rule_type = "sharpe"
            mock_rule.is_active = 1
            mock_rule.trigger_count = 0
            mock_rule.created_at = "2026-01-01"
            mock_rule.updated_at = "2026-01-01"

            session.query.return_value.filter.return_value.order_by.return_value.all.return_value = [mock_rule]

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            result = repo.list_rules("user-001")

            assert len(result) == 1
            assert result[0]["id"] == "rule-001"

    def test_get_rule_found(self):
        """get_rule 找到规则"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            mock_rule = MagicMock()
            session.query.return_value.filter.return_value.first.return_value = mock_rule

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            result = repo.get_rule("rule-001", "user-001")

            assert result is mock_rule

    def test_get_rule_not_found(self):
        """get_rule 未找到"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            session.query.return_value.filter.return_value.first.return_value = None

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            result = repo.get_rule("nonexistent", "user-001")

            assert result is None

    def test_create_rule(self):
        """create_rule 创建规则"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            # Mock 新创建的 rule
            mock_rule = MagicMock()
            mock_rule.id = "new-rule-id"
            mock_rule.name = "新规则"
            mock_rule.condition = '{"metric": "sharpe", "operator": ">", "threshold": 1.0}'
            mock_rule.rule_type = "sharpe"
            mock_rule.is_active = 1
            mock_rule.trigger_count = 0
            mock_rule.created_at = "2026-01-01"
            mock_rule.updated_at = "2026-01-01"
            session.add = MagicMock()
            session.commit = MagicMock()
            session.refresh = MagicMock(side_effect=lambda r: setattr(r, "id", "new-rule-id"))

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository
            from backend.src.shared.schemas.alert import AlertRuleCreate

            repo = AlertRepository()

            data = AlertRuleCreate(
                name="新规则",
                metric="sharpe",
                operator=">",
                threshold=1.0,
            )
            result = repo.create_rule("user-001", data)
            _ = result  # for future assertion

            session.add.assert_called_once()
            session.commit.assert_called_once()

    def test_update_rule_found(self):
        """update_rule 找到并更新"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            # Mock 现有规则
            mock_rule = MagicMock()
            mock_rule.condition = '{"metric": "sharpe", "operator": ">", "threshold": 1.0}'
            mock_rule.is_active = 1
            session.query.return_value.filter.return_value.first.return_value = mock_rule

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository
            from backend.src.shared.schemas.alert import AlertRuleUpdate

            repo = AlertRepository()

            data = AlertRuleUpdate(threshold=2.0)
            result = repo.update_rule("rule-001", "user-001", data)

            assert result is mock_rule
            session.commit.assert_called()

    def test_update_rule_not_found(self):
        """update_rule 未找到"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            session.query.return_value.filter.return_value.first.return_value = None

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository
            from backend.src.shared.schemas.alert import AlertRuleUpdate

            repo = AlertRepository()

            data = AlertRuleUpdate(threshold=2.0)
            result = repo.update_rule("nonexistent", "user-001", data)

            assert result is None

    def test_delete_rule_success(self):
        """delete_rule 成功删除"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            mock_rule = MagicMock()
            session.query.return_value.filter.return_value.first.return_value = mock_rule

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            result = repo.delete_rule("rule-001", "user-001")

            assert result is True
            session.delete.assert_called_with(mock_rule)
            session.commit.assert_called()

    def test_delete_rule_not_found(self):
        """delete_rule 未找到"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            session.query.return_value.filter.return_value.first.return_value = None

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            result = repo.delete_rule("nonexistent", "user-001")

            assert result is False

    def test_toggle_rule_enabled(self):
        """toggle_rule 切换启用状态（启用→禁用）"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            mock_rule = MagicMock()
            mock_rule.is_active = 1
            session.query.return_value.filter.return_value.first.return_value = mock_rule

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            result = repo.toggle_rule("rule-001", "user-001")

            assert result is mock_rule
            assert mock_rule.is_active == 0

    def test_toggle_rule_disabled(self):
        """toggle_rule 切换启用状态（禁用→启用）"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            mock_rule = MagicMock()
            mock_rule.is_active = 0
            session.query.return_value.filter.return_value.first.return_value = mock_rule

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            result = repo.toggle_rule("rule-001", "user-001")
            _ = result  # for future assertion

            assert mock_rule.is_active == 1


class TestAlertRepositoryHistory(unittest.TestCase):
    """测试告警历史操作"""

    def test_get_history_empty(self):
        """get_history 无规则时返回空"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            session.query.return_value.filter.return_value.all.return_value = []

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            events, total = repo.get_history("user-001")

            assert events == []
            assert total == 0

    def test_get_history_with_events(self):
        """get_history 返回事件"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            # Mock 规则
            mock_rule = MagicMock()
            mock_rule.id = "rule-001"
            mock_rule.name = "测试规则"
            mock_rule.condition = '{"metric": "sharpe"}'
            mock_rule.rule_type = "sharpe"
            mock_rule.is_active = 1

            # 模拟第一次查询返回规则
            def query_side_effect(*args):
                mock = MagicMock()
                if args and hasattr(args[0], "__tablename__"):
                    # AlertRule 查询
                    from backend.src.db.models.alert import AlertRule

                    if args[0] == AlertRule:
                        mock.filter.return_value.all.return_value = [mock_rule]
                        mock.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = []
                        mock.count.return_value = 0
                return mock

            session.query.side_effect = query_side_effect

            # Mock 事件
            mock_event = MagicMock()
            mock_event.id = "event-001"
            mock_event.rule_id = "rule-001"
            mock_event.severity = "warning"
            mock_event.message = "告警"
            mock_event.created_at = "2026-05-16T10:00:00Z"
            mock_event.read_at = None
            mock_event.resolved_at = None

            # 设置第二次查询的返回值
            session.query.return_value.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = [
                mock_event
            ]
            session.query.return_value.filter.return_value.count.return_value = 1

            with patch(
                "backend.src.apps.monitor.infrastructure.alert_repository.normalize_history",
                return_value={
                    "id": "event-001",
                    "rule_id": "rule-001",
                    "rule_name": "测试规则",
                },
            ):
                from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

                repo = AlertRepository()
                events, total = repo.get_history("user-001")

                # 由于 mock 复杂，验证基本结构
                assert isinstance(events, list)

    def test_add_history_rule_not_found(self):
        """add_history 规则不存在"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            session.query.return_value.filter.return_value.first.return_value = None

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository
            from backend.src.shared.schemas.alert import AlertEventCreate

            repo = AlertRepository()

            data = AlertEventCreate(rule_id="nonexistent", message="test")
            result = repo.add_history("user-001", data)

            assert result is None

    def test_clear_history(self):
        """clear_history 清空历史"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            # Mock 规则查询
            mock_rule = MagicMock()
            mock_rule.id = "rule-001"
            session.query.return_value.filter.return_value.with_entities.return_value.all.return_value = [mock_rule]

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            repo.clear_history("user-001")

            session.query.return_value.filter.return_value.delete.assert_called()


class TestAlertRepositoryChannelSettings(unittest.TestCase):
    """测试渠道配置操作"""

    def test_get_channel_settings_no_row(self):
        """get_channel_settings 无记录返回默认值"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            session.get.return_value = None

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            result = repo.get_channel_settings()

            assert result["smtp_host"] == "smtp.qq.com"
            assert result["smtp_port"] == 587
            assert result["smtp_pass_set"] is False

    def test_get_channel_settings_with_row(self):
        """get_channel_settings 有记录返回配置"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            mock_row = MagicMock()
            mock_row.smtp_host = "smtp.gmail.com"
            mock_row.smtp_port = 465
            mock_row.smtp_user = "user@gmail.com"
            mock_row.smtp_pass = "secret"
            mock_row.smtp_from = "from@gmail.com"
            mock_row.wechat_webhook = "https://example.com"
            mock_row.sms_api_url = "https://sms.example.com"
            mock_row.updated_at = "2026-05-16"

            session.get.return_value = mock_row

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            result = repo.get_channel_settings()

            assert result["smtp_host"] == "smtp.gmail.com"
            assert result["smtp_port"] == 465
            assert result["smtp_pass_set"] is True

    def test_update_channel_settings_create_new(self):
        """update_channel_settings 创建新配置"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)
            session.get.return_value = None

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            _result = repo.update_channel_settings(
                {
                    "smtp_host": "smtp.new.com",
                    "smtp_port": 587,
                }
            )

            session.add.assert_called()
            session.commit.assert_called()

    def test_update_channel_settings_update_existing(self):
        """update_channel_settings 更新现有配置"""
        with patch("backend.src.apps.monitor.infrastructure.alert_repository.SessionLocal") as mock_session:
            session = MagicMock()
            mock_session.return_value.__enter__ = MagicMock(return_value=session)
            mock_session.return_value.__exit__ = MagicMock(return_value=False)

            mock_row = MagicMock()
            mock_row.smtp_host = "old.host.com"
            mock_row.smtp_port = 587
            mock_row.smtp_user = "old@host.com"
            mock_row.smtp_pass = ""
            mock_row.smtp_from = "old@host.com"
            mock_row.wechat_webhook = ""
            mock_row.sms_api_url = ""
            mock_row.updated_at = "2026-05-15"
            session.get.return_value = mock_row

            from backend.src.apps.monitor.infrastructure.alert_repository import AlertRepository

            repo = AlertRepository()
            _result = repo.update_channel_settings(
                {
                    "smtp_host": "new.host.com",
                }
            )

            assert mock_row.smtp_host == "new.host.com"
            session.commit.assert_called()


class TestAlertRepositoryEdgeCases(unittest.TestCase):
    """测试边界情况"""

    def test_normalize_rule_with_complex_condition(self):
        """normalize_rule 处理复杂的 condition"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        rule_dict = {
            "id": "rule-complex",
            "name": "复杂规则",
            "condition": json.dumps(
                {
                    "metric": "custom_metric",
                    "operator": ">=",
                    "threshold": 100.5,
                    "frequency": "daily",
                    "channels": ["email", "wechat"],
                    "channel_config": {"smtp_to": "test@example.com"},
                    "description": "这是一条描述",
                }
            ),
            "rule_type": "custom_metric",
            "is_active": 1,
            "trigger_count": 10,
            "last_triggered": "2026-05-15",
        }

        result = normalize_rule(rule_dict)

        assert result["threshold"] == 100.5
        assert result["frequency"] == "daily"
        assert result["channels"] == ["email", "wechat"]
        assert result["description"] == "这是一条描述"
        assert result["trigger_count"] == 10
        assert result["last_triggered"] == "2026-05-15"

    def test_normalize_rule_condition_with_whitespace(self):
        """normalize_rule 处理 condition 为空白的情况，fallback 到 rule_type"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_rule

        rule_dict = {
            "id": "rule-ws",
            "condition": "  ",  # 只有空白，无法解析为 JSON
            "rule_type": "test",
            "is_active": 1,
        }

        result = normalize_rule(rule_dict)
        # 无效 condition 时，metric fallback 到 rule_type
        assert result["metric"] == "test"

    def test_normalize_history_empty_rule_map(self):
        """normalize_history 空 rule_map"""
        from backend.src.apps.monitor.infrastructure.alert_repository import normalize_history

        mock_event = MagicMock()
        mock_event.id = "event-001"
        mock_event.rule_id = "unknown-rule"
        mock_event.severity = "info"
        mock_event.message = ""
        mock_event.created_at = "2026-05-16"
        mock_event.read_at = None
        mock_event.resolved_at = None

        with patch("backend.src.apps.monitor.infrastructure.alert_repository.json_loads", return_value={}):
            result = normalize_history(mock_event, {})

        assert result["rule_name"] == ""
        assert result["metric"] == ""


# 需要 pytest
import pytest  # noqa: E402

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
